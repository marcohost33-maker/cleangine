"""The small model behind docs/ADR-006 keeps finding what the ADR says it finds."""
import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("activation_model", Path(__file__).resolve().parents[2] / "docs" / "models" / "activation_model.py")
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class ActivationModel(unittest.TestCase):
    def test_proposal_holds(self):
        self.assertEqual(M.check(rollback=False), (2304, {}))
        self.assertEqual(M.check(decisions=("A",)), (170031, {}))

    def test_each_part_is_needed(self):
        for kw, expected in (
            (dict(anchored=False, rollback=False), {"TWICE", "BUDGET"}),
            (dict(anchored=False, clients=1), {"BUDGET"}),
            (dict(by_head=False, rollback=False), {"STUCK"}),
            (dict(intent_first=False, rollback=False), {"TWICE", "BUDGET"}),
        ):
            with self.subTest(**kw):
                self.assertEqual(set(M.check(**kw)[1]), expected)

    def test_traces_are_real_paths(self):
        trace = M.check(anchored=False, clients=1)[1]["BUDGET"]
        self.assertIn("an earlier copy of the ledger directory is restored", trace)
        self.assertLess(trace.index("client 0 prepares A"), trace.index("client 0 prepares B"))


if __name__ == "__main__":
    unittest.main()
