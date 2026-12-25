"""The definitions of formal/CheckerLemmas.lean, written again in Python line by line, give what the code computes. Exact numbers, random cases.

The theorems speak of these definitions, not of the code. Until 2026-12-25 the two had been compared by eye only. This is no proof
either: it shows agreement on the cases tried, and the Python lines below still have to be read next to the Lean ones.
"""
import random
import re
import sys
import unittest
from fractions import Fraction as F
from math import isqrt
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / "engine"))  # at the end: nothing in engine/ may stand in for another module here

import a14_checker as K  # noqa: E402
import poly_cert as P  # noqa: E402
from a9_partition import box_for  # noqa: E402


# def rest : fun i j => H i.succ j.succ - H i.succ 0 * H 0 j.succ / H 0 0
def rest(h):
    n = len(h) - 1
    return [[h[i + 1][j + 1] - h[i + 1][0] * h[0][j + 1] / h[0][0] for j in range(n)] for i in range(n)]


# def pivots : 0, _ => True ; n + 1, H => 0 < H 0 0 ∧ pivots n (rest H)
def pivots(h):
    return not h or h[0][0] > 0 and pivots(rest(h))


# gramRe = (∑ k, (P k i * P k j + Q k i * Q k j)) - if i = j then c else 0 ;  gramIm = ∑ k, (P k i * Q k j - Q k i * P k j)
# realMatrix = [[gramRe, -gramIm], [gramIm, gramRe]]
def real_matrix(p, q, c):
    n = range(len(p))
    re_ = [[sum(p[k][i] * p[k][j] + q[k][i] * q[k][j] for k in n) - (c if i == j else 0) for j in n] for i in n]
    im = [[sum(p[k][i] * q[k][j] - q[k][i] * p[k][j] for k in n) for j in n] for i in n]
    return [re_[i] + [-x for x in im[i]] for i in n] + [im[i] + re_[i] for i in n]


# def Box.half : false, _ => the lower or the upper half in x ; true, _ => in y
def half(b, axis, upper):
    x0, x1, y0, y1 = b
    if not axis:
        return ((x0 + x1) / 2, x1, y0, y1) if upper else (x0, (x0 + x1) / 2, y0, y1)
    return (x0, x1, (y0 + y1) / 2, y1) if upper else (x0, x1, y0, (y0 + y1) / 2)


class Definitions(unittest.TestCase):
    def test_the_matrix_and_the_pivots(self):
        rng, seen = random.Random(3), {True: 0, False: 0}
        number = lambda: F(rng.randint(-5, 5), rng.randint(1, 4))
        for _ in range(600):
            n = rng.randint(1, 4)
            a, z, eps = [[(number(), number()) for _ in range(n)] for _ in range(n)], (number(), number()), F(rng.randint(0, 6), 4)
            p, q = ([[(z[c] if i == j else 0) - a[i][j][c] for j in range(n)] for i in range(n)] for c in (0, 1))
            h = K.gram(SimpleNamespace(n=n, a=a, eps=eps), z, F(0))
            self.assertEqual(h, real_matrix(p, q, eps ** 2))
            self.assertEqual(K.positive(h), pivots(h))
            seen[pivots(h)] += 1
        self.assertGreater(min(seen.values()), 100, seen)

    def test_pivots_of_any_symmetric_matrix(self):
        rng, seen = random.Random(4), {True: 0, False: 0}
        for _ in range(600):
            n = rng.randint(1, 5)
            h = [[F(0)] * n for _ in range(n)]
            for i in range(n):
                for j in range(i + 1):
                    h[i][j] = h[j][i] = F(rng.randint(-3, 3) + 5 * (i == j), rng.randint(1, 3))
            self.assertEqual(K.positive(h), pivots(h))
            seen[pivots(h)] += 1
        self.assertGreater(min(seen.values()), 100, seen)

    def test_the_root(self):
        """isqrt_encloses: k / S <= sqrt(p/q) < (k + 1) / S with k = isqrt(p*S*S / q). The code gives (k/S, (k+1)/S), or an exact root twice."""
        rng, exact = random.Random(5), 0
        for _ in range(2000):
            x = F(rng.randint(0, 10 ** rng.randint(0, 30)), rng.randint(1, 10 ** rng.randint(0, 30)))
            x = x * x if rng.random() < .2 and x.denominator < 10 ** 5 else x
            for bounds, s in ((K.sqrt_bounds, 10 ** 12), (P.sqrt_bounds, P.SCALE)):
                k = isqrt(x.numerator * s * s // x.denominator)
                low = F(k, s)
                self.assertEqual(bounds(x), (low, low if low * low == x else F(k + 1, s)))
                exact += low * low == x
        self.assertGreater(exact, 20)

    def test_the_halves(self):
        rng, q = random.Random(6), SimpleNamespace(domain=(F(-3), F(2), F(-1, 3), F(5)), depth=9)
        for _ in range(200):
            path, b = "".join(rng.choices("0123", k=rng.randint(0, 9))), q.domain
            for digit in map(int, path):
                b = half(b, *divmod(digit, 2))
            self.assertEqual(b, box_for(q, path))

    def test_the_lean_lines_are_still_the_ones_quoted_here(self):
        text = re.sub(r"\s+", " ", (REPO / "formal" / "CheckerLemmas.lean").read_text(encoding="utf-8"))
        for line in ("fun i j => H i.succ j.succ - H i.succ 0 * H 0 j.succ / H 0 0",
                     "| 0, _ => True | n + 1, H => 0 < H 0 0 ∧ pivots n (rest H)",
                     "(∑ k, (P k i * P k j + Q k i * Q k j)) - if i = j then c else 0",
                     ": K := ∑ k, (P k i * Q k j - Q k i * P k j)",
                     "(fun i => Fin.addCases (fun j => gramRe P Q c i j) (fun j => -gramIm P Q i j) b) (fun i => Fin.addCases (fun j => gramIm P Q i j) (fun j => gramRe P Q c i j) b) a",
                     "(Nat.sqrt (p * S * S / q) : ℝ) / S ≤ Real.sqrt ((p : ℝ) / q)",
                     "| false, false => ⟨b.x0, (b.x0 + b.x1) / 2, b.y0, b.y1⟩ | false, true => ⟨(b.x0 + b.x1) / 2, b.x1, b.y0, b.y1⟩",
                     "| true, false => ⟨b.x0, b.x1, b.y0, (b.y0 + b.y1) / 2⟩ | true, true => ⟨b.x0, b.x1, (b.y0 + b.y1) / 2, b.y1⟩"):
            self.assertIn(line, text)


if __name__ == "__main__":
    unittest.main()
