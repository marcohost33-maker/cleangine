"""Tests for the repository tooling (run_suite classification, manifest check). Standard library only."""
from __future__ import annotations

import contextlib
import hashlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_manifest as CM  # noqa: E402
import run_suite as RS  # noqa: E402

# Final lines taken verbatim from the 2026-12-14 runs (python:3.13-slim, test_a15b).
REAL_ERROR = """Traceback (most recent call last):
  File "/w/a15_job.py", line 44, in check
    keys(s,'schema policy claim_sha256 limits events release digest runtime');need(s['runtime']==runtime_identity(),'RUNTIME_IDENTITY')
cg_contract.Invalid: RUNTIME_IDENTITY
"""
REAL_WORKER = "Traceback ...\ncg_contract.Invalid: AUDIT_WORKER_ERROR:2:Invalid: RUNTIME_IDENTITY\n"
REAL_FAIL = ('Traceback ...\nAssertionError: "JOB_BINDING" does not match '
             '"AUDIT_WORKER_ERROR:2:Invalid: RUNTIME_IDENTITY"\n')
# Aegis C4: the marker appears only in a quoted source line; the real failure is different.
SOURCE_LINE_ONLY = """Traceback (most recent call last):
  File "/w/a15_job.py", line 44, in check
    keys(s,'schema policy ...');need(s['runtime']==runtime_identity(),'RUNTIME_IDENTITY')
cg_contract.Invalid: FIELDS
"""
MISSING_GMP = "Traceback ...\nOSError: libgmp.so.10: cannot open shared object file (RUNTIME_IDENTITY check never ran)\n"


class Classification(unittest.TestCase):
    def test_real_binding_failures_are_host_bound(self):
        for d in (REAL_ERROR, REAL_WORKER, REAL_FAIL,
                  "x\ncg_contract.Invalid: GMP_DEPENDENCY_IDENTITY\n"):
            self.assertTrue(RS.is_binding_failure(d), d)

    def test_marker_in_source_line_only_is_a_real_failure(self):
        self.assertFalse(RS.is_binding_failure(SOURCE_LINE_ONLY))

    def test_other_errors_mentioning_marker_are_real_failures(self):
        self.assertFalse(RS.is_binding_failure(MISSING_GMP))
        self.assertFalse(RS.is_binding_failure("x\ncg_contract.Invalid: RUNTIME_IDENTITY_EXTRA\n"))
        self.assertFalse(RS.is_binding_failure('x\nAssertionError: "A" does not match "B RUNTIME_IDENTITY"\n'))
        self.assertFalse(RS.is_binding_failure(""))


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _entry(data: bytes, rel: str) -> bytes:
    """One manifest line for a file with content `data` at engine/<rel>."""
    return f"{_sha(data)}  ./{rel}\n".encode()


MODULE = """
import atexit, os, unittest
class T(unittest.TestCase):
    def test_good(self):
        for k in range(3):
            with self.subTest(k=k): self.assertLess(k, 3)
    def test_part_fails(self):
        for k in range(3):
            with self.subTest(k=k): self.assertNotEqual(k, 1)
    def test_part_errs(self):
        with self.subTest(k=0): raise ValueError('RUNTIME_IDENTITY')
        with self.subTest(k=1): self.fail('second')
    def test_part_skipped(self):
        with self.subTest(k=0): self.skipTest('not here')
    def test_fails(self): self.fail('x')
    def test_fails_twice(self):
        self.addCleanup(self.fail, 'again'); self.fail('x')
    def test_skipped(self): self.skipTest('not here')
    @unittest.expectedFailure
    def test_known(self): self.fail('x')
    @unittest.expectedFailure
    def test_known_no_more(self): pass
"""


