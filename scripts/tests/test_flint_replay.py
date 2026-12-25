"""scripts/flint_replay.py: its own reading of the paths, and (with python-flint) that it sees what is wrong."""
import copy
import importlib.util
import json
import random
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
ENGINE = REPO / "engine"
sys.path.append(str(ENGINE))  # at the end: nothing in engine/ may stand in for another module here
SPEC = importlib.util.spec_from_file_location("flint_replay", REPO / "scripts" / "flint_replay.py")
R = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R)

import a14_checker as K  # noqa: E402
from a9_partition import box_for  # noqa: E402

FLINT = importlib.util.find_spec("flint") is not None


class Paths(unittest.TestCase):
    def test_cells_are_those_of_the_engine(self):
        rng, q = random.Random(1), SimpleNamespace(domain=(F(-3), F(2), F(-1, 3), F(5)), depth=9)
        for _ in range(200):
            path = "".join(rng.choices("0123", k=rng.randint(0, 9)))
            self.assertEqual(R.cell(q.domain, path), box_for(q, path))

    def test_tiles(self):
        for good in ([""], ["0", "1"], ["2", "3"], ["0", "12", "13"], ["02", "0300", "0301", "031", "1"]):
            self.assertTrue(R.tiles(good), good)
        for bad in ([], ["0"], ["0", "2"], ["0", "1", "2", "3"], ["0", "0", "1"], ["", "0", "1"], ["0", "12"], ["0", "1", "10", "11"], ["", ""]):
            self.assertFalse(R.tiles(bad), bad)


@unittest.skipUnless(FLINT, "python-flint is not installed")
class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = json.loads((ENGINE / "proofs_a9" / "householder-4.json").read_text(encoding="utf-8"))
        cls.claim, cls.certificate = d["claim"], d["certificate"]

    def changed(self, change):
        c = copy.deepcopy(self.certificate)
        change(c)
        return R.check(self.claim, c, depth=4)

    def test_the_delivered_one_is_good(self):
        r = R.check(self.claim, self.certificate)
        self.assertTrue(r["good"], r)
        self.assertEqual(set(r["decided"]), {"COUPLED_BERNSTEIN", "BERNSTEIN22"})

    def test_every_wrong_tag_is_contradicted(self):
        """Each decided cell once with the opposite claim, in certificates of three families."""
        other, seen = dict(INSIDE="OUTSIDE", OUTSIDE="INSIDE"), set()
        for name in ("householder-4", "companion-8", "kahan-6"):
            d = json.loads((ENGINE / "proofs_a9" / f"{name}.json").read_text(encoding="utf-8"))
            for leaf in d["certificate"]["leaves"]:
                tag = leaf["proof"]["tag"]
                if tag in other:
                    c = copy.deepcopy(d["certificate"])
                    next(x for x in c["leaves"] if x["path"] == leaf["path"])["proof"]["tag"] = other[tag]
                    r = R.check(d["claim"], c)
                    self.assertEqual((r["contradicted"], r["good"]), ([leaf["path"]], False))
                    seen.add(tag)
        self.assertEqual(seen, {"INSIDE", "OUTSIDE"})

    def test_an_undecided_cell_that_is_claimed(self):
        """Neither side holds on a whole cell that the boundary crosses."""
        path = next(x["path"] for x in self.certificate["leaves"] if x["proof"]["tag"] == "UNKNOWN")
        for tag in ("INSIDE", "OUTSIDE"):
            def claim(c):
                next(x for x in c["leaves"] if x["path"] == path)["proof"].update(tag=tag, method="NONE")
            self.assertFalse(self.changed(claim)["good"])

    def test_a_gap_a_wrong_bound_and_another_claim(self):
        self.assertFalse(self.changed(lambda c: c["leaves"].pop())["tiles"])
        self.assertFalse(self.changed(lambda c: c["leaves"].pop())["good"])
        self.assertFalse(self.changed(lambda c: c.update(interval=["9", "31"]))["good"])
        self.assertFalse(R.check(dict(self.claim, target_unknown="1/2"), self.certificate, depth=4)["good"])

    def test_a_tag_holds_at_every_point(self):
        """Random matrices and cells against the exact test of the engine at points of the cell, its corners among them."""
        rng, seen = random.Random(7), {"INSIDE": 0, "OUTSIDE": 0, None: 0}
        number = lambda: F(rng.randint(-6, 6), rng.randint(1, 4))
        for _ in range(300):
            n = rng.randint(1, 4)
            a = [[(number(), number()) for _ in range(n)] for _ in range(n)]
            eps, x, y = F(rng.randint(1, 8), 4), number(), number()
            b = (x, x + F(1, rng.randint(1, 12)), y, y + F(1, rng.randint(1, 12)))
            tag = R.Balls(a, eps).tag(b)
            seen[tag] += 1
            if tag:
                q = SimpleNamespace(n=n, a=a, eps=eps)
                for i, j in [(0, 0), (0, 1), (1, 0), (1, 1)] + [(F(rng.randint(0, 8), 8), F(rng.randint(0, 8), 8)) for _ in range(6)]:
                    z = (b[0] + i * (b[1] - b[0]), b[2] + j * (b[3] - b[2]))
                    self.assertEqual(K.positive(K.gram(q, z, F(0))), tag == "OUTSIDE")
        self.assertGreater(min(seen.values()), 20, seen)


if __name__ == "__main__":
    unittest.main()
