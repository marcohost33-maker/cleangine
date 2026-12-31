"""scripts/flint_replay.py: its own reading of the paths, and (with python-flint) that it sees what is wrong."""
import copy
import gzip
import importlib.util
import json
import random
import sys
import unittest
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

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


class Delivered(unittest.TestCase):
    def test_all_are_found_with_their_claims(self):
        """One less, or one that nobody counted, is noticed."""
        found = R.delivered()
        self.assertEqual(len(found), R.DELIVERED)
        self.assertEqual(sum(name.startswith("proofs_a9/") for name, _, _ in found), 21)
        for _, o, c in found:
            self.assertEqual(R.digest(o), c["claim_sha256"])

    def test_what_is_no_claim(self):
        o = json.loads((ENGINE / "a14_examples" / "claim.json").read_text(encoding="utf-8"))
        R.claim_of(o)
        self.assertEqual(R.claim_of(o | dict(epsilon="0"))[1], 0)  # the contract of a claim allows it
        for wrong in (dict(epsilon="-1/2"), dict(domain=["1", "1", "0", "1"]), dict(domain=["0", "1", "1", "0"]),
                      dict(domain=["0", "1"]), dict(matrix=[]), dict(matrix=o["matrix"][:1])):
            self.assertRaises(ValueError, R.claim_of, o | wrong)

    def test_precision(self):
        """Ordinary claims keep 192 bits, and a ratio of 10^60 between the numbers of a claim gets more."""
        o = json.loads((ENGINE / "a14_examples" / "claim.json").read_text(encoding="utf-8"))
        self.assertEqual(R.precision(*R.claim_of(o)), 192)
        a, eps, domain = R.claim_of(o)
        a[0][0] = (a[0][0][0] + 10**60, a[0][0][1])
        self.assertGreater(R.precision(a, eps, domain), 192 + 2 * len(a) * 150)
        self.assertEqual(R.precision([[(F(0), F(0))]], F(0), domain), 192)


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
        self.assertEqual(set(r["proven"]), {"COUPLED_BERNSTEIN", "BERNSTEIN22"})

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

    def test_a_corner_on_the_boundary(self):
        """[[0,1],[0,0]]: sigma_min(zI-A) is |z|^2 / s with s = (1+sqrt(1+4|z|^2))/2, so it is 1/2 at |z|^2 = 3/4, and 1 at |z|^2 = 2."""
        one, a = F(1), [[(F(0), F(0)), (F(1), F(0))], [(F(0), F(0)), (F(0), F(0))]]
        balls = R.Balls(a, one)
        inside, across, beyond = (F(0), one, F(0), one), (F(0), one, F(0), one + F(1, 50)), (one, F(2), one, F(2))
        self.assertEqual([balls.equal(z) for z in ((one, one), (one, -one), (F(0), F(0)), (one, F(0)), (F(3), F(0)))], [True, True, False, False, False])
        self.assertEqual(balls.replay(inside, "INSIDE", R.DEPTH), "touching")
        self.assertEqual(balls.replay(inside, "OUTSIDE", R.DEPTH), "contradicted")
        self.assertEqual(balls.replay(beyond, "OUTSIDE", R.DEPTH), "contradicted")  # OUTSIDE says greater than eps on the closed cell
        self.assertEqual(balls.replay(across, "INSIDE", R.DEPTH), "contradicted")
        self.assertEqual(balls.replay((one, F(2), one + F(1, 50), F(2)), "OUTSIDE", R.DEPTH), "proven")
        self.assertEqual([balls.replay(inside, "INSIDE", depth) for depth in (0, 18, 22)], ["undecided", "undecided", "touching"])  # a thousandth of the sides
        self.assertEqual(R.Balls(a, F(999, 1000)).replay(inside, "INSIDE", 3), "undecided")

    def test_the_boundary_runs_along_a_side(self):
        """A delivered cell. Beside the part with the corner on the boundary another one stays open at every depth, and it has no such corner."""
        a, b = [[(F(0), F(1, 2)), (F(1), F(0))], [(F(1), F(0)), (F(0), F(-1, 2))]], (F(-3, 4), F(-1, 2), F(-1, 2), F(0))
        balls = R.Balls(a, F(1, 2))
        self.assertTrue(balls.equal((b[1], b[2])))
        self.assertEqual(balls.replay(b, "INSIDE", R.DEPTH), "touching")
        self.assertEqual(balls.replay(b, "OUTSIDE", R.DEPTH), "contradicted")
        self.assertEqual(R.Balls(a, F(499, 1000)).replay(b, "INSIDE", R.DEPTH), "contradicted")

    def test_one_vector_does_not_serve(self):
        """Entries 1 and 100000. The last singular vector turns within the cell, adj(M(z))u turns with it. On the cell sigma_min is between 0.9 and 1.01."""
        a, b = [[(F(0), F(0)), (F(1), F(0))], [(F(10**5), F(0)), (F(3, 2), F(0))]], (F(-1), F(1), F(-1), F(1))
        large, small = R.Balls(a, F(101, 100)), R.Balls(a, F(9, 10))
        self.assertEqual([large.replay(b, "INSIDE", 0), large.replay(b, "OUTSIDE", 0)], ["proven", "contradicted"])
        with mock.patch.object(R.Balls, "adjugate", lambda *_: False):
            self.assertEqual(large.replay(b, "INSIDE", 6), "undecided")
        self.assertEqual([small.replay(b, "OUTSIDE", 6), small.replay(b, "INSIDE", 6)], ["proven", "contradicted"])

    def test_numbers_of_very_different_size(self):
        """Delivered random claims. An eigenvalue 10^-13 beside a cell of size 10^16 needs 170 halvings, one inside a cell with entries up to 10^28 needs 45."""
        for name, bounds, tag, limit in (("A17g4_RANGE.jsonl.gz", ["0", "25" + "0" * 30], "OUTSIDE", "CLOSER"), ("A17g4_RANGE_2.jsonl.gz", ["36", "36"], "INSIDE", "DEPTH")):
            rows = [json.loads(x) for x in gzip.decompress((ENGINE / name).read_bytes()).splitlines()]
            found = [(r["claim"], v["certificate"]) for r in rows if "runs" in r and r["claim"]["epsilon"] in ("0", "1/100000000") for v in r["runs"].values() if v.get("certificate", {}).get("interval") == bounds]
            self.assertTrue(found)
            self.assertTrue(all(R.check(*x)["good"] for x in found))
            with mock.patch.object(R, "CLOSER", 120):
                self.assertFalse(all(R.check(*x, **({} if limit == "CLOSER" else dict(depth=24)))["good"] for x in found))

    def test_adjugate_against_the_exact_test_of_the_engine(self):
        """What adj(M(z))u proves on a part, against the exact test of the engine at 49 points of it."""
        rng, seen = random.Random(17), Counter()
        number = lambda: F(rng.randint(-6, 6), rng.randint(1, 4)) * rng.choice((1, 1, 1000))
        for _ in range(300):
            n = rng.randint(1, 4)
            a = [[(number(), number()) for _ in range(n)] for _ in range(n)]
            k, side = rng.randrange(n), F(rng.randint(1, 8), 4)
            b, eps = (a[k][k][0] - side / 3, a[k][k][0] + side, a[k][k][1] - side, a[k][k][1] + side / 2), F(rng.randint(1, 60), 8)
            balls, q = R.Balls(a, eps), SimpleNamespace(n=n, a=a, eps=eps)
            c = balls.acb(balls.q((b[0] + b[1]) / 2), balls.q((b[2] + b[3]) / 2))
            d = balls.acb(balls.arb(0, balls.q((b[1] - b[0]) / 2).upper()), balls.arb(0, balls.q((b[3] - b[2]) / 2).upper()))
            got = balls.adjugate(balls.one * c - balls.a, d)
            points = [(b[0] + F(i, 6) * (b[1] - b[0]), b[2] + F(j, 6) * (b[3] - b[2])) for i in range(7) for j in range(7)]
            if got:
                self.assertFalse(any(K.positive(K.gram(q, z, F(0))) for z in points))
            seen[got] += 1
        self.assertGreater(min(seen.values()), 40, seen)

    def test_equal_against_the_exact_test_of_the_engine(self):
        """sigma_min = eps: H is not positive definite for eps, but for every smaller one. Diagonal matrices give many such points."""
        rng, seen = random.Random(11), Counter()
        for _ in range(400):
            n = rng.randint(1, 3)
            a = [[(F(rng.randint(-1, 1)), F(rng.randint(-1, 1))) if i == j else (F(0), F(0)) for j in range(n)] for i in range(n)]
            z, eps = (F(rng.randint(-2, 2)), F(rng.randint(-2, 2))), F(rng.randint(1, 2))
            tests = [K.positive(K.gram(SimpleNamespace(n=n, a=a, eps=e), z, F(0))) for e in (eps, eps - F(1, 10 ** 6))]
            got = R.Balls(a, eps).equal(z)
            self.assertEqual(got, tests == [False, True])
            seen[got] += 1
        self.assertGreater(min(seen.values()), 40, seen)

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

    def test_corners_hold_at_every_point(self):
        """What the four corners prove, against the exact test of the engine inside the part and on its edges."""
        rng, seen = random.Random(5), Counter()
        number = lambda: F(rng.randint(-6, 6), rng.randint(1, 4))
        for _ in range(300):
            n = rng.randint(1, 3)
            a = [[(number(), number()) for _ in range(n)] for _ in range(n)]
            eps, x, y = F(rng.randint(1, 6), 4), number(), number()
            b, q = (x, x + F(1, rng.randint(1, 4)), y, y + F(1, rng.randint(1, 4))), SimpleNamespace(n=n, a=a, eps=eps)
            got = R.Balls(a, eps).corners(b)
            points = [(b[0] + F(i, 6) * (b[1] - b[0]), b[2] + F(j, 6) * (b[3] - b[2])) for i in range(7) for j in range(7)]
            holds = all(K.positive(K.gram(q, z, F(0))) for z in points)
            self.assertTrue(holds or not got)
            seen[got] += 1
        self.assertGreater(min(seen.values()), 40, seen)

    def test_corners_need_the_bend(self):
        """A disk inside a part touches no corner. And at the exact limit, r^2 + s^2 = |corner|^2 - eps^2, nothing is proven."""
        zero, part = [[(F(0), F(0))]], (F(-1), F(1), F(-1), F(1))
        self.assertFalse(R.Balls(zero, F(1, 2)).corners(part))
        self.assertEqual(R.Balls(zero, F(1, 2)).replay(part, "OUTSIDE", 0), "undecided")
        side = (F(1), F(2), F(0), F(1))  # nearest corner 1, r^2 + s^2 = 1/2
        self.assertTrue(R.Balls(zero, F(7, 10)).corners(side))
        self.assertFalse(R.Balls(zero, F(71, 100)).corners(side))

    def test_corners_never_speak_for_inside(self):
        """Balls alone leave this part open, the corners show OUTSIDE. The claim INSIDE must not profit from that."""
        a = [[(F(5, 2), F(1, 3)), (F(-5), F(0))], [(F(-3, 2), F(0)), (F(1), F(1, 2))]]
        balls, b = R.Balls(a, F(1)), (F(-3, 4), F(1, 4), F(-2), F(-1))
        self.assertIsNone(balls.tag(b))
        self.assertEqual([balls.replay(b, tag, 0) for tag in ("OUTSIDE", "INSIDE")], ["close", "undecided"])

    def test_a_cell_very_close_to_eps(self):
        """A delivered cell where sigma_min^2 - eps^2 is 3e-21 at a corner; for a slightly larger eps the claim is wrong and is not proven."""
        rows = (json.loads(x) for x in gzip.decompress((ENGINE / "A17g2j_HELDOUT_2.jsonl.gz").read_bytes()).splitlines())
        o = next(r for r in rows if r.get("label") == "hilbert-8-narrow")["claim"]
        (a, eps, domain), path = R.claim_of(o), "013310"
        b = R.cell(domain, path)
        self.assertEqual(R.Balls(a, eps).replay(b, "OUTSIDE", R.DEPTH), "close")
        self.assertEqual(R.Balls(a, eps + F(1, 10**20)).replay(b, "OUTSIDE", 6), "undecided")
        self.assertNotIn(R.Balls(a, eps).replay(b, "INSIDE", 6), ("proven", "close", "touching"))


if __name__ == "__main__":
    unittest.main()
