"""Run one engine test module and print one JSON record per test (internal helper).

Called by run_suite.py in a fresh interpreter, with the engine directory as cwd.
The last line of stdout is a JSON list of {"id", "outcome", "detail"} records.
outcome is one of: pass, fail, error, skip.

Every test that was loaded has exactly one record, and one without an outcome is an error. Until 2026-12-25 a test
with an assertion that failed inside `subTest` had no record at all: it was missing from the report instead of being red.
"""
from __future__ import annotations

import io
import json
import os
import sys
import traceback
import unittest

RANK = {"pass": 0, "skip": 1, "fail": 2, "error": 3}


class Collect(unittest.TextTestResult):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.records: dict[str, dict] = {}
        self.problems: dict[str, int] = {}

    def _add(self, test, outcome, err=None, detail=""):
        """One record per test, with the worst outcome. A part of a test (subTest) counts for the test."""
        name = getattr(test, "test_case", test).id()
        if err is not None:
            detail = "".join(traceback.format_exception(*err))[-4000:]
            if test.id() != name:
                detail = f"in {test.id()}\n{detail}"
        r = self.records.setdefault(name, {"id": name, "outcome": outcome, "detail": ""})
        r["outcome"] = max(r["outcome"], outcome, key=RANK.__getitem__)
        if outcome in ("fail", "error"):
            n = self.problems[name] = self.problems.get(name, 0) + 1
            if n == 1:
                r["detail"] = detail
            else:  # the last line decides whether a failure is host-bound; with more than one it never is
                r["detail"] = f"{r['detail'].rsplit(chr(10) + '=== ', 1)[0]}\n{detail}"[-12000:] + f"\n=== {n} problems in this test"
        elif detail and not self.problems.get(name):
            r["detail"] = detail

    def addSuccess(self, test):
        super().addSuccess(test)
        self._add(test, "pass")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._add(test, "fail", err)

    def addError(self, test, err):
        super().addError(test, err)
        self._add(test, "error", err)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._add(subtest, "fail" if issubclass(err[0], test.failureException) else "error", err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._add(test, "skip", detail=reason)

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self._add(test, "pass", detail="expected failure")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._add(test, "fail", detail="unexpected success")


def ids(suite) -> list[str]:
    return [i for t in suite for i in ids(t)] if isinstance(suite, unittest.TestSuite) else [suite.id()]


def main() -> int:
    module = sys.argv[1]
    # sys.path[0] is this script's folder; the engine modules live in the cwd.
    sys.path.insert(0, os.getcwd())
    suite = unittest.defaultTestLoader.loadTestsFromName(module)
    loaded = ids(suite)  # before the run, which empties the suite
    stream = io.StringIO()
    runner = unittest.TextTestRunner(stream=stream, verbosity=2, resultclass=Collect)
    result = runner.run(suite)
    sys.stderr.write(stream.getvalue())
    records = list(result.records.values())
    records += [{"id": i, "outcome": "error", "detail": "NO_OUTCOME: loaded, but nothing was reported for it"} for i in loaded if i not in result.records]
    if not result.wasSuccessful() and all(RANK[r["outcome"]] < RANK["fail"] for r in records):
        records.append({"id": module, "outcome": "error", "detail": "unittest reports a failure that no record shows"})
    print(json.dumps(records))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