class Runner(unittest.TestCase):
    def run_text(self, text: str, flags: tuple[str, ...] = ("-I", "-B")) -> dict[str, dict]:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "test_sample.py").write_text(text, encoding="utf-8")
            with mock.patch.object(RS, "ENGINE", Path(tmp)):
                records, _ = RS.run_module("test_sample", list(flags), 60)
        self.assertEqual(len({r["id"] for r in records}), len(records))
        return {r["id"].rsplit(".", 1)[-1]: r for r in records}

    def test_each_test_has_one_record_with_its_worst_outcome(self):
        for flags in (("-I", "-B"), ("-I", "-OB")):
            records = self.run_text(MODULE, flags)
            self.assertEqual({k: r["outcome"] for k, r in records.items()}, {
                "test_good": "pass", "test_part_fails": "fail", "test_part_errs": "error", "test_part_skipped": "skip", "test_fails": "fail",
                "test_fails_twice": "fail", "test_skipped": "skip", "test_known": "pass", "test_known_no_more": "fail"})
            self.assertIn("(k=1)", records["test_part_fails"]["detail"])
            self.assertIn("RUNTIME_IDENTITY", records["test_part_errs"]["detail"])
            self.assertIn("second", records["test_part_errs"]["detail"])
            self.assertTrue(records["test_fails_twice"]["detail"].endswith("=== 2 problems in this test"))

    def test_more_than_one_problem_is_never_host_bound(self):
        text = "import unittest\nclass Invalid(Exception): pass\nInvalid.__module__='cg_contract'\nclass T(unittest.TestCase):\n def test_a(self):\n"
        one = "  with self.subTest(k=%d): raise Invalid('RUNTIME_IDENTITY')\n"
        self.assertTrue(RS.is_binding_failure(self.run_text(text + one % 0)["test_a"]["detail"]))
        self.assertFalse(RS.is_binding_failure(self.run_text(text + "  with self.subTest(k=9): self.fail('real')\n" + one % 0)["test_a"]["detail"]))

    def test_a_test_that_did_not_run_is_an_error(self):
        for broken in ("def setUpModule(): raise OSError('x')\n", "def setUpModule(): raise unittest.SkipTest('x')\n"):
            records = self.run_text("import unittest\n" + broken + "class T(unittest.TestCase):\n def test_a(self): pass\n")
            self.assertEqual(records["test_a"]["outcome"], "error")

    def test_a_module_that_breaks_is_an_error(self):
        for text in ("import nothing_of_this_name\n", "import os\nos._exit(0)\n",
                     "import atexit, os, unittest\natexit.register(os._exit, 3)\nclass T(unittest.TestCase):\n def test_a(self): pass\n"):
            self.assertIn("error", [r["outcome"] for r in self.run_text(text).values()])


