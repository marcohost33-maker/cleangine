"""Run every engine test module in its own interpreter and classify each test.

Why per module: the stages A3 ... A17g were qualified one module (or one stage)
at a time. One shared ``unittest discover`` process mixes module state, forked
workers and temporary directories across stages.

Why a host-bound list: archived jobs (for example ``a15_examples/job.json``)
record ``runtime_identity()`` -- Python version, machine, path and SHA-256 of
the system ``libgmp`` and hashes of the shipped native libraries. Replaying
them on any other host fails closed with ``RUNTIME_IDENTITY`` by design.
Tests listed in ``ci/host_bound_tests.txt`` are therefore reported as
HOST_BOUND -- but only if they fail AND the failure text names one of the
binding markers below in its FINAL exception line. A listed test that fails for any other reason is a
real failure; a listed test that passes is reported as an unexpected pass.

Usage (repository root):
    python scripts/run_suite.py            # normal mode
    python scripts/run_suite.py -O         # assertions stripped
    python scripts/run_suite.py -k a17     # only modules containing "a17"

Exit code 0 only if there is no real failure.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ENGINE = REPO / "engine"
HELPER = Path(__file__).resolve().parent / "_module_runner.py"
HOST_BOUND_FILE = REPO / "ci" / "host_bound_tests.txt"
# Only the FINAL exception line counts. A substring search over the whole traceback
# would also match the source line that merely contains the literal
# (for example a15_job.py: need(s['runtime']==runtime_identity(),'RUNTIME_IDENTITY')),
# and so count an unrelated failure as host-bound (Aegis C4, 2026-12-14).
_MARK = r"(?:RUNTIME_IDENTITY|GMP_DEPENDENCY_IDENTITY)"
_WORKER = r"(?:AUDIT_WORKER_ERROR:\d+:Invalid: )?"
BINDING_FINAL_LINE = re.compile(
    rf"^(?:cg_contract\.)?Invalid: {_WORKER}{_MARK}$"
    rf"|^AssertionError: \"[A-Z_]+\" does not match \"{_WORKER}{_MARK}\"$"
)


def final_exception_line(detail: str) -> str:
    lines = [ln.strip() for ln in detail.strip().splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def is_binding_failure(detail: str) -> bool:
    return BINDING_FINAL_LINE.match(final_exception_line(detail)) is not None


def load_host_bound() -> set[str]:
    if not HOST_BOUND_FILE.exists():
        return set()
    ids = set()
    for line in HOST_BOUND_FILE.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            ids.add(line)
    return ids


def run_module(mod: str, flags: list[str], timeout: int) -> tuple[list[dict], str]:
    try:
        proc = subprocess.run(
            [sys.executable, *flags, str(HELPER), mod],
            cwd=ENGINE, timeout=timeout, capture_output=True, text=True,
        )
    except subprocess.TimeoutExpired:
        return [{"id": mod, "outcome": "error", "detail": f"TIMEOUT after {timeout}s"}], ""
    lines = proc.stdout.strip().splitlines()
    try:
        records = json.loads(lines[-1]) if lines else []
    except json.JSONDecodeError:
        records = []
    if not records:
        records = [{"id": mod, "outcome": "error",
                    "detail": f"runner produced no records (rc={proc.returncode})\n{proc.stderr[-3000:]}"}]
    elif proc.returncode != 0:
        records.append({"id": mod, "outcome": "error", "detail": f"the interpreter ended with {proc.returncode} after the tests\n{proc.stderr[-3000:]}"})
    return records, proc.stderr


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-O", dest="optimize", action="store_true", help="run with python -O")
    ap.add_argument("-k", dest="pattern", default="", help="substring filter on module names")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds per module")
    ap.add_argument("--report", type=Path, help="write all records as JSON to this file")
    args = ap.parse_args()

    modules = sorted(p.stem for p in ENGINE.glob("test_*.py") if args.pattern in p.stem)
    if not modules:
        print("no test modules selected", file=sys.stderr)
        return 2
    host_bound = load_host_bound()
    # -I: isolated mode (no PYTHON* environment, no user site); the helper adds engine/ itself.
    flags = ["-I", "-OB"] if args.optimize else ["-I", "-B"]
    rows, all_records = [], []
    real, bound, unexpected = [], [], []
    for mod in modules:
        t0 = time.monotonic()
        records, _ = run_module(mod, flags, args.timeout)
        dt = time.monotonic() - t0
        counts = {"pass": 0, "fail": 0, "error": 0, "skip": 0, "host_bound": 0}
        for r in records:
            listed = r["id"] in host_bound
            if r["outcome"] in ("fail", "error"):
                if listed and is_binding_failure(r["detail"]):
                    r["class"] = "HOST_BOUND"
                    counts["host_bound"] += 1
                    bound.append(r["id"])
                else:
                    r["class"] = "REAL_FAILURE"
                    counts[r["outcome"]] += 1
                    real.append(r)
            else:
                r["class"] = r["outcome"].upper()
                counts[r["outcome"]] += 1
                if listed and r["outcome"] == "pass":
                    unexpected.append(r["id"])
        all_records.extend(records)
        rows.append((mod, counts, dt))
        status = "PASS" if counts["fail"] == counts["error"] == 0 else "FAIL"
        print(f"{mod:<14} {status:<5} pass={counts['pass']:<3} host_bound={counts['host_bound']:<2} "
              f"fail={counts['fail']} error={counts['error']} skip={counts['skip']}  {dt:7.1f}s", flush=True)

    for r in real:
        print(f"\n=== REAL FAILURE: {r['id']} ({r['outcome']})\n{r['detail']}")
    tot = {k: sum(c[k] for _, c, _ in rows) for k in ("pass", "fail", "error", "skip", "host_bound")}
    print(f"\n=== summary: modules={len(rows)} tests={sum(tot.values())} pass={tot['pass']} "
          f"host_bound={tot['host_bound']} fail={tot['fail']} error={tot['error']} skip={tot['skip']}")
    if unexpected:
        print("unexpected passes of host-bound tests (list may be stale):")
        for t in unexpected:
            print("  " + t)
    if args.report:
        args.report.write_text(json.dumps(all_records, indent=1), encoding="utf-8")
    return 0 if not real else 1


if __name__ == "__main__":
    raise SystemExit(main())
