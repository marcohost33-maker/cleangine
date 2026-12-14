"""Tests for the repository tooling (run_suite classification, manifest check). Standard library only."""
from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
