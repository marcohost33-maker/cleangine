"""Check engine/ against its delivery manifests -- fail closed.

Base delivery (A17g), all required:
1. engine/SHA256SUMS itself has the SHA-256 pinned in ci/engine_manifest.sha256.
   (Without the pin a PR could change a delivered file AND its manifest line together.)
2. Every manifest entry exists, is a regular file inside engine/, and matches its hash.
3. engine/ holds no file that no manifest lists (besides the manifests themselves).
   An unlisted engine/json.py, for example, would shadow the standard library for
   every test module, because the runner puts engine/ first on sys.path.

Later stages are additive (docs/ADR-002): a stage brings its own manifest
engine/<STAGE>_SHA256SUMS, pinned by one line in ci/stage_manifests.sha256.
engine/SHA256SUMS and its pin never change. A stage manifest
4. must be pinned, must not be listed in another manifest, and
5. must not list a file that the base manifest or another stage already lists
   (a stage adds files; it cannot re-pin a delivered one),
6. must not add a top-level module, package or extension whose name is a standard
   library module (engine/ is first on sys.path; a listed engine/json.py shadows the
   standard library just like an unlisted one), and
7. must not add a native binary (.so/.pyd/.dll/.dylib, or ELF/Mach-O content). The
   native rebuild job reproduces only the two libraries of the base delivery.
Rules 6 and 7 use the standard library names of the interpreter that runs the check
(CI: Python 3.12). They catch accidents and make a deliberate exception visible as a
change to this file; they do not stop a pull request that edits this file as well.
Both pin files live under ci/. CODEOWNERS requests the owner's review there but does not
enforce it (the main ruleset requires no code-owner review and no approval). This check
proves that files, manifests and pins agree; it cannot tell a legitimate pin change from a
malicious one. That judgment is the owner's merge gate.

With --delivered REV it also has a history: every pin of the commit REV (main, before the change)
must still be there with the same digest. Together with the checks above that means that no file of
a stage that was merged has changed. CI does this for pull requests to main and for main itself.

Usage (repository root):  python scripts/check_manifest.py [--delivered REV]
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ENGINE = REPO / "engine"
MANIFEST = ENGINE / "SHA256SUMS"
PIN = REPO / "ci" / "engine_manifest.sha256"
STAGE_PINS = REPO / "ci" / "stage_manifests.sha256"
LINE = re.compile(r"^([0-9a-f]{64})  \./(\S(?:.*\S)?)$")
STAGE_PIN_LINE = re.compile(r"^([0-9a-f]{64})  (A[0-9]+[a-z0-9]*_SHA256SUMS)$")
# Suffixes the import system loads from a sys.path directory, on any platform.
IMPORTABLE = (".py", ".pyw", ".pyc", ".so", ".pyd")
BINARY_SUFFIXES = (".so", ".pyd", ".dll", ".dylib")
BINARY_MAGIC = (b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe")  # ELF, Mach-O 64/32


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_stage_pins(stage_pins: Path) -> tuple[dict[str, str], list[str]]:
    """Return ({manifest name: pinned sha256}, problems). A missing file means: no stages."""
    return parse_stage_pins(stage_pins.read_bytes()) if stage_pins.exists() else ({}, [])


def parse_stage_pins(content: bytes) -> tuple[dict[str, str], list[str]]:
    pins: dict[str, str] = {}
    problems: list[str] = []
    for n, raw in enumerate(content.split(b"\n"), 1):
        text = raw.decode("utf-8", "replace").split("#", 1)[0].rstrip()
        if not text:
            continue
        m = STAGE_PIN_LINE.match(text)
        if not m:
            problems.append(f"STAGE_PIN_LINE_MALFORMED: line {n}")
            continue
        digest, name = m.groups()
        if name in pins:
            problems.append(f"STAGE_PIN_DUPLICATE: {name}")
        pins[name] = digest
    return pins, problems


def check_entries(engine: Path, manifest: Path, label: str, listed: dict[str, str]) -> list[str]:
    """Verify one manifest; record its entries in `listed` (rel path -> manifest label)."""
    problems: list[str] = []
    root = engine.resolve()
    for n, raw in enumerate(manifest.read_bytes().split(b"\n"), 1):
        if not raw:
            continue
        try:
            m = LINE.match(raw.decode("utf-8", "strict"))
        except UnicodeDecodeError:
            m = None
        if not m:
            problems.append(f"MANIFEST_LINE_MALFORMED: {label} line {n}")
            continue
        digest, rel = m.groups()
        if rel in listed:
            problems.append(f"MANIFEST_DUPLICATE: {rel}" if listed[rel] == label
                            else f"STAGE_RELISTS_FILE: {rel} ({label} after {listed[rel]})")
            continue
        listed[rel] = label
        p = engine / rel
        if p.is_symlink() or not p.is_file():
            problems.append(f"MISSING_OR_NOT_REGULAR: {rel}")
            continue
        if root not in p.resolve().parents:
            problems.append(f"OUTSIDE_ENGINE: {rel}")
            continue
        if sha256(p) != digest:
            problems.append(f"HASH_MISMATCH: {rel}")
    return problems


def stage_file_problems(engine: Path, rel: str) -> list[str]:
    """Rules 6 and 7 for one file a stage manifest lists."""
    problems: list[str] = []
    top = rel.split("/", 1)[0]
    # A top-level directory is a package candidate whatever it contains; a top-level file
    # only if the import system would load it.
    if top.split(".", 1)[0] in sys.stdlib_module_names and ("/" in rel or top.endswith(IMPORTABLE)):
        problems.append(f"STAGE_SHADOWS_STDLIB: {rel}")
    p = engine / rel
    name = p.name
    if name.endswith(BINARY_SUFFIXES) or ".so." in name:
        problems.append(f"STAGE_ADDS_BINARY: {rel}")
    elif p.is_file() and not p.is_symlink():
        with p.open("rb") as f:
            if f.read(4) in BINARY_MAGIC:
                problems.append(f"STAGE_ADDS_BINARY: {rel}")
    return problems


def check(engine: Path = ENGINE, manifest: Path = MANIFEST, pin: Path = PIN,
          stage_pins: Path | None = None) -> list[str]:
    if stage_pins is None:
        stage_pins = pin.parent / STAGE_PINS.name
    problems: list[str] = []
    pinned = pin.read_text(encoding="ascii").split()[0] if pin.exists() else ""
    if not re.fullmatch(r"[0-9a-f]{64}", pinned):
        return [f"PIN_MISSING_OR_MALFORMED: {pin}"]
    actual = sha256(manifest)
    if actual != pinned:
        problems.append(f"MANIFEST_PIN_MISMATCH: pinned {pinned}, actual {actual}")
    listed: dict[str, str] = {}
    problems += check_entries(engine, manifest, manifest.name, listed)

    stages, stage_problems = read_stage_pins(stage_pins)
    problems += stage_problems
    for name in sorted(stages):
        p = engine / name
        if name in listed:
            problems.append(f"STAGE_MANIFEST_LISTED_ELSEWHERE: {name}")
            continue
        if p.is_symlink() or not p.is_file():
            problems.append(f"STAGE_MANIFEST_MISSING: {name}")
            continue
        got = sha256(p)
        if got != stages[name]:
            problems.append(f"STAGE_PIN_MISMATCH: {name} pinned {stages[name]}, actual {got}")
        problems += check_entries(engine, p, name, listed)
    for name in stages:
        if name in listed:
            problems.append(f"STAGE_MANIFEST_LISTED_ELSEWHERE: {name}")
    for rel, label in listed.items():
        if label != manifest.name:
            problems += stage_file_problems(engine, rel)

    own = {manifest.name, *stages}
    for p in sorted(engine.rglob("*")):
        if p.is_dir() and not p.is_symlink():
            continue
        rel = p.relative_to(engine).as_posix()
        if rel in own:
            continue
        if "__pycache__" in p.parts:
            problems.append(f"UNLISTED_BYTECODE: {rel} (run with python -B)")
        elif rel not in listed:
            problems.append(f"UNLISTED_FILE: {rel}")
    return sorted(set(problems), key=problems.index)


def check_delivered(rev: str, repo: Path = REPO) -> list[str]:
    """Pins of the commit rev that are gone or different here. No answer from git is a problem, not a pass."""
    def old(name: str) -> bytes | None:
        r = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:ci/{name}"], capture_output=True)
        return r.stdout if r.returncode == 0 else None

    base, stages = old(PIN.name), old(STAGE_PINS.name)
    if base is None or stages is None:
        return [f"DELIVERED_PINS_NOT_READABLE: {rev}"]
    problems = [] if (repo / "ci" / PIN.name).read_bytes() == base else [f"DELIVERED_PIN_CHANGED: {PIN.name}"]
    before, malformed = parse_stage_pins(stages)
    now, _ = read_stage_pins(repo / "ci" / STAGE_PINS.name)
    problems += [f"DELIVERED_{p}" for p in malformed]
    for name, digest in before.items():
        if name not in now:
            problems.append(f"DELIVERED_STAGE_REMOVED: {name}")
        elif now[name] != digest:
            problems.append(f"DELIVERED_STAGE_CHANGED: {name} (a merged stage is not edited; docs/ADR-002, item 5)")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check engine/ against its delivery manifests.")
    parser.add_argument("--delivered", metavar="REV", help="commit whose pins must all still be there, unchanged")
    args = parser.parse_args(argv)
    problems = check() + (check_delivered(args.delivered) if args.delivered else [])
    for p in problems:
        print(p)
    if problems:
        print(f"manifest check FAILED ({len(problems)} problem(s))")
        return 1
    stages, _ = read_stage_pins(STAGE_PINS)
    extra = f"; stages: {', '.join(sorted(stages))}" if stages else ""
    print(f"manifest check OK: pin, hashes and inventory match{extra}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
