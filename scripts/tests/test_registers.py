"""The registers of formulas, methods and controls: complete, unique, and pointing at code and tests that exist.
The formulas that can be tried on small cases are tried here, with exact numbers. Standard library only; no native library."""
from __future__ import annotations

import ast
import csv
import itertools
import json
import random
import re
import sys
import unittest
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
ENGINE = REPO / "engine"
REST = REPO / "docs" / "registers" / "CG_FORMULAS_METHODS_REST.tsv"
TOPICS = REPO / "docs" / "registers" / "CG_CONTROL_TOPICS.tsv"
CONTROLS = REPO / "docs" / "registers" / "CG_CONTROLS_C13_C28.tsv"
sys.path.append(str(ENGINE))  # at the end: nothing in engine/ may stand in for another module here

import a14_checker as K  # noqa: E402
import a17e_transfer as E  # noqa: E402
import poly_cert as P  # noqa: E402

NOTE = {"CORRECTION", "PRECISION"}  # remarks on an entry, not entries


def rows(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


@lru_cache(maxsize=None)
def names(path: Path) -> frozenset[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return frozenset(n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef)))


def rational(rng: random.Random) -> F:
    return F(rng.randint(-6, 6), rng.randint(1, 4))


def model(rng: random.Random, n: int, eps: F) -> SimpleNamespace:
    """What the checker needs to know of a claim."""
    return SimpleNamespace(n=n, eps=eps, a=[[(rational(rng), rational(rng)) for _ in range(n)] for _ in range(n)])


def outside(q: SimpleNamespace, z: tuple[F, F]) -> bool:
    return K.positive(K.gram(q, z, F(0)))


def det(m: list[list[F]]) -> F:
    if not m:
        return F(1)
    return sum((-1) ** j * m[0][j] * det([r[:j] + r[j + 1:] for r in m[1:]]) for j in range(len(m)))


def subsets(n: int) -> list[frozenset[int]]:
    return [frozenset(c) for k in range(n + 1) for c in itertools.combinations(range(n), k)]


class Registers(unittest.TestCase):
    def entries(self) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        files = [ENGINE / "CG_FORMULAS.tsv", ENGINE / "CG_METHODS.tsv", REST, *sorted(ENGINE.glob("A*_FORMULAS_METHODS.tsv"))]
        for path in files:
            for r in rows(path)[1:]:
                self.assertRegex(r[0], r"^CG-[FM]\d\d\d?$", path.name)
                if r[1] not in NOTE:
                    found.setdefault(r[0], []).append(path.name)
        return found

    def test_every_id_has_one_entry(self):
        found = self.entries()
        self.assertEqual({k: v for k, v in found.items() if len(v) != 1}, {})
        # All that there are, so that a new entry, a lost one and a wrong number are all noticed. F31 is a duplicate of F22 and
        # retired; F73 to F80, M59 and M60 were reserved and never used.
        formulas = set(range(1, 104)) - {31, *range(73, 81)}
        methods = set(range(1, 102)) - {59, 60}
        self.assertEqual(set(found), {f"CG-F{i:02}" for i in formulas} | {f"CG-M{i:02}" for i in methods})

    def test_code_and_checks_exist(self):
        table = rows(REST)
        self.assertEqual({len(r) for r in table}, {7})
        for r in table[1:]:
            for ref in r[4].split("; "):
                with self.subTest(r[0], ref=ref):
                    if "/" in ref:
                        self.assertTrue((REPO / ref).is_file())
                    else:
                        module, name = ref.split(".")
                        self.assertIn(name, names(ENGINE / f"{module}.py"))
            if r[6].startswith("NONE: "):
                continue
            for ref in r[6].split("; "):
                with self.subTest(r[0], check=ref):
                    path, name = ref.split(":")
                    self.assertIn(name, names(REPO / path))

    def test_controls(self):
        table = rows(TOPICS)[1:]
        self.assertEqual(len(table), 11)
        ids = [c for r in table for c in r[2].split()]
        self.assertEqual(sorted(ids), [f"C{i:02}" for i in range(1, 29)])
        # Every number has its text: twelve were delivered with the engine, the rest comes from the later reports.
        first, rest = rows(ENGINE / "CG_COMPLIANCE.tsv"), rows(CONTROLS)
        self.assertEqual(first[0], rest[0])
        self.assertEqual([r[0] for r in first[1:] + rest[1:]], [f"CG-C{i:02}" for i in range(1, 29)])
        self.assertTrue(all(len(r) == 6 and all(x.strip() for x in r) for r in rest))


TILES = frozenset(range(3))


def knowledge(truth: frozenset[int]) -> list[tuple[frozenset[int], frozenset[int]]]:
    """Every pair (certified inside, certified outside) that is right for this set of tiles."""
    return [(i, o) for i in subsets(3) if i <= truth for o in subsets(3) if not o & truth]


