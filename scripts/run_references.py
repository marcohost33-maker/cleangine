"""Run what needs a package from outside the standard library, and fail if any of it was skipped.

The suite (run_suite.py) runs with the standard library only, so these tests are skipped there. A skipped test looks harmless
in a long log: the comparison with FLINT in test_a11 had never run since it was written. Here a skip is a failure.

    python -m pip install --require-hashes --no-deps --only-binary :all: -r ci/optional_references.txt
    python -B scripts/run_references.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TESTS = [  # folder, name for unittest, number of tests
    ("engine", "test_a11.Native.test_flint_optional", 1),   # Sylvester's criterion with FLINT determinants
    ("engine", "test_a16.Consumer.test_schema", 1),         # requests and answers against the JSON schemas
    ("scripts/tests", "test_flint_replay", 11),              # negative controls of flint_replay.py
]


def ran(folder: str, name: str, count: int) -> bool:
    p = subprocess.run([sys.executable, "-B", str(REPO / "scripts" / "_module_runner.py"), name], cwd=REPO / folder, capture_output=True, text=True)
    lines = p.stdout.splitlines()
    records = json.loads(lines[-1]) if p.returncode == 0 and lines else []
    good = len(records) == count and all(r["outcome"] == "pass" for r in records)
    print("ok    " if good else "FAILED", name, [r["outcome"] for r in records])
    if not good:
        print(p.stderr[-4000:], *(r["detail"] for r in records if r["outcome"] != "pass"), sep="\n")
    return good


def main() -> int:
    good = [ran(*t) for t in TESTS]
    replay = subprocess.run([sys.executable, "-B", str(REPO / "scripts" / "flint_replay.py")]).returncode
    return 0 if all(good) and replay == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
