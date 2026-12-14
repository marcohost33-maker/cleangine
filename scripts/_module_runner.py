"""Run one engine test module and print one JSON record per test (internal helper).

Called by run_suite.py in a fresh interpreter, with the engine directory as cwd.
The last line of stdout is a JSON list of {"id", "outcome", "detail"} records.
outcome is one of: pass, fail, error, skip.
"""
from __future__ import annotations

import io
import json
import os
import sys
import traceback
import unittest


class Collect(unittest.TextTestResult):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.records: list[dict] = []

    def _add(self, test, outcome, err=None):
        detail = ""
        if err is not None:
            detail = "".join(traceback.format_exception(*err))[-4000:]
        self.records.append({"id": test.id(), "outcome": outcome, "detail": detail})

    def addSuccess(self, test):
        super().addSuccess(test)
        self._add(test, "pass")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._add(test, "fail", err)

    def addError(self, test, err):
        super().addError(test, err)
        self._add(test, "error", err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.records.append({"id": test.id(), "outcome": "skip", "detail": reason})


def main() -> int:
    module = sys.argv[1]
    # sys.path[0] is this script's folder; the engine modules live in the cwd.
    sys.path.insert(0, os.getcwd())
    suite = unittest.defaultTestLoader.loadTestsFromName(module)
    stream = io.StringIO()
    runner = unittest.TextTestRunner(stream=stream, verbosity=2, resultclass=Collect)
    result = runner.run(suite)
    sys.stderr.write(stream.getvalue())
    records = result.records
    # A module that fails to import shows up as a single error record.
    for test, err in result.errors:
        if not any(r["id"] == test.id() for r in records):
            records.append({"id": test.id(), "outcome": "error", "detail": err[-4000:]})
    print(json.dumps(records))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
