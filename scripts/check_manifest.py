"""Check engine/ against its delivery manifest -- fail closed.

Three conditions, all required:
1. engine/SHA256SUMS itself has the SHA-256 pinned in ci/engine_manifest.sha256.
   (Without the pin a PR could change a delivered file AND its manifest line together.)
2. Every manifest entry exists, is a regular file inside engine/, and matches its hash.
3. engine/ holds no file that the manifest does not list (besides SHA256SUMS itself).
   An unlisted engine/json.py, for example, would shadow the standard library for
   every test module, because the runner puts engine/ first on sys.path.

A new stage is added deliberately: extend SHA256SUMS and update the pin in the same PR,
which CODEOWNERS review sees as a change under ci/.

Usage (repository root):  python scripts/check_manifest.py
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ENGINE = REPO / "engine"
MANIFEST = ENGINE / "SHA256SUMS"
PIN = REPO / "ci" / "engine_manifest.sha256"
LINE = re.compile(r"^([0-9a-f]{64})  \./(\S(?:.*\S)?)$")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check(engine: Path = ENGINE, manifest: Path = MANIFEST, pin: Path = PIN) -> list[str]:
    problems: list[str] = []
    pinned = pin.read_text(encoding="ascii").split()[0] if pin.exists() else ""
    if not re.fullmatch(r"[0-9a-f]{64}", pinned):
        return [f"PIN_MISSING_OR_MALFORMED: {pin}"]
    actual = sha256(manifest)
    if actual != pinned:
        problems.append(f"MANIFEST_PIN_MISMATCH: pinned {pinned}, actual {actual}")
    listed: set[str] = set()
    root = engine.resolve()
    for n, raw in enumerate(manifest.read_bytes().split(b"\n"), 1):
        if not raw:
            continue
        m = LINE.match(raw.decode("utf-8", "strict"))
        if not m:
            problems.append(f"MANIFEST_LINE_MALFORMED: line {n}")
            continue
        digest, rel = m.groups()
        if rel in listed:
            problems.append(f"MANIFEST_DUPLICATE: {rel}")
        listed.add(rel)
        p = engine / rel
        if p.is_symlink() or not p.is_file():
            problems.append(f"MISSING_OR_NOT_REGULAR: {rel}")
            continue
        if root not in p.resolve().parents:
            problems.append(f"OUTSIDE_ENGINE: {rel}")
            continue
        if sha256(p) != digest:
            problems.append(f"HASH_MISMATCH: {rel}")
    for p in sorted(engine.rglob("*")):
        if p.is_dir() and not p.is_symlink():
            continue
        rel = p.relative_to(engine).as_posix()
        if rel == manifest.name:
            continue
        if "__pycache__" in p.parts:
            problems.append(f"UNLISTED_BYTECODE: {rel} (run with python -B)")
        elif rel not in listed:
            problems.append(f"UNLISTED_FILE: {rel}")
    return problems


def main() -> int:
    problems = check()
    for p in problems:
        print(p)
    if problems:
        print(f"manifest check FAILED ({len(problems)} problem(s))")
        return 1
    print("manifest check OK: pin, hashes and inventory match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
