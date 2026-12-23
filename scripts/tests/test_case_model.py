"""The model of step 6 of docs/ADR-006 (starts of single cases) keeps finding what the ADR says it finds."""
import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("case_model", Path(__file__).resolve().parents[2] / "docs" / "models" / "case_model.py")
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class CaseModel(unittest.TestCase):
    def test_proposal_holds_and_runs_to_the_end(self):
        for kw, states, facts in (
            (dict(), 44219, {"COMPLETE", "DISPUTED"}),
            (dict(clients=1, cases=2), 76341, {"COMPLETE", "DISPUTED"}),
            (dict(cases=2, active=True), 5879, {"COMPLETE", "DISPUTED"}),
            (dict(clients=1, decisions=("A", "B"), active=True), 45152, {"COMPLETE", "DISPUTED"}),
            (dict(clients=3, cases=2, rollback=False), 9497, {"COMPLETE"}),
        ):
            with self.subTest(**kw):
                n, bad, seen = M.check(**kw)
                self.assertEqual((n, bad, set(seen)), (states, {}, facts))

    def test_each_rule_is_needed(self):
        for kw, expected in (
            (dict(anchor_first=False, rollback=False), "TWICE"),
            (dict(anchor_first=False, rollback=False, clients=1), "TWICE"),
            (dict(in_ledger=False), "TWICE"),
            (dict(forfeit=False, rollback=False), "TWICE"),
            (dict(forfeit=False, rollback=False, clients=1), "TWICE"),
            (dict(anchored=False, clients=1, active=True), "TWICE"),
            (dict(need_active=False, rollback=False), "INACTIVE"),
            (dict(keep_charge=False, rollback=False), "REFUND"),
            (dict(reuse_file=False, rollback=False), "HANG"),
            (dict(resume=True, rollback=False), "TWICE"),
        ):
            with self.subTest(**kw):
                self.assertEqual(set(M.check(**kw)[1]), {expected})

    def test_the_restored_copy_is_what_breaks_a_start_kept_in_the_workspace(self):
        self.assertEqual(M.check(in_ledger=False, rollback=False)[1], {})
        self.assertIn("an earlier copy of the workspace of A is restored", M.check(in_ledger=False)[1]["TWICE"])

    def test_without_an_anchor_a_restored_ledger_is_enough(self):
        trace = M.check(anchored=False, clients=1, active=True)[1]["TWICE"]
        self.assertIn("an earlier copy of the ledger directory is restored", trace)

    def test_a_possible_refusal_does_not_hide_a_hang(self):
        self.assertEqual(set(M.check(reuse_file=False, clients=1)[1]), {"HANG"})

    def test_an_own_head_in_the_anchor_does_not_name_the_winner(self):
        self.assertEqual(M.check(resume=True, rollback=False, clients=1)[1], {})
        self.assertEqual(M.check(resume=True, rollback=False, name_attempt=True)[1], {})
        n, bad, _ = M.check(resume=True, name_attempt=True, rollback=False, clients=3, cases=2)
        self.assertEqual((n, bad), (122532, {}))

    def test_a_complete_run_needs_no_fault(self):
        trace = M.check(clients=1, cases=2, rollback=False)[2]["COMPLETE"]
        self.assertEqual(sum("begins work" in x for x in trace), 2)
        self.assertFalse([x for x in trace if "crash" in x or "lost" in x or "restored" in x])

    def test_bad_input_is_refused(self):
        self.assertRaises(TypeError, M.check, anchor=False)
        self.assertRaises(RuntimeError, M.check, cap=10)


if __name__ == "__main__":
    unittest.main()
