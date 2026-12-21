"""A17g2f tests: the independent area reference, its independence, and the shipped study file."""
import ast, json, unittest
from fractions import Fraction as F
from math import acos, atan, ceil, floor, pi, sqrt
from pathlib import Path
from unittest.mock import patch
import a17g2b_oracle as O
import a17g2d_bounds as B
import a17g2f_independent as I
import a17g2f_study as S
from cg_contract import Invalid, sha

ROOT = Path(__file__).resolve().parent
PI50 = F('3.14159265358979323846264338327950288419716939937510')     # truncated literature value
DOM = (F(-2), F(2), F(-2), F(2))


def raises(test, code, f, *a, **k):
    try: f(*a, **k)
    except Invalid as e: test.assertEqual(str(e), code); return
    except Exception as e: test.fail(f'{code} expected, got {type(e).__name__}: {e}')
    test.fail(f'{code} expected, nothing raised')


def meets(a, b): return a[0] <= b[1] and b[0] <= a[1]


def claim(matrix, eps='1/2', domain=('-2', '2', '-2', '2')):
    return dict(schema='cg-a3-claim-v1', matrix=matrix, epsilon=eps, domain=list(domain), depth=6, budget=64, target_unknown='1/3')


def diag(*v): return [[[str(v[i]) if i == j else '0', '0'] for j in range(len(v))] for i in range(len(v))]


def jordan(a, b): return [[[str(a), '0'], [str(b), '0']], [['0', '0'], [str(a), '0']]]


class Independence(unittest.TestCase):
    def test_the_reference_imports_nothing_of_the_oracle(self):
        tree = ast.parse((ROOT / 'a17g2f_independent.py').read_text()); seen = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import): self.assertEqual([a.name for a in n.names], ['heapq'])
            if isinstance(n, ast.ImportFrom): seen[n.module] = sorted(a.name for a in n.names)
            if isinstance(n, ast.Name): self.assertNotIn(n.id, ('float', 'eval', 'exec', '__import__'))
        self.assertEqual(sorted(seen), ['cg_contract', 'fractions', 'math'])
        self.assertEqual((seen['math'], seen['cg_contract']), (['isqrt'], ['need', 'parse']))
        src = (ROOT / 'a17g2f_independent.py').read_text()
        self.assertEqual([l for l in src.splitlines() if l.startswith('import ')], ['import heapq'])

    def test_no_float_literal_in_the_reference(self):
        for n in ast.walk(ast.parse((ROOT / 'a17g2f_independent.py').read_text())):
            if isinstance(n, ast.Constant): self.assertNotIsInstance(n.value, float)


class Roots(unittest.TestCase):
    def test_enclosure_and_exact_squares(self):
        for x in (F(0), F(1), F(2), F(9, 4), F(1, 3), F(10) ** 40, F(1, 10 ** 40)):
            lo, hi = I.root(x, 80); self.assertTrue(lo * lo <= x <= hi * hi and hi - lo <= F(1, 1 << 80))
        self.assertEqual(I.root(F(9, 4), 8), (F(3, 2), F(3, 2)))

    def test_rejects(self):
        for a in ((F(-1), 8), (2, 8), (F(2), 0), (F(2), 8.0)): raises(self, 'INDEPENDENT_ROOT', I.root, *a)

    def test_a_wrong_integer_root_is_caught_by_squaring(self):
        with patch.object(I, 'isqrt', lambda n: 1 + int(sqrt(n))): raises(self, 'INDEPENDENT_ROOT_NOT_ENCLOSING', I.root, F(2), 8)