class Formulas(unittest.TestCase):
    def test_f32(self):
        rng, hits = random.Random(32), 0
        for _ in range(400):
            q = model(rng, 2, F(rng.randint(1, 12), 2))
            z, v = (rational(rng), rational(rng)), [(rational(rng), rational(rng)) for _ in range(2)]
            w = [K.csum(K.mul(K.add(K.scale(q.a[i][j], -1), z if i == j else K.Z), v[j]) for j in range(2)) for i in range(2)]
            if q.eps ** 2 * sum(map(K.norm, v)) - sum(map(K.norm, w)) > 0:
                hits += 1
                self.assertFalse(outside(q, z))
        self.assertGreater(hits, 50)

    def test_f33(self):
        rng = random.Random(33)
        for _ in range(20):
            q = SimpleNamespace(eps=F(rng.randint(1, 6), 2))
            v, r = ([tuple((rational(rng), rational(rng)) for _ in range(3)) for _ in range(2)] for _ in range(2))
            box = (F(-1), F(1, 2), F(0), F(2))
            c = [x for row in K.controls(q, box, v, r) for x in row]

            def at(p, z):
                return K.norm(K.csum(K.mul(a, w) for a, w in zip(p, K.powers(z, 2))))

            for i, j in itertools.product(range(5), repeat=2):
                z = (box[0] + (box[1] - box[0]) * F(i, 4), box[2] + (box[3] - box[2]) * F(j, 4))
                value = q.eps ** 2 * sum(at(p, z) for p in v) - sum(at(p, z) for p in r)
                self.assertTrue(min(c) <= value <= max(c))

    def test_f35(self):
        rng = random.Random(35)
        numbers = [F(0), F(1), F(1, 9), F(2)] + [F(rng.randint(0, 10 ** 6), rng.randint(1, 10 ** 6)) for _ in range(200)]
        for bounds in (P.sqrt_bounds, K.sqrt_bounds):
            for x in numbers:
                lo, hi = bounds(x)
                self.assertTrue(lo * lo <= x <= hi * hi)
                self.assertEqual(lo == hi, lo * lo == x)

    def test_f36(self):
        rng, seen = random.Random(36), set()
        for _ in range(300):
            n = rng.randint(1, 4)
            b = [[rational(rng) for _ in range(n)] for _ in range(n)]
            shift = F(rng.randint(-8, 3))
            h = [[sum(b[k][i] * b[k][j] for k in range(n)) + (shift if i == j else 0) for j in range(n)] for i in range(n)]
            minors = all(det([r[:k] for r in h[:k]]) > 0 for k in range(1, n + 1))
            self.assertEqual(K.positive(h), minors)
            seen.add(minors)
        self.assertEqual(seen, {True, False})

    def test_f39(self):
        rng, hits = random.Random(39), 0
        for _ in range(300):
            q = model(rng, 2, F(rng.randint(0, 6), 2))
            z = (rational(rng), rational(rng))
            if outside(q, z):
                hits += 1
                self.assertTrue(outside(SimpleNamespace(n=2, a=q.a, eps=q.eps * F(rng.randint(0, 4), 4)), z))
        self.assertGreater(hits, 50)

    def test_f40(self):
        """All sets and all right certificates on three tiles. The first pair of bounds needs A to be a subset of B."""
        wrong = 0
        for a, b in itertools.product(subsets(3), repeat=2):
            d = len(b) - len(a)
            for (ia, oa), (ib, ob) in itertools.product(knowledge(a), knowledge(b)):
                self.assertTrue(len(ib) + len(oa) - 3 <= d <= 3 - len(ob) - len(ia))
                self.assertLessEqual(d, len(TILES - (ob | ia)))
                if a <= b:
                    self.assertLessEqual(len(ib & oa), d)
                else:
                    wrong += len(ib & oa) > d
        self.assertGreater(wrong, 0)

    def test_f40_no_better_bound_exists(self):
        """Both pairs of bounds are reached by sets that fit the same certificates."""
        free: dict[tuple, list[int]] = {}
        nested: dict[tuple, list[int]] = {}
        for a, b in itertools.product(subsets(3), repeat=2):
            for k in itertools.product(knowledge(a), knowledge(b)):
                free.setdefault(k, []).append(len(b) - len(a))
                if a <= b:
                    nested.setdefault(k, []).append(len(b) - len(a))
        for ((ia, oa), (ib, ob)), d in free.items():
            self.assertEqual((min(d), max(d)), (len(ib) + len(oa) - 3, 3 - len(ob) - len(ia)))
        for ((ia, oa), (ib, ob)), d in nested.items():
            self.assertEqual((min(d), max(d)), (len(ib & oa), len(TILES - (ob | ia))))

    def test_m41(self):
        """The delivered sweep of nine cases records that deriving narrowed nothing, and both programs agree on it."""
        example = json.loads((ENGINE / "A17c_example.json").read_text(encoding="utf-8"))
        for table in (example["comparison"], E.evaluate(example["records"])):
            self.assertEqual([r["gain"] for r in table["rows"]], ["0"] * 9)
            for r in table["rows"]:
                (low, high), (new_low, new_high) = (map(F, r[k]) for k in ("raw", "derived"))
                self.assertEqual(F(r["gain"]), (high - low) - (new_high - new_low))

    def test_f49(self):
        for low, mid, high in itertools.product(subsets(3), repeat=3):
            if low <= mid <= high:
                for (i, _), (_, o) in itertools.product(knowledge(low), knowledge(high)):
                    self.assertTrue(len(i) <= len(mid) <= 3 - len(o))

    def test_f51(self):
        rng = random.Random(51)
        for _ in range(100):
            w = [F(rng.randint(0, 9), rng.randint(1, 5)) for _ in range(6)]
            for k in range(7):
                self.assertEqual(sum(sorted(w, reverse=True)[:k]), max(sum(c) for c in itertools.combinations(w, k)))

    def test_f53_f54(self):
        for truth in subsets(3):
            for (i, o), (j, p) in itertools.product(knowledge(truth), repeat=2):
                low, high, new_low, new_high = len(i), 3 - len(o), len(i | j), 3 - len(o | p)
                self.assertTrue(low <= new_low <= len(truth) <= new_high <= high)
                self.assertGreaterEqual((high - low) - (new_high - new_low), 0)


if __name__ == "__main__":
    unittest.main()
