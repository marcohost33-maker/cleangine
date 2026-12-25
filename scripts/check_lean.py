"""Compile the Lean proofs of this project and read what the kernel accepted. Follows engine/formal/README.md.

    LEAN_PATH=... python -B scripts/check_lean.py /path/to/lean [--record formal/LEAN_RUN.json]

engine/formal/Cleangine.lean     five lemmas, delivered with A14, never changed
formal/CheckerLemmas.lean        what that file leaves open

LEAN_PATH has to lead to a compiled Mathlib of exactly this Lean version. Fails if the delivered file is not the delivered one, if
there is any error or any warning other than a remark on style, if a theorem has no report of its axioms, or if a report names
more than the three standard axioms of Lean (so no sorryAx and no Lean.trustCompiler). Then leanchecker, which comes with
Lean, sends the finished module through the kernel a second time, without the elaborator.

A success means: these statements about numbers, matrices and boxes are proven, given Lean's kernel, this Mathlib and the
axioms. It is no statement about the Python and C++ code. formal/README.md says what is missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FILES = ("engine/formal/Cleangine.lean", "formal/CheckerLemmas.lean")
DELIVERED = {"engine/formal/Cleangine.lean": "d15975260f65c778df42f722b81f33a21fac2339c06b5df0a9d1e29992e717fd"}
STANDARD = {"propext", "Classical.choice", "Quot.sound"}
REPORT = re.compile(r"'Cleangine\.(\w+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])\s*")


def theorems(source: str) -> list[str]:
    """Every theorem or lemma of a file, in any indentation and with any modifier or attribute in front."""
    return re.findall(r"^[^\n]*?\b(?:theorem|lemma)\s+([\w.]+)", re.sub(r"/-.*?-/|--[^\n]*", "", source, flags=re.S), re.M)


def judge(names: list[str], returncode: int, output: str) -> tuple[dict[str, list[str]], list[str], list[str]]:
    """({theorem: axioms}, problems, remarks on style) from the messages of lean --json."""
    axioms: dict[str, list[str]] = {}
    remarks: list[str] = []
    problems = [] if returncode == 0 else [f"lean ended with {returncode}"]
    for line in output.splitlines():
        try:
            message = json.loads(line)
            severity, text, kind = message["severity"], message["data"], str(message.get("kind", ""))
        except (ValueError, KeyError, TypeError):
            problems.append(f"not a message: {line[:300]}")
            continue
        if severity == "warning" and kind.startswith("linter."):
            remarks.append(f"{kind}: {text.splitlines()[0]}")
            continue
        report = REPORT.fullmatch(text)
        if severity not in ("information", "info") or not report:
            problems.append(f"{severity}: {text[:300]}")
        elif report[1] in axioms:
            problems.append(f"two reports for {report[1]}")
        else:
            axioms[report[1]] = sorted(x.strip() for x in (report[2] or "").split(",") if x.strip())
    problems += [f"no report for {name}" for name in names if name not in axioms]
    problems += [f"unknown theorem {name}" for name in axioms if name not in names]
    problems += [f"{name} uses {x}" for name, used in axioms.items() for x in used if x not in STANDARD]
    return axioms, problems, remarks


def check(lean: Path, name: str) -> dict:
    source = REPO / name
    raw = source.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    names = theorems(raw.decode("utf-8"))
    axioms, problems, remarks, replay = {}, [], [], "NOT_RUN"
    if DELIVERED.get(name, digest) != digest:
        problems.append("not the delivered file")
    if not names:
        problems.append("no theorem")
    if not problems:
        with tempfile.TemporaryDirectory() as tmp:
            run = lambda *a, **env: subprocess.run([str(x) for x in a], capture_output=True, text=True, cwd=tmp, env={**os.environ, **env})
            r = run(lean, "--json", "-R", source.parent, "-o", Path(tmp) / f"{source.stem}.olean", source)
            axioms, problems, remarks = judge(names, r.returncode, r.stdout + r.stderr)
            if not problems:
                r = run(lean.with_name("leanchecker"), source.stem, LEAN_PATH=tmp + os.pathsep + os.environ.get("LEAN_PATH", ""),
                        PATH=str(lean.parent) + os.pathsep + os.environ.get("PATH", ""))
                replay = "PASS" if r.returncode == 0 else "FAILED"
                if r.returncode:
                    problems.append("leanchecker: " + (r.stdout + r.stderr)[-1000:])
    return dict(source=name, sha256=digest, theorems=len(names), axioms=sorted({x for used in axioms.values() for x in used}),
                kernel_replay=replay, problems=problems, remarks=remarks)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("lean", type=lambda x: Path(x).resolve())
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    version = subprocess.run([str(args.lean), "--version"], check=True, capture_output=True, text=True).stdout.strip()
    files = [check(args.lean, name) for name in FILES]
    good = not any(f["problems"] for f in files)
    text = json.dumps(dict(schema="cg-lean-run-v1", lean=version, result="PASS_SCOPED_THESE_STATEMENTS" if good else "FAILED", files=files), indent=1)
    print(text)
    if args.record:
        args.record.write_text(text + "\n", encoding="utf-8")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