class Arctangent(unittest.TestCase):
    def test_gregory_brackets(self):
        for x in (F(0), F(1, 239), F(1, 57), F(1, 8), F(1, 10), F(1, 3)):
            lo, hi = I._gregory(x, True, 120), I._gregory(x, False, 120)
            self.assertTrue(lo <= hi and hi - lo < F(1, 1 << 100)); self.assertAlmostEqual(float(lo), atan(x), delta=1e-15)
        self.assertEqual(I._gregory(F(0), True, 64), 0)

    def test_gregory_one_term_and_two_terms(self):
        # q = 1: the loop stops at the first partial sum with the right parity
        self.assertEqual(I._gregory(F(1, 2), False, 1), F(1, 2))             # x rounded up to the grid
        self.assertLessEqual(I._gregory(F(1, 2), True, 1), F(1, 2) - F(1, 24))

    def test_rounding_directions_on_coarse_grids(self):
        """On a grid of 2^-q with small q a wrong rounding direction moves a bound past the value."""
        for q in range(1, 12):
            for i in range(0, 12):                      # 2 x^2 <= 1
                x = F(i, 16); a = atan(x)
                self.assertLessEqual(float(I._gregory(x, True, q)), a + 1e-12, (q, x)); self.assertGreaterEqual(float(I._gregory(x, False, q)), a - 1e-12, (q, x))
                u = float(x) / (1 + sqrt(1 + float(x) ** 2))
                self.assertLessEqual(float(I._halve(x, False, q)), u + 1e-12); self.assertGreaterEqual(float(I._halve(x, True, q)), u - 1e-12)
                for r2 in (F(2), F(9, 4), F(7, 3)):
                    lo, hi = I._half_tangent(x, r2, q); h = sqrt(float(r2 - x * x)) / (sqrt(float(r2)) + float(x))
                    self.assertTrue(float(lo) <= h + 1e-12 and h - 1e-12 <= float(hi) and hi - lo <= F(8, 1 << q), (q, x, r2))
        for q in range(1, 15):                           # a lower bound whose added terms are rounded up fails here
            for d in (64, 100):
                for i in range(0, 7 * d // 10):
                    x = F(i, d); self.assertTrue(float(I._gregory(x, True, q)) <= atan(x) + 1e-12 and atan(x) - 1e-12 <= float(I._gregory(x, False, q)), (q, x))
        self.assertEqual(I._gregory(F(33, 64), True, 1), 0)
        tight = [I._gregory(F(i, 16), False, q) - I._gregory(F(i, 16), True, q) for q in (4, 8) for i in (1, 5, 9)]
        self.assertTrue(all(0 <= w <= F(40, 1 << q) for w, q in zip(tight, (4, 4, 4, 8, 8, 8))))

    def test_gregory_rejects(self):
        for x in (F(-1, 2), F(3, 2), F(3, 4), F(1), 0.5, 1): raises(self, 'INDEPENDENT_ATAN_ARGUMENT', I._gregory, x, True, 64)

    def test_no_convergence_is_an_error_not_a_loop(self):
        with patch.object(I, '_steps', lambda q: 1): raises(self, 'INDEPENDENT_ATAN_NO_CONVERGENCE', I._gregory, F(1, 2), True, 4)

    def test_the_step_bound_holds_at_the_edge_of_the_domain(self):
        x = F(70, 99); self.assertTrue(2 * x * x <= 1)                 # 2 x^2 = 9800/9801
        for q in (1, 2, 7, 30, 120):
            lo, hi = I._gregory(x, True, q), I._gregory(x, False, q)
            self.assertTrue(lo <= atan(x) + 1e-12 and atan(x) - 1e-12 <= hi and hi - lo <= F(4, 1 << q), q)

    def test_only_the_returned_sum_is_rounded(self):
        """The specification, written out: exact partial sums, stop at the first sum of the requested
        kind whose last term is <= 2^-q, round that sum outward once."""
        def spec(x, lower, q):
            s = F(0); k = 0
            while True:
                t = x ** (2 * k + 1) / (2 * k + 1); s += t if k % 2 == 0 else -t
                if (k % 2 == 1) == lower and t <= F(1, 1 << q): return F(floor(s * 2 ** q) if lower else ceil(s * 2 ** q), 1 << q)
                k += 1
        x = F(1, 3); self.assertEqual((I._gregory(x, True, 6), I._gregory(x, False, 6)), (F(20, 64), F(21, 64)))   # x - x^3/3, x - x^3/3 + x^5/5
        for x in (F(1, 3), F(1, 8), F(2, 3), F(7, 10), F(1, 2), F(1, 4)):
            for q in (3, 6, 20, 50): self.assertEqual((I._gregory(x, True, q), I._gregory(x, False, q)), (spec(x, True, q), spec(x, False, q)), (x, q))

    def test_identity_in_gaussian_integers(self):
        self.assertEqual(I.gaussian_identity(), 150837781250)
        re, im = 1, 0
        for n, m in ((8, 6), (57, 2), (239, 1)):
            for _ in range(m): re, im = re * n - im, re + im * n
        self.assertEqual((re, im), (150837781250, 150837781250))
        self.assertEqual(I.gaussian_identity(((1, 1),)), 1); self.assertEqual(I.gaussian_identity(((2, 1), (3, 1))), 5)     # Euler
        for wrong in (((8, 6), (57, 2), (239, 4)), ((8, 6), (57, 2)), ((5, 4), (239, 1)), ((1, 9),), ((-1, 3),), ((1, 1),) * 6, ((1, 0), (1, 1)), ((F(1), 1),), ((1, True),)):
            raises(self, 'INDEPENDENT_PI_IDENTITY', I.gaussian_identity, wrong)

    def test_pi(self):
        lo, hi = I.pi_enclosure(); self.assertTrue(lo <= PI50 + F(1, 10 ** 50) and PI50 <= hi and hi - lo < F(1, 1 << 200))
        self.assertTrue(F(333, 106) < lo and hi < F(355, 113))
        self.assertTrue(meets((lo, hi), O.pi_bounds()))
        for b in (8, 64, 512):
            e = I.pi_enclosure(b); self.assertTrue(e[0] <= PI50 + F(1, 10 ** 50) and PI50 <= e[1] and e[1] - e[0] < F(1, 1 << b))
        for b in (7, 2049, 200.0, True): raises(self, 'INDEPENDENT_BITS', I.pi_enclosure, b)

    def test_a_wrong_identity_is_refused(self):
        real = I._gregory
        with patch.object(I, '_PI', {}), patch.object(I, '_gregory', lambda x, lower, q: real(x, lower, q) + F(1, 1 << 30) * (1 if lower else -1)):
            raises(self, 'INDEPENDENT_PI_WIDTH', I.pi_enclosure, 64)


class Caps(unittest.TestCase):
    def test_acos(self):
        for t, r2 in ((F(0), F(1)), (F(1, 2), F(1)), (F(99, 100), F(1)), (F(3), F(201, 16)), (F(1, 10 ** 9), F(7, 3))):
            lo, hi = I.acos_ratio(t, r2); self.assertTrue(lo <= hi and hi - lo < F(1, 1 << 200))
            self.assertAlmostEqual(float(lo), acos(float(t) / sqrt(float(r2))), delta=1e-14)

    def test_half_disk_and_float_formula(self):
        lo, hi = I.cap(F(0), F(9, 4)); p = I.pi_enclosure()
        self.assertTrue(meets((lo, hi), (F(9, 8) * p[0], F(9, 8) * p[1])))
        for t, r2 in S.CAP_GRID:
            c = I.cap(t, r2); r = sqrt(float(r2)); ref = float(r2) * acos(float(t) / r) - float(t) * sqrt(float(r2 - t * t))
            self.assertAlmostEqual(float(c[0]), ref, delta=1e-12); self.assertTrue(0 <= c[0] <= c[1])

    def test_against_the_oracle_on_a_grid(self):
        self.assertEqual(len(S.CAP_GRID), 40)
        for t, r2 in S.CAP_GRID: self.assertTrue(meets(I.cap(t, r2), O.cap_bounds(t, r2)), (t, r2))

    def test_rejects(self):
        for a in ((F(1), F(1)), (F(-1, 2), F(1)), (F(2), F(1)), (0, F(1)), (F(0), 1)): raises(self, 'INDEPENDENT_CAP_ARGUMENT', I.acos_ratio, *a)

    def test_bits_guard(self):
        for b in (7, 2049, -40, 200.0): raises(self, 'INDEPENDENT_BITS', I.acos_ratio, F(0), F(1), b)

    def test_reduction_guard(self):
        with patch.object(I, 'HALVINGS', 0): raises(self, 'INDEPENDENT_ACOS_REDUCTION', I.acos_ratio, F(0), F(1))

    def test_the_comparison_detects_a_shift_above_the_widths(self):
        t, r2 = F(1, 3), F(1); a = I.cap(t, r2); o = O.cap_bounds(t, r2); d = F(1, 1 << 180)
        self.assertTrue(meets(a, o)); self.assertFalse(meets(a, (o[0] + d, o[1] + d))); self.assertFalse(meets(a, (o[0] - d, o[1] - d)))


class Model(unittest.TestCase):
    def test_disks_equal_the_oracle_on_every_stored_claim(self):
        m = json.loads((ROOT / 'A17g2b_MEASUREMENTS.json').read_text()); n = 0
        for _, r in B.stored_rows(m): self.assertEqual(I.disks(r['claim']), O.disks(r['claim'])); n += 1
        self.assertEqual(n, 126)

    def test_shapes(self):
        self.assertEqual(I.disks(claim(diag(1, 1, -1))), ((F(-1), F(0), F(1, 4)), (F(1), F(0), F(1, 4))))
        self.assertEqual(I.disks(claim(jordan(0, -3))), ((F(0), F(0), F(7, 4)),))
        self.assertIsNone(I.disks(claim([[['0', '0'], ['1', '0']], [['1', '0'], ['0', '0']]])))
        self.assertIsNone(I.disks(claim([[['0', '0'], ['1', '1']], [['0', '0'], ['0', '0']]])))      # complex coupling
        self.assertIsNone(I.disks(claim([[['0', '0'], ['1', '0']], [['0', '0'], ['1', '0']]])))      # two eigenvalues
        raises(self, 'INDEPENDENT_EPSILON', I.disks, claim(diag(0), eps='0'))

    def test_disk_model_against_the_gram_matrix(self):
        """The radius formulas are checked point by point against sigma_min itself."""
        pts = [(F(i, 7), F(j, 5)) for i in range(-14, 15, 3) for j in range(-10, 11, 3)] + [(F(5), F(5)), (F(-9), F(1, 3)), (F(0), F(0)), (F(1, 100), F(0))]
        self.assertEqual(len(pts), 74)
        for c in (claim(jordan(0, 1)), claim(jordan('1/3', -3), '3/4'), claim(jordan(0, 16), '3/4', ('-3', '3', '-3', '3')),
                  claim(jordan(0, '1/4'), '3/4'), claim(diag(1, -1)), claim(diag('1/2', '1/2')), claim(jordan(0, 0))):
            ds = I.disks(c); inside = outside = 0
            for x, y in pts:
                member = any((x - cx) ** 2 + (y - cy) ** 2 <= r2 for cx, cy, r2 in ds)
                self.assertEqual(I.sigma_min_le(c, x, y), member, (c['matrix'], x, y)); inside += member; outside += not member
            self.assertTrue(inside and outside)
        (cx, cy, r2), = I.disks(claim(jordan(0, 1)))                    # a boundary point: r2 = 3/4, z = (3/4)^(1/2) is irrational,
        self.assertEqual(r2, F(3, 4))                                   # so take b = 3/2: r2 = 1, z = 1 lies on the circle
        b = claim(jordan(0, '3/2')); self.assertEqual(I.disks(b)[0][2], F(1))
        self.assertTrue(I.sigma_min_le(b, F(1), F(0))); self.assertFalse(I.sigma_min_le(b, F(1) + F(1, 10 ** 9), F(0)))
        raises(self, 'INDEPENDENT_GRAM', I.sigma_min_le, claim(diag(1, 2, 3)), F(0), F(0))
        raises(self, 'INDEPENDENT_GRAM', I.sigma_min_le, b, 0, F(0))

    def test_gram_matrix_on_complex_matrices(self):
        """sigma_min_le on complex 2x2 matrices against the eigenvalues of M* M in complex floats,
        at points that are not within 1e-9 of the boundary."""
        def cplx(re, im): return [str(re), str(im)]
        mats = ([[cplx(0, 1), cplx('1/2', '-1/3')], [cplx('1/5', '2/7'), cplx(-1, 0)]],
                [[cplx(0, 0), cplx(0, 2)], [cplx(0, 0), cplx(0, 0)]],
                [[cplx('1/2', '1/2'), cplx(1, 1)], [cplx(0, 0), cplx('1/2', '1/2')]])
        checked = 0
        for a in mats:
            c = claim(a, '3/5'); e2 = 0.36; A = [[complex(float(F(v[0])), float(F(v[1]))) for v in row] for row in a]
            for i in range(-12, 13, 2):
                for j in range(-12, 13, 3):
                    z = complex(i / 6, j / 6); M = [[(z if r == k else 0) - A[r][k] for k in range(2)] for r in range(2)]
                    g = [[sum(M[t][r].conjugate() * M[t][k] for t in range(2)) for k in range(2)] for r in range(2)]
                    tr = (g[0][0] + g[1][1]).real; lam = (tr - sqrt(((g[0][0] - g[1][1]).real) ** 2 + 4 * abs(g[0][1]) ** 2)) / 2
                    if abs(lam - e2) < 1e-9: continue
                    self.assertEqual(I.sigma_min_le(c, F(i, 6), F(j, 6)), lam <= e2, (a, i, j)); checked += 1
        self.assertGreater(checked, 340)                            # of 351 grid points
        dz = claim([[cplx(0, 1), cplx(0, 0)], [cplx(0, 0), cplx('-1/2', 0)]])         # diag(i, -1/2): z = i is an eigenvalue, z = -i is not
        self.assertTrue(I.sigma_min_le(dz, F(0), F(1))); self.assertFalse(I.sigma_min_le(dz, F(0), F(-1)))

    def test_separated(self):
        a, b, c = (F(0), F(0), F(1)), (F(2), F(0), F(1)), (F(3, 2), F(0), F(1))
        self.assertTrue(I.separated((a, b))); self.assertFalse(I.separated((a, c))); self.assertFalse(I.separated((a, (F(0), F(1, 9), F(1, 100)))))
        for ds in ((a, b), (a, c), (a, b, c), (a, (F(5), F(5), F(0)))): self.assertEqual(I.separated(ds), O.disjoint_union(ds))
        self.assertTrue(I.separated(((F(0), F(1), F(1)), (F(0), F(-1), F(1)))))                     # touching, centres off the axis
        self.assertTrue(I.separated(((F(0), F(0), F(0)), (F(1), F(0), F(1)))))                       # a point on a circle
        self.assertFalse(I.separated(((F(1), F(1), F(1)), (F(2), F(2), F(1)))))

    def test_input_guards(self):
        d = (F(0), F(0), F(1))
        for ds in ((), [d], (d, d), tuple((F(i), F(0), F(1, 100)) for i in range(65))): raises(self, 'INDEPENDENT_DISKS', I.fine, ds, DOM)
        for bad in ((F(0), F(0)), (0, F(0), F(1)), (F(0), F(0), F(-1)), [F(0), F(0), F(1)]): raises(self, 'INDEPENDENT_DISK', I.slices, (bad,), DOM)
        for dom in ((F(0), F(0), F(0), F(1)), (F(0), F(1), F(1), F(1)), (0, F(1), F(0), F(1)), list(DOM), DOM[:3]): raises(self, 'INDEPENDENT_DOMAIN', I.fine, (d,), dom)


class Fine(unittest.TestCase):
    def test_cases(self):
        p = I.pi_enclosure(); d = (F(0), F(0), F(1))
        self.assertEqual(I.fine((d,), DOM), p)
        self.assertEqual(I.fine(((F(9), F(9), F(1)),), DOM), (0, 0)); self.assertEqual(I.fine(((F(0), F(0), F(0)),), DOM), (0, 0))
        self.assertEqual(I.fine(((F(3), F(0), F(1)),), DOM), (0, 0))                         # tangent from outside
        half = I.fine(((F(2), F(0), F(1)),), DOM); self.assertTrue(meets(half, (p[0] / 2, p[1] / 2)))
        inner = I.fine(((F(3, 2), F(0), F(1)),), DOM); outer = I.fine(((F(5, 2), F(0), F(1)),), DOM)
        whole = (inner[0] + outer[0], inner[1] + outer[1]); self.assertTrue(meets(whole, p) and inner[0] > outer[1])
        self.assertTrue(meets(I.fine(((F(2), F(2), F(1)),), DOM), (p[0] / 4, p[1] / 4)))      # a corner: a quarter disk
        self.assertIsNone(I.fine((d, (F(1), F(0), F(1))), DOM))                                 # overlapping disks
        two = I.fine((d, (F(5, 2), F(0), F(1))), DOM); self.assertEqual(two, (p[0] + outer[0], p[1] + outer[1]))

    def test_fine_against_the_oracle_on_separate_cases(self):
        for ds in (((F(0), F(0), F(1)),), ((F(3, 2), F(1, 7), F(2)),), ((F(-1), F(-12, 5), F(1, 3)), (F(1), F(1), F(1, 4)))):
            a = I.fine(ds, DOM); b = [O.disk_area_bounds(d, DOM) for d in ds]
            self.assertTrue(meets(a, (sum(x[0] for x in b), sum(x[1] for x in b))))


class Box(unittest.TestCase):
    """The general closed form: a disk in any position against the domain."""
    def test_valid_for_any_valid_pi_enclosure(self):
        """Interval arithmetic must stay valid for every valid input: with 3 <= pi <= 4 the terms
        are wide, so a bound taken from the wrong end of any of them leaves the true area."""
        dom = (F(-3), F(3), F(-3), F(3)); real = I.pi_enclosure(); assert real[0] > 3 and real[1] < 4
        geos = ((F(-1), F(0), F(201, 16)), (F(0), F(0), F(19)), (F(5, 2), F(-5, 2), F(2)), (F(-3), F(1), F(9, 4)),
                (F(0), F(0), F(1)), (F(14, 5), F(0), F(1, 4)), (F(-4), F(-4), F(4)), (F(1, 2), F(-1, 3), F(10)))
        with patch.object(I, 'pi_enclosure', lambda bits=I.BITS: (F(3), F(4))):
            for d in geos:
                lo, hi = I.fine((d,), dom); t = I.slices((d,), dom, 64)
                self.assertTrue(lo <= hi and meets((lo, hi), t[:2]) and hi - lo <= 10 * d[2], d)      # width <= (1 + 4 + 4 * 5/4) r^2: wide, but valid
        for d in geos:
            lo, hi = I.fine((d,), dom); t = I.slices((d,), dom, 512); self.assertTrue(meets((lo, hi), t[:2]), d)

    def test_half_plane_and_quadrant_at_their_branch_ends(self):
        p = I.pi_enclosure(); one = F(1); hp = lambda d: I.half_plane(d, one, p)
        self.assertEqual(hp(F(-2)), (p[0], p[1])); self.assertEqual(hp(F(-1)), (p[0], p[1])); self.assertEqual(hp(F(1)), (0, 0)); self.assertEqual(hp(F(2)), (0, 0))
        self.assertTrue(meets(hp(F(0)), (p[0] / 2, p[1] / 2)) and meets(hp(F(-1, 2)), (p[0] - hp(F(1, 2))[1], p[1] - hp(F(1, 2))[0])))
        q = lambda d1, d2: I.quadrant(d1, d2, one, hp(d1), hp(d2), p)
        self.assertEqual(q(F(3, 5), F(4, 5)), (0, 0))                     # corner on the circle: the outside branch, exactly
        self.assertEqual(q(F(0), F(-2)), hp(F(0))); self.assertEqual(q(F(-2), F(0)), hp(F(0)))
        self.assertEqual(q(F(2), F(-2)), (0, 0)); self.assertEqual(q(F(-2), F(-2)), (p[0] + p[0] - p[1], p[1] + p[1] - p[0]))

    def test_widths_add_up(self):
        """With a wide pi no clamp binds: the width of the result is the sum of the widths of its
        terms, so no term may be taken from the wrong end."""
        dom = (F(-3), F(3), F(-3), F(3)); p = (F(3), F(4)); corners = 0
        for cx, cy, r2 in ((F(5, 2), F(-5, 2), F(2)), (F(1), F(1), F(10)), (F(1), F(1), F(6)), (F(-2), F(2), F(3))):
            d = dict(L=cx - dom[0], R=dom[1] - cx, B=cy - dom[2], T=dom[3] - cy); h = {k: I.half_plane(v, r2, p) for k, v in d.items()}
            ks = [I.quadrant(d[a], d[b], r2, h[a], h[b], p) for a, b in (('L', 'B'), ('L', 'T'), ('R', 'B'), ('R', 'T'))]
            w = r2 * (p[1] - p[0]) + sum(v[1] - v[0] for v in h.values()) + sum(k[1] - k[0] for k in ks)
            lo, hi = I.disk_in_box(cx, cy, r2, dom, p); self.assertTrue(0 < lo and hi < 36 and hi < r2 * 4)
            self.assertEqual(hi - lo, w); corners += sum(k[1] > k[0] for k in ks)
        self.assertGreaterEqual(corners, 3)                                       # corner terms of positive width took part

    def test_disks_outside_on_every_side(self):
        for d in ((F(-9), F(0), F(1)), (F(9), F(0), F(1)), (F(0), F(-9), F(1)), (F(0), F(9), F(1)), (F(-3), F(0), F(1)), (F(5), F(5), F(18))):
            self.assertEqual(I.fine((d,), DOM), (0, 0), d)

    def test_exact_cases(self):
        p = I.pi_enclosure()
        for dom in (DOM, (F(-1, 3), F(1, 2), F(0), F(1, 7)), (F(-3), F(3), F(-3), F(3))):           # domain inside the disk
            a = (dom[1] - dom[0]) * (dom[3] - dom[2]); f = I.fine(((F(0), F(0), F(19)),), dom)
            self.assertTrue(f[0] <= a <= f[1] and f[1] - f[0] < F(1, 1 << 200), dom)
        q = I.fine(((F(0), F(0), F(1)),), (F(0), F(5), F(0), F(5))); self.assertTrue(meets(q, (p[0] / 4, p[1] / 4)))
        h = I.fine(((F(0), F(0), F(1)),), (F(-5), F(5), F(0), F(5))); self.assertTrue(meets(h, (p[0] / 2, p[1] / 2)))
        s = I.fine(((F(0), F(0), F(4)),), (F(-5), F(5), F(-1), F(1)))                     # a band through the centre
        self.assertAlmostEqual(float(s[0]), 2 * (sqrt(3) + 4 * pi / 6), delta=1e-12)

    def test_quadrant_against_numerical_integration(self):
        """The corner term for every sign pattern, against a midpoint rule in floats."""
        r2 = F(9, 4); r = 1.5; p = I.pi_enclosure()
        for d1, d2 in ((F(1, 2), F(1, 3)), (F(-1, 2), F(1, 3)), (F(1, 2), F(-1, 3)), (F(-1, 2), F(-1, 3)), (F(0), F(0)),
                       (F(6, 5), F(6, 5)), (F(-6, 5), F(6, 5)), (F(6, 5), F(-6, 5)), (F(-6, 5), F(-6, 5)), (F(-2), F(1)), (F(2), F(-2))):
            k = I.quadrant(d1, d2, r2, I.half_plane(d1, r2, p), I.half_plane(d2, r2, p), p); n = 20000; num = 0.0
            a = max(float(d1), -r); w = (r - a) / n                                      # cells aligned with the line u = d1
            for i in range(n if a < r else 0):
                u = a + (i + 0.5) * w; c = sqrt(r * r - u * u); num += max(0.0, c - max(float(d2), -c)) * w
            self.assertTrue(k[0] <= k[1] and k[1] - k[0] < F(1, 1 << 190)); self.assertAlmostEqual(float(k[0]), num, delta=2e-6, msg=(d1, d2))

    def test_any_position_against_slices(self):
        dom = (F(-3), F(3), F(-3), F(3))
        for cx in (F(-4), F(-5, 2), F(-1, 3), F(7, 5), F(3)):
            for cy in (F(-3), F(-1, 2), F(5, 2)):
                for r2 in (F(1, 4), F(2), F(9), F(30)):
                    ds = ((cx, cy, r2),); f = I.fine(ds, dom); s = I.slices(ds, dom, 128)
                    self.assertTrue(meets(f, s[:2]) and f[1] - f[0] < F(1, 1 << 200), ds)

    def test_against_the_oracle_where_it_has_a_closed_form(self):
        dom = (F(-3), F(3), F(-3), F(3))
        for d in ((F(-1), F(0), F(9)), (F(4), F(1, 2), F(2)), (F(0), F(-14, 5), F(1, 3))):
            o = O.disk_area_bounds(d, dom); self.assertIsNotNone(o); self.assertTrue(meets(I.fine((d,), dom), o), d)

    def test_another_authors_bounds(self):
        e = S.EXTERNAL; f = I.fine((e['disk'],), e['domain'])
        self.assertTrue(e['bounds'][0] <= f[0] and f[1] <= e['bounds'][1])
        self.assertTrue(e['bounds'][0] > e['bounds'][1] - F(1, 50))                   # their width: about 0.0142


class Slices(unittest.TestCase):
    def test_exact_cases(self):
        self.assertEqual(I.slices(((F(0), F(0), F(100)),), DOM)[:2], (16, 16))                # domain inside the disk
        self.assertEqual(I.slices(((F(0), F(0), F(100)),), DOM)[2], 2)                       # exact strips are not refined
        self.assertEqual(I.slices(((F(9), F(0), F(1)),), DOM)[:2], (0, 0)); self.assertEqual(I.slices(((F(0), F(0), F(0)),), DOM)[:2], (0, 0))

    def test_encloses_fine_and_tightens(self):
        for ds in (((F(0), F(0), F(1)),), ((F(2), F(1, 3), F(2)),), ((F(-1), F(0), F(1, 4)), (F(1), F(1, 2), F(1, 4)))):
            f = I.fine(ds, DOM); w = []
            for n in (8, 64, 512):
                lo, hi, k = I.slices(ds, DOM, n); self.assertTrue(lo <= f[0] and f[1] <= hi and k == n); w.append(hi - lo)
            self.assertTrue(w[0] > w[1] > w[2] and w[2] < F(1, 20))

    def test_overlap_nesting_and_symmetry(self):
        big, small = (F(0), F(0), F(1)), (F(1, 4), F(1, 5), F(1, 16)); p = I.pi_enclosure()
        self.assertTrue(meets(I.slices((big, small), DOM, 512)[:2], p))                       # nested: the union is the big disk
        one = I.slices((big,), DOM, 512); pair = I.slices((big, (F(1), F(0), F(1))), DOM, 512)
        self.assertTrue(pair[0] > one[1] and pair[1] < 2 * one[1])                             # lens: more than one, less than two
        full = I.slices(((F(0), F(0), F(201, 16)),), (F(-3), F(3), F(-3), F(3)), 1024); quarter = I.slices(((F(0), F(0), F(201, 16)),), (F(0), F(3), F(0), F(3)), 256)
        self.assertTrue(meets(full[:2], (4 * quarter[0], 4 * quarter[1])) and 16 < full[0] < full[1] < 36)

    def test_strip_guards(self):
        d = (F(0), F(0), F(1))
        raises(self, 'INDEPENDENT_STRIP_BREAKPOINT', I._strip, (d,), F(-1), F(1), F(-2), F(2), 32)
        self.assertEqual(I._strip((d,), F(0), F(1), F(-2), F(2), 32), (0, 2)); self.assertEqual(I._strip((d,), F(1), F(2), F(-2), F(2), 32), (0, 0))
        for a in ((0, 32), (1.5, 32), ((1 << 20) + 1, 32), (8, 7), (8, 2000), (True, 32)): raises(self, 'INDEPENDENT_STRIPS', I.slices, (d,), DOM, *a)
        raises(self, 'INDEPENDENT_STRIPS', I.slices, ((F(-1), F(0), F(1)), (F(1), F(0), F(1))), DOM, 2)   # four initial strips
        with patch.object(I, '_union_length', lambda v: F(99)): raises(self, 'INDEPENDENT_STRIP_ORDER', I.slices, (d,), DOM, 4)
        with patch.object(I, '_strip', lambda *a: (F(3), F(2))): raises(self, 'INDEPENDENT_STRIP_ORDER', I.slices, (d,), DOM, 4)

    def test_union_length(self):
        u = I._union_length
        self.assertEqual(u([]), 0); self.assertEqual(u([(F(0), F(1)), (F(2), F(3))]), 2); self.assertEqual(u([(F(0), F(2)), (F(1), F(3))]), 3)
        self.assertEqual(u([(F(0), F(5)), (F(1), F(2))]), 5); self.assertEqual(u([(F(1), F(2)), (F(0), F(1))]), 2)


class Reference(unittest.TestCase):
    def test_reference_and_verdict(self):
        r = I.reference(claim(diag(1, -1)), max_strips=64); self.assertTrue(r['fine'][0] <= r['slices'][1] and r['strips'] == 64)
        self.assertIsNotNone(I.reference(claim(jordan(0, 16), '3/4', ('-3', '3', '-3', '3')), max_strips=64)['fine'])
        self.assertIsNone(I.reference(claim(diag(0, '1/2')), max_strips=64)['fine'])                   # overlapping disks
        raises(self, 'INDEPENDENT_MODEL_NOT_COVERED', I.reference, claim([[['0', '0'], ['1', '0']], [['1', '0'], ['0', '0']]]))
        with patch.object(I, 'slices', lambda *a: (F(90), F(91), 1)): raises(self, 'INDEPENDENT_SELF_CONTRADICTION', I.reference, claim(diag(0)))
        with patch.object(I, 'slices', lambda *a: (F(0), F(1, 100), 1)): raises(self, 'INDEPENDENT_SELF_CONTRADICTION', I.reference, claim(diag(0)))
        e = (F(1), F(2)); v = I.verdict
        self.assertEqual([v(e, F(2), F(3)), v(e, F(0), F(1))], ['UNDECIDED', 'UNDECIDED'])          # touching at an end
        self.assertEqual([v(e, F(0), F(3)), v(e, F(1), F(2)), v(e, F(3), F(4)), v(e, F(0), F(1, 2)), v(e, F(0), F(3, 2)), v(e, F(3, 2), F(5)), v(None, F(0), F(1))],
                         ['CONTAINED', 'CONTAINED', 'VIOLATED', 'VIOLATED', 'UNDECIDED', 'UNDECIDED', 'NOT_SUPPORTED'])
        for a in ((0, F(1)), (F(0), 1), (F(2), F(1))): raises(self, 'INDEPENDENT_INTERVAL', I.verdict, e, *a)

    def test_fine_order_guard(self):
        with patch.object(I, 'pi_enclosure', lambda bits: (F(4), F(3))): raises(self, 'INDEPENDENT_FINE_ORDER', I.fine, ((F(0), F(0), F(1)),), DOM)


class Shipped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / S.OUT).read_text(); cls.obj = json.loads(cls.text); cls.built = S.build()

    def test_shipped_file_is_the_recomputation(self):
        self.assertEqual(self.text, json.dumps(self.built, indent=1, sort_keys=True) + '\n')

    def test_summary(self):
        s = self.obj['summary']; c = self.obj['components']
        self.assertEqual((s['rows'], s['geometries'], s['oracle_supported'], s['fine_supported'], s['fine_not_supported']), (126, 30, 122, 126, 0))
        self.assertEqual((s['oracle_vs_fine_meet'], s['erratum_vs_fine_meet'], s['stored_upper_below_fine'], s['verdict_fine_equals_stored']), (122,) * 4)
        self.assertEqual((s['verdict_fine_decided'], s['verdict_fine_violated'], s['undecided_by_fine']), (126, 0, []))
        self.assertEqual((s['verdict_slices_decided'], s['verdict_slices_equals_stored'], s['verdict_slices_violated']), (126, 122, 0))
        self.assertEqual([d['path'] for d in s['newly_decided']], ['/audit/47', '/audit/57', '/audit/61', '/audit/70'])
        self.assertTrue(all(d['verdict_slices'] == d['verdict_fine'] == 'CONTAINED' for d in s['newly_decided']) and s['undecided_by_slices'] == [])
        self.assertTrue(c['pi_meets'] and c['caps'] == c['caps_meet'] == 40 and s['fine_max_log2_width'] <= -200)
        self.assertTrue(c['external']['fine_inside_bounds'])
        m = F(s['fine_min_margin']['margin']); self.assertTrue(m > F(1, 10))       # every CONTAINED row: far above the strip resolution
        self.assertEqual(m, min(F(r['fine_margin']) for r in self.obj['rows'] if r['fine_margin'] is not None))
        self.assertEqual(self.obj['scope'], 'INDEPENDENT_IMPLEMENTATION_AGREEMENT_NOT_A_PROOF')

    def test_rows_are_consistent(self):
        for r in self.obj['rows']:
            s = tuple(F(v) for v in r['slices']); lo, hi = (F(v) for v in r['interval']); self.assertEqual(r['verdict_slices'], I.verdict(s, lo, hi))
            f = tuple(F(v) for v in r['fine']); self.assertTrue(meets(f, s) and f[1] - f[0] <= F(2, 10 ** 30))
            self.assertEqual(r['verdict_fine'], I.verdict(f, lo, hi)); self.assertEqual(r['oracle_vs_fine'] is None, r['stored_verdict'] == 'NOT_SUPPORTED')
            if r['fine_margin'] is not None: self.assertTrue(lo + F(r['fine_margin']) <= f[0] and f[1] <= hi - F(r['fine_margin']))

    def test_bindings(self):
        for n, h in self.obj['sources'].items(): self.assertEqual(h, sha((ROOT / n).read_bytes()))
        for n, h in self.obj['code_sha256'].items(): self.assertEqual(h, sha((ROOT / n).read_bytes()))
        self.assertEqual(self.obj['code_sha256']['a17g2b_oracle.py'], json.loads((ROOT / 'A17g2b_MEASUREMENTS.json').read_text())['code_sha256']['a17g2b_oracle.py'])

    def test_study_guards(self):
        m = json.loads((ROOT / S.SOURCES[0]).read_text()); e = json.loads((ROOT / S.SOURCES[1]).read_text())
        p, r = next(B.stored_rows(m)); er = dict(e['rows'][0])
        raises(self, 'STUDY_ROW_MISMATCH', S.row, p + 'x', r, er, {}); raises(self, 'STUDY_ROW_MISMATCH', S.row, p, r, dict(er, interval=['0', '1']), {})
        with patch.object(O, 'disks', lambda c: ((F(0), F(0), F(1)),)): raises(self, 'STUDY_DISK_MODEL_DIFFERS', S.row, p, r, er, {})
        with patch.object(I, 'fine', lambda *a, **k: None): raises(self, 'STUDY_SUPPORT_DIFFERS', S.row, p, r, er, {})
        far = dict(disks=O.disks(r['claim']), domain=None, fine=(F(900), F(901)), slices=(F(0), F(1)), strips=1)
        with patch.object(I, 'reference', lambda c: far): raises(self, 'STUDY_FINE_SLICES_DISJOINT', S.row, p, r, er, {})
        raises(self, 'STUDY_ARGUMENTS', S.main, ['--force'])
        self.assertEqual(S._log2_width((F(0), F(1))), 0); self.assertEqual(S._log2_width((F(0), F(3))), 2); self.assertIsNone(S._log2_width((F(1), F(1))))
        self.assertEqual(S._log2_width((F(0), F(1, 8))), -3); self.assertEqual(S._log2_width((F(0), F(3, 16))), -2)
        with self.assertRaises(FileExistsError): S.main([])


if __name__ == '__main__': unittest.main()