class Manifest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.engine = self.root / "engine"
        (self.engine / "sub").mkdir(parents=True)
        files = {"a.py": b"print(1)\n", "sub/b.txt": b"data\n"}
        lines = []
        for rel, data in files.items():
            (self.engine / rel).write_bytes(data)
            lines.append(f"{_sha(data)}  ./{rel}")
        self.manifest = self.engine / "SHA256SUMS"
        self.manifest.write_bytes(("\n".join(lines) + "\n").encode())
        self.pin = self.root / "pin"
        self.pin.write_text(_sha(self.manifest.read_bytes()) + "\n", encoding="ascii")

    def run_check(self):
        return CM.check(self.engine, self.manifest, self.pin)

    def test_clean_tree_passes(self):
        self.assertEqual(self.run_check(), [])

    def test_changed_file_fails(self):
        (self.engine / "a.py").write_bytes(b"print(2)\n")
        self.assertTrue(any(p.startswith("HASH_MISMATCH") for p in self.run_check()))

    def test_unlisted_file_fails(self):
        (self.engine / "json.py").write_bytes(b"raise SystemExit\n")
        self.assertIn("UNLISTED_FILE: json.py", self.run_check())

    def test_manifest_edited_with_file_fails_on_pin(self):
        (self.engine / "a.py").write_bytes(b"print(2)\n")
        self.manifest.write_bytes(self.manifest.read_bytes().replace(
            _sha(b"print(1)\n").encode(), _sha(b"print(2)\n").encode()))
        problems = self.run_check()
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("MANIFEST_PIN_MISMATCH"))

    def test_missing_file_fails(self):
        (self.engine / "sub" / "b.txt").unlink()
        self.assertIn("MISSING_OR_NOT_REGULAR: sub/b.txt", self.run_check())

    def test_missing_pin_fails(self):
        self.pin.unlink()
        self.assertTrue(self.run_check()[0].startswith("PIN_MISSING"))

    def test_bytecode_is_reported(self):
        (self.engine / "__pycache__").mkdir()
        (self.engine / "__pycache__" / "a.cpython-312.pyc").write_bytes(b"x")
        self.assertTrue(any(p.startswith("UNLISTED_BYTECODE") for p in self.run_check()))

    def append_to_base_manifest(self, raw: bytes):
        """Append raw lines to the base manifest and re-pin it, so only the new lines can fail."""
        self.manifest.write_bytes(self.manifest.read_bytes() + raw)
        self.pin.write_text(_sha(self.manifest.read_bytes()) + "\n", encoding="ascii")

    def symlink_or_skip(self, link: Path, target: Path):
        try:
            link.symlink_to(target, target_is_directory=target.is_dir())
        except (OSError, NotImplementedError) as e:  # Windows without the symlink privilege
            self.skipTest(f"cannot create a symlink here: {e}")

    def test_malformed_manifest_lines_fail(self):
        # Line 3 does not match the format, line 4 is not UTF-8: both are reported, neither is skipped.
        self.append_to_base_manifest(b"not a manifest line\n" + b"\xff" * 64 + b"  ./a.py\n")
        problems = self.run_check()
        self.assertIn("MANIFEST_LINE_MALFORMED: SHA256SUMS line 3", problems)
        self.assertIn("MANIFEST_LINE_MALFORMED: SHA256SUMS line 4", problems)

    def test_duplicate_manifest_line_fails(self):
        self.append_to_base_manifest(_entry(b"print(1)\n", "a.py"))
        self.assertIn("MANIFEST_DUPLICATE: a.py", self.run_check())

    def test_entry_outside_engine_fails(self):
        outside = self.root / "outside.txt"
        outside.write_bytes(b"outside\n")
        self.append_to_base_manifest(_entry(b"outside\n", "../outside.txt"))
        self.assertIn("OUTSIDE_ENGINE: ../outside.txt", self.run_check())

    def test_symlinked_entry_fails(self):
        # The link resolves inside engine/ and to a file with the listed hash; only the symlink rule rejects it.
        self.symlink_or_skip(self.engine / "link.py", self.engine / "a.py")
        self.append_to_base_manifest(_entry(b"print(1)\n", "link.py"))
        self.assertIn("MISSING_OR_NOT_REGULAR: link.py", self.run_check())

    def test_symlinked_directory_is_an_unlisted_file(self):
        self.symlink_or_skip(self.engine / "linkdir", self.engine / "sub")
        self.assertIn("UNLISTED_FILE: linkdir", self.run_check())

    def test_main_exit_code_follows_the_problems(self):
        out = io.StringIO()
        with mock.patch.object(CM, "check", return_value=["HASH_MISMATCH: a.py"]), \
                contextlib.redirect_stdout(out):
            self.assertEqual(CM.main([]), 1)
        self.assertIn("manifest check FAILED (1 problem(s))", out.getvalue())
        with mock.patch.object(CM, "check", return_value=[]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(CM.main([]), 0)


class Delivered(unittest.TestCase):
    """check_manifest --delivered: the pins of a commit are still there."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.repo = Path(t.name)
        (self.repo / "ci").mkdir()
        self.stages = self.repo / "ci" / "stage_manifests.sha256"
        self.base = self.repo / "ci" / "engine_manifest.sha256"
        self.base.write_text("0" * 64 + "  SHA256SUMS\n")
        self.lines = [f"{n * 64}  A1{n}_SHA256SUMS\n" for n in "123"]
        self.stages.write_text("# pins\n" + "".join(self.lines))
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=x", "-c", "user.email=x@invalid", "commit", "-q", "-m", "x"]):
            subprocess.run(["git", "-C", str(self.repo), *a], check=True, capture_output=True)

    def problems(self, rev="HEAD"):
        return [p.split(" (")[0] for p in CM.check_delivered(rev, self.repo)]

    def test_nothing_changed_and_a_new_stage(self):
        self.assertEqual(self.problems(), [])
        self.stages.write_text("".join(self.lines[::-1]) + "4" * 64 + "  A14_SHA256SUMS\n")
        self.assertEqual(self.problems(), [])

    def test_a_delivered_stage_is_pinned_again_or_removed(self):
        self.stages.write_text(self.lines[0] + self.lines[1].replace("2" * 64, "a" * 64))
        self.assertEqual(self.problems(), ["DELIVERED_STAGE_CHANGED: A12_SHA256SUMS", "DELIVERED_STAGE_REMOVED: A13_SHA256SUMS"])
        self.stages.unlink()
        self.assertEqual(len(self.problems()), 3)

    def test_the_base_pin(self):
        self.base.write_text("1" * 64 + "  SHA256SUMS\n")
        self.assertEqual(self.problems(), ["DELIVERED_PIN_CHANGED: engine_manifest.sha256"])

    def test_no_answer_is_no_pass(self):
        self.assertEqual(self.problems("HEAD^1"), ["DELIVERED_PINS_NOT_READABLE: HEAD^1"])


class StageManifest(Manifest):
    """Additive stages (docs/ADR-002): own manifest, own pin, base delivery untouched."""

    def setUp(self):
        super().setUp()
        self.stage_pins = self.root / "stage_manifests.sha256"
        self.add_stage("A18_SHA256SUMS", {"a18_new.py": b"x = 1\n"})

    def add_stage(self, name, files, pin=True):
        lines = []
        for rel, data in files.items():
            if data is not None:
                (self.engine / rel).write_bytes(data)
            lines.append(f"{_sha((self.engine / rel).read_bytes())}  ./{rel}")
        raw = ("\n".join(lines) + "\n").encode()
        (self.engine / name).write_bytes(raw)
        if pin:
            with self.stage_pins.open("a", encoding="ascii") as f:
                f.write(f"{_sha(raw)}  {name}\n")
        return raw

    def run_check(self):
        return CM.check(self.engine, self.manifest, self.pin, self.stage_pins)

    def test_stage_passes_and_base_pin_is_unchanged(self):
        self.assertEqual(self.run_check(), [])
        self.assertEqual(self.pin.read_text().strip(), _sha(self.manifest.read_bytes()))

    def test_unpinned_stage_manifest_is_an_unlisted_file(self):
        self.add_stage("A19_SHA256SUMS", {"a19_new.py": b"y = 2\n"}, pin=False)
        problems = self.run_check()
        self.assertIn("UNLISTED_FILE: A19_SHA256SUMS", problems)
        self.assertIn("UNLISTED_FILE: a19_new.py", problems)

    def test_stage_file_changed_fails(self):
        (self.engine / "a18_new.py").write_bytes(b"x = 2\n")
        self.assertIn("HASH_MISMATCH: a18_new.py", self.run_check())

    def test_stage_manifest_edited_with_file_fails_on_stage_pin(self):
        (self.engine / "a18_new.py").write_bytes(b"x = 2\n")
        changed = _sha(b"x = 2\n")
        (self.engine / "A18_SHA256SUMS").write_bytes(f"{changed}  ./a18_new.py\n".encode())
        problems = self.run_check()
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("STAGE_PIN_MISMATCH: A18_SHA256SUMS"))

    def test_stage_cannot_relist_a_delivered_file(self):
        # The classic bypass: change a.py and "re-pin" it from a new, validly pinned stage.
        (self.engine / "a.py").write_bytes(b"print(2)\n")
        self.add_stage("A19_SHA256SUMS", {"a.py": None})
        problems = self.run_check()
        self.assertIn("HASH_MISMATCH: a.py", problems)
        self.assertIn("STAGE_RELISTS_FILE: a.py (A19_SHA256SUMS after SHA256SUMS)", problems)

    def test_stage_cannot_relist_another_stage_file(self):
        self.add_stage("A19_SHA256SUMS", {"a18_new.py": None})
        self.assertIn("STAGE_RELISTS_FILE: a18_new.py (A19_SHA256SUMS after A18_SHA256SUMS)",
                      self.run_check())

    def test_missing_stage_manifest_fails(self):
        (self.engine / "A18_SHA256SUMS").unlink()
        problems = self.run_check()
        self.assertIn("STAGE_MANIFEST_MISSING: A18_SHA256SUMS", problems)
        self.assertIn("UNLISTED_FILE: a18_new.py", problems)

    def test_malformed_and_foreign_pin_lines_fail(self):
        with self.stage_pins.open("a", encoding="ascii") as f:
            f.write(f"{'0' * 64}  ../outside_SHA256SUMS\n")
            f.write(f"{'0' * 64}  SHA256SUMS\n")
        problems = self.run_check()
        self.assertEqual(sum(p.startswith("STAGE_PIN_LINE_MALFORMED") for p in problems), 2)

    def test_stage_manifest_listed_in_base_is_rejected(self):
        raw = (self.engine / "A18_SHA256SUMS").read_bytes()
        self.manifest.write_bytes(self.manifest.read_bytes() + f"{_sha(raw)}  ./A18_SHA256SUMS\n".encode())
        self.pin.write_text(_sha(self.manifest.read_bytes()) + "\n", encoding="ascii")
        self.assertIn("STAGE_MANIFEST_LISTED_ELSEWHERE: A18_SHA256SUMS", self.run_check())

    def test_rejected_stage_manifest_vouches_for_nothing(self):
        # A stage manifest that another manifest lists is not read, so its files stay unlisted.
        raw = (self.engine / "A18_SHA256SUMS").read_bytes()
        self.append_to_base_manifest(_entry(raw, "A18_SHA256SUMS"))
        self.assertIn("UNLISTED_FILE: a18_new.py", self.run_check())

    def test_stage_manifest_listed_by_a_later_stage_is_rejected(self):
        # A19 sorts after A18, so A18 is already read when A19 lists it; only the final pass sees this.
        self.add_stage("A19_SHA256SUMS", {"A18_SHA256SUMS": None})
        self.assertIn("STAGE_MANIFEST_LISTED_ELSEWHERE: A18_SHA256SUMS", self.run_check())

    def test_duplicate_stage_pin_fails(self):
        with self.stage_pins.open("a", encoding="ascii") as f:
            f.write(f"{_sha((self.engine / 'A18_SHA256SUMS').read_bytes())}  A18_SHA256SUMS\n")
        self.assertIn("STAGE_PIN_DUPLICATE: A18_SHA256SUMS", self.run_check())

    def test_symlinked_stage_manifest_fails(self):
        # Same bytes, so the pin matches; only the symlink rule rejects the manifest.
        real = self.root / "A18_real"
        real.write_bytes((self.engine / "A18_SHA256SUMS").read_bytes())
        (self.engine / "A18_SHA256SUMS").unlink()
        self.symlink_or_skip(self.engine / "A18_SHA256SUMS", real)
        self.assertIn("STAGE_MANIFEST_MISSING: A18_SHA256SUMS", self.run_check())

    def test_stage_cannot_shadow_a_stdlib_module(self):
        # The reason for the inventory rule (ADR-002, Context) applies to listed files as well.
        self.add_stage("A19_SHA256SUMS", {"json.py": b"raise SystemExit\n"})
        self.assertIn("STAGE_SHADOWS_STDLIB: json.py", self.run_check())

    def test_stage_cannot_add_a_stdlib_named_package(self):
        (self.engine / "email").mkdir()
        self.add_stage("A19_SHA256SUMS", {"email/__init__.py": b"x = 1\n"})
        self.assertIn("STAGE_SHADOWS_STDLIB: email/__init__.py", self.run_check())

    def test_stage_data_file_with_a_stdlib_stem_passes(self):
        # Positive control: token.txt is not importable, so it does not shadow the token module.
        self.add_stage("A19_SHA256SUMS", {"token.txt": b"data\n", "a19_json_tools.py": b"y = 2\n"})
        self.assertEqual(self.run_check(), [])

    def test_stage_cannot_add_a_binary_by_suffix(self):
        (self.engine / "native").mkdir()
        self.add_stage("A19_SHA256SUMS", {"native/libx.so": b"not even elf\n"})
        self.assertIn("STAGE_ADDS_BINARY: native/libx.so", self.run_check())

    def test_stage_cannot_add_a_versioned_shared_object(self):
        (self.engine / "native").mkdir()
        self.add_stage("A19_SHA256SUMS", {"native/libx.so.1": b"not even elf\n"})
        self.assertIn("STAGE_ADDS_BINARY: native/libx.so.1", self.run_check())

    def test_stage_cannot_add_a_binary_by_content(self):
        (self.engine / "native").mkdir()
        self.add_stage("A19_SHA256SUMS", {"native/libx.bin": b"\x7fELF\x02\x01\x01\x00"})
        self.assertIn("STAGE_ADDS_BINARY: native/libx.bin", self.run_check())

    def test_base_delivery_binary_is_not_a_stage_problem(self):
        # Positive control: rules 6 and 7 apply to stages only; the base ships native/*.so.
        (self.engine / "native").mkdir()
        (self.engine / "native" / "libcg.so").write_bytes(b"\x7fELF\x02\x01\x01\x00")
        self.append_to_base_manifest(_entry(b"\x7fELF\x02\x01\x01\x00", "native/libcg.so"))
        self.assertEqual(self.run_check(), [])

    def test_no_stage_pin_file_means_no_stages(self):
        self.stage_pins.unlink()
        problems = self.run_check()
        self.assertIn("UNLISTED_FILE: A18_SHA256SUMS", problems)
        self.assertIn("UNLISTED_FILE: a18_new.py", problems)


if __name__ == "__main__":
    unittest.main()
