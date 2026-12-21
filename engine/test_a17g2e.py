"""A17g2e tests: disk-rectangle and disk-union area enclosures against a separate closed form,
refusal of inputs outside the contract, and the stored A17g2b verdicts."""
import copy, json, numbers, random, tempfile, unittest
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
from pathlib import Path
from unittest import mock
import a17g2b_oracle as O
import a17g2e_archive as V
import a17g2e_overlap as U
import a17g2e_rectangle as R
from cg_contract import Invalid

ROOT = Path(__file__).resolve().parent
UNIT = (0, 0, 1)
BOX = (-2, 2, -2, 2)
CLAIM = {'schema': 'cg-a3-claim-v1', 'matrix': [[['0', '0'], ['0', '0']], [['0', '0'], ['1', '0']]], 'epsilon': '1',
         'domain': ['-2', '2', '-2', '2'], 'depth': 3, 'budget': 8, 'target_unknown': '1/3'}


# ---- independent reference: closed form in 90-digit decimals, no code of the stage or the oracle ----
#
# Between two neighbouring critical abscissae (disk ends, circle-circle and circle-edge intersections)
# the union has a fixed structure, so every boundary arc is integrated by its antiderivative. This is
# a different method from both enclosures; it is accurate, not rigorous, hence the tolerance.

TOL = D(10) ** -45


def _d(q): q = F(q); return D(q.numerator) / D(q.denominator)


def _slack(area, scale=1):
    """Allowed error of the reference: 10^-45 times scale, but at most 10^-20 of the area itself (and at
    least 10^-75), so that the area of a tiny disk cannot hide in the tolerance."""
    return min(TOL * scale, max(abs(area) * D(10) ** -20, D(10) ** -75))


def _atan(x):
    if x < 0: return -_atan(-x)
    n = 0
    while x > D('0.05'): x = x / (1 + (1 + x * x).sqrt()); n += 1
    s = t = x; k = 1
    while abs(t) > D(10) ** -100: t *= -x * x; k += 2; s += t / k
    return s * 2 ** n


def reference(disks, box):
    with localcontext() as ctx:
        ctx.prec = 90; zero = D(0); half_pi = 2 * _atan(D(1))
        root = lambda v: v.sqrt() if v > 0 else zero

        def prim(t, r2):                              # antiderivative of sqrt(r2 - t^2)
            c = root(r2 - t * t); a = _atan(t / c) if c else half_pi.copy_sign(t)
            return (t * c + r2 * a) / 2
        ox, oy = F(box[0]), F(box[2]); w, h = _d(F(box[1]) - ox), _d(F(box[3]) - oy)
        ds = [(_d(F(x) - ox), _d(F(y) - oy), _d(r2)) for x, y, r2 in disks if r2 > 0]    # repeated disks stay in
        cuts = {zero, w}
        for i, (x, y, a) in enumerate(ds):
            cuts |= {x - a.sqrt(), x + a.sqrt()}
            for e in (zero, h):
                q = a - (e - y) ** 2
                if q >= 0: cuts |= {x - q.sqrt(), x + q.sqrt()}
            for u, v, b in ds[i + 1:]:
                dx, dy = u - x, v - y; l2 = dx * dx + dy * dy
                if l2 == 0: continue
                k = (a - b + l2) / (2 * l2); q = a / l2 - k * k
                if q >= 0: cuts |= {x + k * dx - s * dy * q.sqrt() for s in (-1, 1)}
        xs = sorted(c for c in cuts if 0 <= c <= w); total = zero
        for a, b in zip(xs, xs[1:]):
            m = (a + b) / 2; sections = []

            def arc(edge, x, y, r2, s): return edge * (b - a) if x is None else y * (b - a) + s * (prim(b - x, r2) - prim(a - x, r2))
            for x, y, r2 in ds:
                c = root(r2 - (m - x) ** 2)
                if c == 0 or y + c <= 0 or y - c >= h: continue
                sections.append((max(y - c, zero), min(y + c, h),
                                 (zero, None, 0, 0, 0) if y - c <= 0 else (zero, x, y, r2, -1),
                                 (h, None, 0, 0, 0) if y + c >= h else (zero, x, y, r2, 1)))
            sections.sort(key=lambda s: s[:2]); top = None
            for lo, hi, low, high in sections:
                if top is None or lo > top[0]:
                    if top: total += arc(*top[1])
                    total -= arc(*low); top = hi, high
                elif hi > top[0]: top = hi, high
            if top: total += arc(*top[1])
        return total


class Base(unittest.TestCase):
    def ok(self, f, *args, **kw):
        """A refusal of a valid input is a failure of the test, not an error in it."""
        try: return f(*args, **kw)
        except Invalid as e: self.fail(f'valid input refused: {e}')

    def rect(self, d, box, **kw): return self.ok(R.disk_rectangle, d, box, **kw)

    def union(self, ds, box, **kw): return self.ok(U.enclose, ds, box, **kw)

    def encloses(self, lo, hi, ref, scale=1):
        with localcontext() as ctx:
            ctx.prec = 90; slack = _slack(ref, scale)
            self.assertLessEqual(_d(lo), ref + slack); self.assertGreaterEqual(_d(hi), ref - slack)

    def refused(self, reason, f, *args, **kw):
        """The contract is a refusal with this reason; any other exception is a failure too."""
        try: r = f(*args, **kw)
        except Invalid as e: self.assertEqual(str(e), reason)
        except Exception as e: self.fail(f'{reason} expected, got {type(e).__name__}: {e}')
        else: self.fail(f'{reason} expected, got {r}')


class Reference(Base):
    """The reference itself, against textbook values."""
    def test_known_areas(self):
        with localcontext() as ctx:
            ctx.prec = 80; pi = D('3.14159265358979323846264338327950288419716939937510582097494459230781640628620899')
            for ds, box, area in [([UNIT], BOX, pi), ([UNIT], (0, 2, 0, 2), pi / 4), ([UNIT, (2, 0, 1)], (-2, 4, -2, 2), 2 * pi),
                                  ([UNIT, (1, 0, 1)], (-2, 3, -2, 2), 4 * pi / 3 + D(3).sqrt() / 2),
                                  ([(0, 0, 4), (1, 0, 1)], (-3, 3, -3, 3), 4 * pi), ([(0, 0, 100)], BOX, D(16)), ([], BOX, D(0)),
                                  ([UNIT, UNIT, UNIT], BOX, pi), ([(0, 0, F(1, 10 ** 60))], BOX, pi / D(10) ** 60)]:
                self.assertLess(abs(reference(ds, box) - area), _slack(area))


class Rectangle(Base):
    def test_whole_half_quarter(self):
        lo, hi = O.pi_bounds(250)
        for box, part in [(BOX, 1), ((-2, 0, -2, 2), F(1, 2)), ((0, 2, 0, 2), F(1, 4)), ((-1, 1, -1, 1), 1)]:
            a, b = self.rect(UNIT, box); self.assertLessEqual(a, lo * part); self.assertGreaterEqual(b, hi * part)
            self.assertLess(b - a, F(1, 10 ** 48))

    def test_exact_cases(self):
        cases = [((0, F(3, 5), 0, F(4, 5)), F(12, 25)),                 # corner on the circle
                 ((-F(1, 2), F(1, 2), -F(1, 2), F(1, 2)), 1),           # rectangle inside the disk
                 ((1, 2, -1, 1), 0), ((F(3, 5), 2, F(4, 5), 2), 0),     # contact in one point: edge, corner
                 ((2, 4, 3, 7), 0)]
        for box, area in cases: self.assertEqual(self.rect(UNIT, box), (area, area), box)
        self.assertEqual(self.rect((0, 0, 0), BOX), (0, 0))

    def test_against_reference(self):
        rng = random.Random(1); many = 0
        for _ in range(150):
            q = rng.choice((1, 3, 4, 7)); n = lambda a, b: F(rng.randint(a * q, b * q), q)
            d = (n(-3, 3), n(-3, 3), F(rng.randint(1, 60), rng.choice((4, 7, 9)))); x, y = n(-3, 2), n(-3, 2)
            box = (x, x + n(0, 4) + F(1, q), y, y + n(0, 4) + F(1, q)); lo, hi = self.rect(d, box)
            self.encloses(lo, hi, reference([d], box)); self.assertLess(hi - lo, F(1, 10 ** 45))
            many += O.disk_area_bounds(tuple(map(F, d)), tuple(map(F, box))) is None
        self.assertGreater(many, 50)                                    # positions the a17g2b oracle refuses

    def test_tiny_disk(self):
        # r = 10^-30: whole, cut in half by an edge, in a corner. The area is far below 10^-45, so only
        # the relative slack of the comparison can see a disk that went missing.
        tiny = F(1, 10 ** 60)
        for d in ((0, 0, tiny), (2, 0, tiny), (-2, 2, tiny), (F(1, 3), -2, tiny / 7)):
            lo, hi = self.rect(d, BOX); ref = reference([d], BOX)
            self.encloses(lo, hi, ref); self.assertGreater(lo, 0); self.assertLess(_d(hi - lo), ref * D(10) ** -50)

    def test_translation_scale_symmetry_partition(self):
        box = (-F(7, 5), F(2, 3), -F(3, 4), F(5, 4)); a, b = self.rect(UNIT, box); t, s = 10 ** 15, -10 ** 16
        self.assertEqual((a, b), self.rect((t, s, 1), (box[0] + t, box[1] + t, box[2] + s, box[3] + s)))
        self.assertEqual((a, b), self.rect(UNIT, (-box[1], -box[0], *box[2:])))
        self.assertEqual((a, b), self.rect(UNIT, (*box[2:], *box[:2])))
        lo, hi = self.rect((0, 0, 9), tuple(3 * v for v in box)); self.assertTrue(lo <= 9 * b and 9 * a <= hi)
        p, q = (self.rect(UNIT, w) for w in ((box[0], F(-2, 7), *box[2:]), (F(-2, 7), *box[1:])))
        self.assertTrue(p[0] + q[0] <= b and a <= p[1] + q[1])

    def test_claims(self):
        self.assertIsNone(R.area_bounds(CLAIM))                         # overlapping disks: not this module
        c = copy.deepcopy(CLAIM); c['matrix'][1][1][0] = '2'; lo, hi = R.area_bounds(c)
        self.encloses(lo, hi, reference([UNIT, (2, 0, 1)], BOX))

    def test_enclosure_guard(self):
        with mock.patch.object(R, '_corner', return_value=(F(1), F(-1))): self.refused('RECTANGLE_ENCLOSURE', R.disk_rectangle, UNIT, BOX)


class Overlap(Base):
    def check(self, ds, box, **kw):
        out = {}; ref = reference(ds, box); scale = max(1, _d((F(box[1]) - box[0]) * (F(box[3]) - box[2])))
        for clip in (False, True):
            r = out[clip] = self.union(ds, box, clip_support=clip, **kw); self.encloses(r['lower'], r['upper'], ref, scale)
            self.assertEqual(r['width'], r['upper'] - r['lower']); self.assertEqual(r['strip_evaluations'], 2 * r['leaves'] - 1)
            self.assertEqual(r['status'] == 'TARGET_REACHED', r['width'] <= r['target'])
        return out

    def test_known_geometries(self):
        full = (F(-9, 10), F(9, 10), F(-1, 2), F(1, 2)); t = 10 ** 80
        cases = {'lens': ([UNIT, (1, 0, 1)], (-2, 3, -2, 2)), 'nested': ([UNIT, (0, 0, F(1, 4)), (F(1, 4), 0, F(1, 4))], BOX),
                 'touching': ([(-1, 0, 1), (1, 0, 1)], BOX), 'inner contact': ([(0, 0, 4), (1, 0, 1)], BOX),
                 'corners': ([(2, 2, 1), (-2, -2, 1), (2, 1, 1)], BOX), 'centres outside': ([(-3, 0, 4), (3, 0, 4)], BOX),
                 'above and below': ([UNIT, (0, 9, 4), (1, -9, 4)], BOX),
                 'tiny': ([(0, 0, F(1, 10 ** 60)), (0, 0, F(1, 10 ** 61))], BOX), 'far': ([(t, -t, 2), (t + 1, -t, 2)], (t - 1, t + 2, -t - 1, -t + 1)),
                 'huge': ([(0, 0, 10 ** 40), (10 ** 20, 0, 10 ** 40)], (-10 ** 20, 2 * 10 ** 20, -10 ** 20, 10 ** 20)),
                 'many': ([(F(i % 8, 2) - 2, F(i // 8, 2) - 2, F(1, 5)) for i in range(64)], BOX),
                 'coincident': ([UNIT, (1, 0, 1), UNIT, (1, 0, 1)], (-2, 3, -2, 2)), 'concentric': ([(0, 0, F(9, 4)), UNIT], BOX)}
        for name, (ds, box) in cases.items():
            with self.subTest(name): self.check(ds, box, max_leaves=48)
        for ds, box, area in [([(F(-1, 2), 0, 1), (F(1, 2), 0, 1)], full, F(9, 5)),    # covered only jointly
                              ([(0, 0, 8)], BOX, 16), ([], BOX, 0), ([(0, 0, 0)], BOX, 0), ([(3, 0, 1), (9, 9, 4)], BOX, 0),
                              ([(3, 3, 2), (0, -3, 1)], BOX, 0)]:                   # contact at a corner and at an edge
            for r in self.check(ds, box).values(): self.assertEqual((r['lower'], r['upper']), (area, area))

    def test_against_reference(self):
        rng = random.Random(2)
        for _ in range(60):
            q = rng.choice((1, 3, 4)); n = lambda a, b: F(rng.randint(a * q, b * q), q)
            ds = [(n(-3, 3), n(-3, 3), F(rng.randint(1, 40), 9)) for _ in range(rng.randint(2, 7))]; x, y = n(-3, 1), n(-3, 1)
            self.check(ds, (x, x + n(1, 4), y, y + n(1, 4)), max_leaves=rng.choice((1, 2, 40)), bits=rng.choice((32, 64)))

    def test_thin_strips_show_the_rounding(self):
        # Over a strip of width 2^-40 the curvature adds less than the 2^-32 rounding grid, so a root
        # rounded to the wrong side, or taken at the wrong end of the strip, leaves the enclosure.
        rng = random.Random(3); w = F(1, 2 ** 40)
        for _ in range(60):
            ds = [(F(rng.randint(-8, 8), 8), F(rng.randint(-8, 8), 8), F(rng.randint(3, 60), 13)) for _ in range(rng.randint(1, 4))]
            x = F(rng.randint(-100, 100), 101); r = self.check(ds, (x, x + w, -9, 9), max_leaves=1, bits=32)[False]
            self.assertLess(r['width'], w * len(ds) * F(1, 2 ** 28))

    def test_precision_bits(self):
        # Over a strip of width 2^-200 the curvature is invisible; the gap is the rounding of the two
        # roots alone, 2 * 2^-bits of the strip width. So the requested precision is the one used.
        w = F(1, 2 ** 200); x = F(1, 3)
        for bits in (32, 64, 128):
            r = self.check([(0, 0, 2)], (x, x + w, -9, 9), max_leaves=1, bits=bits)[False]
            self.assertEqual(r['precision_bits'], bits)
            self.assertLessEqual(r['width'], w * F(2, 2 ** bits)); self.assertGreater(r['width'], w / 2 ** bits)

    def test_order_duplicates_translation(self):
        ds = [UNIT, (1, F(1, 2), 1), (F(-1, 2), -1, 1)]; box = (-2, 3, -3, 2); a = self.union(ds, box, max_leaves=64); t = 10 ** 80
        self.assertEqual(a, self.union(ds[::-1] + ds, box, max_leaves=64))
        self.assertEqual(a, self.union([(x + t, y - t, r) for x, y, r in ds], (box[0] + t, box[1] + t, box[2] - t, box[3] - t), max_leaves=64))

    def test_budget_and_target(self):
        ds = [UNIT, (1, F(1, 3), 1), (F(-1, 2), -1, 1)]; box = (-2, 3, -3, 2); old = self.union(ds, box, max_leaves=1, target_width=F(1, 10 ** 8))
        self.assertEqual((old['status'], old['leaves'], old['strip_evaluations']), ('BUDGET_EXHAUSTED', 1, 1))
        same = self.union(ds, box, target_width=old['width']); self.assertEqual((same['status'], same['leaves']), ('TARGET_REACHED', 1))
        for n in (2, 16, 128):
            new = self.union(ds, box, max_leaves=n, target_width=F(1, 10 ** 8)); self.assertEqual(new['leaves'], n)
            self.assertLessEqual(old['lower'], new['lower']); self.assertLess(new['width'], old['width'])
            self.assertLessEqual(new['upper'], old['upper']); old = new

    def test_support_window(self):
        pair = [UNIT, (1, 0, 1)]; wide = (-1000, 1000, -25, 25); kw = dict(max_leaves=64, target_width=F(1, 1000))
        plain, clipped = (self.union(pair, wide, clip_support=c, **kw) for c in (False, True))
        self.assertEqual(clipped, self.union(pair, (-1, 2, -1, 1), **kw)); self.assertLess(clipped['width'], plain['width'])
        # Disks without common area, contact included, do not widen the window; only with the option.
        away = [(-1001, 0, 1), (999, 27, 4), (0, 900, 4), (1003, 29, 25)]
        self.assertEqual(self.union(pair + away, wide, clip_support=True, **kw), clipped)
        for ds in ([(2, 2, 2)], [(3, 0, 4)], [(9, 9, 1)]): self.assertEqual(self.union(ds, (0, 1, 0, 1), clip_support=True)['upper'], 0)
        r = self.union([(2, 2, F(21, 10))], (0, 1, 0, 1), clip_support=True, target_width=F(1, 10 ** 5), max_leaves=512)
        self.assertGreater(r['lower'], 0)                               # a sliver just past the corner contact
        # Not a guarantee of a narrower result: the cuts lie elsewhere.
        one = [(F(1, 4), 3, F(7, 4))]; box = (F(-7, 4), F(9, 4), F(-9, 4), F(7, 4))
        r = self.check(one, box, max_leaves=48, target_width=F(1, 1000)); self.assertGreater(r[True]['width'], r[False]['width'])

    def test_support_contains_irrational_radius(self):
        x0, x1, y0, y1 = U._support([(F(1, 3), F(-1, 7), F(2))], tuple(map(F, (-9, 9, -9, 9))), 32)
        for v, c, s in ((x0, F(1, 3), -1), (x1, F(1, 3), 1), (y0, F(-1, 7), -1), (y1, F(-1, 7), 1)):
            self.assertGreater(s * (v - c), 0); self.assertGreater((v - c) ** 2, 2); self.assertLess((v - c) ** 2, 2 + F(1, 2 ** 28))

    def test_invariant_guards(self):
        with mock.patch.object(U, '_strip', return_value=(F(2), F(1))): self.refused('OVERLAP_STRIP_INVARIANT', U.enclose, [UNIT], BOX)
        # the strip bound may not exceed the strip itself (area 16 here); 16 is still accepted
        with mock.patch.object(U, '_strip', return_value=(F(0), F(17))): self.refused('OVERLAP_STRIP_INVARIANT', U.enclose, [UNIT], BOX, max_leaves=1)
        with mock.patch.object(U, '_strip', return_value=(F(0), F(16))): self.assertEqual(self.union([UNIT], BOX, max_leaves=1)['upper'], 16)
        real = U._strip
        def worse(ds, a, b, *rest): return real(ds, a, b, *rest) if b - a == 4 else (F(0), (b - a) * 4)
        with mock.patch.object(U, '_strip', worse): self.refused('OVERLAP_REFINEMENT_INVARIANT', U.enclose, [UNIT], (-2, 2, -2, 2))

    def test_claims(self):
        r = self.ok(U.claim_enclosure, CLAIM, max_leaves=64); self.encloses(r['lower'], r['upper'], reference([UNIT, (1, 0, 1)], BOX))
        r = self.ok(U.claim_enclosure, CLAIM, max_leaves=2, target_width=F(1, 10 ** 9), bits=32)   # options reach enclose()
        self.assertEqual((r['status'], r['leaves'], r['precision_bits']), ('BUDGET_EXHAUSTED', 2, 32))
        c = copy.deepcopy(CLAIM); c['matrix'][0][1] = ['1', '0']; self.assertEqual(U.claim_enclosure(c), {'status': 'NOT_SUPPORTED'})


class OtherStage(Base):
    """Stage A17g2f, written by another author: `fine` shares no pi, arctangent or cap code with the oracle,
    `slices` is the strip method (CG-F72) in separate code. Two valid enclosures of one area intersect."""
    def test_against_a17g2f(self):
        import a17g2f_independent as G
        rng = random.Random(5); separated = 0
        for k in range(100):
            q = rng.choice((1, 3, 4, 7)); n = lambda a, b: F(rng.randint(a * q, b * q), q)
            ds = tuple(sorted({(n(-3, 3), n(-3, 3), F(rng.randint(1, 60), rng.choice((4, 7, 9)))) for _ in range(1 if k < 60 else rng.randint(2, 5))}))
            x, y = n(-3, 2), n(-3, 2); box = (x, x + n(0, 4) + F(1, q), y, y + n(0, 4) + F(1, q)); f = G.fine(ds, box)
            if f is not None:                                           # one disk in any position, or disks without overlap
                b = [self.rect(d, box) for d in ds]; lo, hi = sum(v[0] for v in b), sum(v[1] for v in b); separated += 1
                self.assertTrue(f[0] <= hi and lo <= f[1]); self.assertLess(max(hi, f[1]) - min(lo, f[0]), F(1, 10 ** 45))
            if k >= 60:
                r = self.union(list(ds), box, max_leaves=64, target_width=F(1, 10 ** 6)); s = G.slices(ds, box, 64)
                self.assertTrue(r['lower'] <= s[1] and s[0] <= r['upper'])
        self.assertGreater(separated, 60)


class Int64(int):
    """An integer that wraps like a fixed-width one and keeps its type inside a Fraction."""
    def _w(v): return Int64((v + 2 ** 63) % 2 ** 64 - 2 ** 63)
    numerator = property(lambda s: s); denominator = property(lambda s: Int64(1))
    def __mul__(s, o): return Int64._w(int(s) * int(o))
    def __floordiv__(s, o): return Int64._w(int(s) // int(o))
    __rmul__ = __mul__


class Ratio:
    """A foreign rational type; Fraction(Ratio(n, d)) copies n and d as they are."""
    def __init__(s, n, d): s.numerator, s.denominator = n, d


numbers.Rational.register(Ratio)


class Refusal(Base):
    def test_noncanonical_fractions(self):
        # Sign and common factor of every number a caller can pass, with built-in int parts throughout.
        entries = [(R.rational, lambda v: (v,), {})]
        for i in range(3):
            d = lambda v, i=i: UNIT[:i] + (v,) + UNIT[i + 1:]
            entries += [(R.disk_rectangle, lambda v, d=d: (d(v), BOX), {}), (U.enclose, lambda v, d=d: ([d(v)], BOX), {})]
        for i in range(4):
            b = lambda v, i=i: BOX[:i] + (v,) + BOX[i + 1:]
            entries += [(R.disk_rectangle, lambda v, b=b: (UNIT, b(v)), {}), (U.enclose, lambda v, b=b: ([UNIT], b(v)), {})]
        for n, d in ((1, -1), (-1, -1), (1, 0), (2, 4), (-2, 4), (0, 5), (0, -1), (2 ** 1023, 2 ** 1023)):
            v = F(Ratio(n, d)); self.assertEqual((type(v), type(v.numerator), v.denominator), (F, int, d))
            for f, args, kw in entries: self.refused('RATIONAL_NONCANONICAL', f, *args(v), **kw)
            self.refused('RATIONAL_NONCANONICAL', U.enclose, [UNIT], BOX, target_width=v)
        for n, d in ((0, 1), (-1, 1), (-3, 4), (1, 2 ** 1024 - 1)): self.assertEqual(self.ok(R.rational, F(Ratio(n, d))), F(n, d))

    def test_numbers(self):
        fixed = F(Int64(4), Int64(1)); self.assertIs(type(fixed), F); self.assertIsNot(type(fixed.numerator), int)
        for v in (True, 1.0, float('nan'), float('inf'), '1', None, 1j, D(1), Int64(4), fixed, F(Int64(1), Int64(2))):
            for f, args in ((R.disk_rectangle, ((0, 0, v), BOX)), (R.disk_rectangle, (UNIT, (-2, v, -2, 2))), (U.enclose, ([(0, v, 1)], BOX)),
                            (U.enclose, ([UNIT], (-2, 2, -2, v)))): self.refused('RATIONAL_ARGUMENT', f, *args)
            self.refused('RATIONAL_ARGUMENT', U.enclose, [UNIT], BOX, target_width=v)
        # one fixed-width part is enough to refuse
        for n, d in ((Int64(3), 4), (3, Int64(4))):
            q = F(3, 4); q._numerator, q._denominator = n, d; self.refused('RATIONAL_ARGUMENT', R.rational, q)
        for v in (1, F(1), F(1, 2), F(True)): self.ok(R.rational, v)

    def test_range(self):
        top = 2 ** 1024 - 1; self.assertEqual(self.ok(R.rational, -top), -top); self.assertEqual(self.ok(R.rational, F(1, top)), F(1, top))
        for v in (top + 1, -top - 1, F(1, top + 1)):
            self.refused('RATIONAL_RANGE', R.rational, v); self.refused('RATIONAL_RANGE', U.enclose, [(0, 0, 1), (v, 0, 1)], BOX)

    def test_shapes(self):
        # exactly list or tuple of the exact length; a subclass can change what len() and iteration report
        class Tup(tuple): pass
        class Lst(list): pass
        for box in ((0, 0, 0, 1), (0, 1, 1, 1), (1, 0, 0, 1), (0, 1, 1, 0), (0, 1, 0), (0, 1, 0, 1, 0), Tup((0, 1, 0, 1)), Lst((0, 1, 0, 1)), None, '0101'):
            self.refused('RECTANGLE_DOMAIN', R.disk_rectangle, UNIT, box); self.refused('RECTANGLE_DOMAIN', U.enclose, [UNIT], box)
        for d in ((0, 0), (0, 0, 1, 0), Tup(UNIT), Lst(UNIT), None, '001', {0, 1, 2}):
            self.refused('DISK_SHAPE', R.disk_rectangle, d, BOX); self.refused('DISK_SHAPE', U.enclose, [d], BOX)
        for d in ((0, 0, -1), (0, 0, F(-1, 10 ** 9))): self.refused('DISK_RADIUS', R.disk_rectangle, d, BOX); self.refused('DISK_RADIUS', U.enclose, [d], BOX)
        for ds in (None, {UNIT}, iter([UNIT]), Tup([UNIT]), Lst([UNIT]), [(i, 0, 1) for i in range(65)]): self.refused('OVERLAP_DISKS', U.enclose, ds, BOX)
        self.ok(U.enclose, [(i, 0, 1) for i in range(64)], BOX, max_leaves=1)
        for box, d, ds in ((list(BOX), list(UNIT), (UNIT,)), (BOX, UNIT, [list(UNIT)])):         # both plain types pass
            self.ok(R.disk_rectangle, d, box); self.ok(U.enclose, ds, box, max_leaves=1)

    def test_options(self):
        for v in (0, -1, F(-1, 9)): self.refused('OVERLAP_TARGET', U.enclose, [UNIT], BOX, target_width=v)
        for v in (0, 32769, True, 4.0, None): self.refused('OVERLAP_BUDGET', U.enclose, [UNIT], BOX, max_leaves=v)
        for v in (0, 1, None): self.refused('OVERLAP_CLIP_OPTION', U.enclose, [UNIT], BOX, clip_support=v)
        for v in (31, 513, True, 64.0):
            self.refused('PRECISION_BITS', U.enclose, [UNIT], BOX, bits=v); self.refused('PRECISION_BITS', R.disk_rectangle, UNIT, BOX, v)
        for v in (32, 512): self.ok(U.enclose, [UNIT], BOX, bits=v, max_leaves=1)
        self.assertEqual(self.ok(U.enclose, [], BOX, max_leaves=32768)['leaves'], 1)


class Archive(Base):
    @classmethod
    def setUpClass(cls): cls.m, cls.e = V.load()

    def test_shipped_file_is_the_function_of_the_stored_files(self):
        out = V.evaluate(self.m, self.e); self.assertEqual(json.loads((ROOT / 'A17g2e_RECTANGLES_A17g2b.json').read_text()), out)
        self.assertEqual([out[k] for k in ('rows', 'distinct_geometries', 'bounds_confirmed', 'verdicts_added')], [126, 30, 122, 4])
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'out.json'; V.main(['--out', str(p)]); self.assertEqual(p.read_bytes(), (ROOT / 'A17g2e_RECTANGLES_A17g2b.json').read_bytes())
            with self.assertRaises(FileExistsError): V.main(['--out', str(p)])

    def test_added_bounds_against_reference(self):
        # jordan-b16 at eps 3/4: one disk at -1 with r^2 = eps^2 + 16 eps, crossing three edges
        for a in V.evaluate(self.m, self.e)['added']:
            self.assertEqual((a['model'], a['stored_verdict']), ('jordan-b16', 'NOT_SUPPORTED')); lo, hi = map(F, a['bounds'])
            self.encloses(lo, hi, reference([(-1, 0, F(9, 16) + 12)], (-3, 3, -3, 3))); self.assertEqual(hi - lo, F(1, 10 ** 30))

    def test_guards(self):
        for bad in (None, *V.SOURCES):                                  # an exact copy loads; one changed byte in either file does not
            with tempfile.TemporaryDirectory() as t:
                for n in V.SOURCES: (Path(t) / n).write_bytes((ROOT / n).read_bytes() + (b' ' if n == bad else b''))
                if bad is None: self.assertEqual(self.ok(V.load, t), [self.m, self.e])
                else: self.refused('ARCHIVE_DIGEST', V.load, t)
        e = copy.deepcopy(self.e); e['rows'].pop(); self.refused('ARCHIVE_ROWS', V.evaluate, self.m, e)
        e = copy.deepcopy(self.e); e['rows'].append(e['rows'][0]); self.refused('ARCHIVE_ROWS', V.evaluate, self.m, e)
        self.refused('ARCHIVE_ROWS', V.evaluate, {}, dict(rows=[]))
        i = next(i for i, r in enumerate(self.e['rows']) if r['bounds']); lo, hi = self.e['rows'][i]['bounds']
        for b in ([hi, hi], [lo, lo]):
            e = copy.deepcopy(self.e); e['rows'][i]['bounds'] = b; self.refused('ARCHIVE_BOUNDS', V.evaluate, self.m, e)
        for path, row in V.stored_rows(self.m):
            if path == '/audit/47':
                keep = row['oracle']['interval']
                for iv in (['0', '30'], ['31', '36']):
                    row['oracle']['interval'] = iv
                    try: self.refused('ARCHIVE_INTERVAL', V.evaluate, self.m, self.e)
                    finally: row['oracle']['interval'] = keep
        # Numbers in the two inputs are canonical strings; evaluate() is callable without load().
        row = dict(V.stored_rows(self.m))[self.e['rows'][i]['path']]; keep = row['oracle']['interval']
        noncanonical = F(Ratio(-99, -1))
        try:
            for v, why in (([0.0, 99.0], 'RATIONAL_SYNTAX'), ([False, 99], 'RATIONAL_SYNTAX'), ([F(0), noncanonical], 'RATIONAL_SYNTAX'), (['0', '9e1'], 'RATIONAL_SYNTAX'),
                           (['0', '198/2'], 'RATIONAL_NONCANONICAL'), (['0'], 'ARCHIVE_PAIR'), (('0', '99'), 'ARCHIVE_PAIR')):
                row['oracle']['interval'] = v; self.refused(why, V.evaluate, self.m, self.e)
        finally: row['oracle']['interval'] = keep
        nought, much = '0.' + '0' * 30, '99.' + '0' * 30
        e = copy.deepcopy(self.e); e['rows'][i]['bounds'] = [nought, much]; self.ok(V.evaluate, self.m, e)
        for v in ([0.0, much], [nought, 99], [nought, noncanonical], [nought, '99'], [nought, '9e1'], [nought, 'nan'], [nought, '0' + much], [nought, much + '0'], ['-' + nought, much]):
            e['rows'][i]['bounds'] = v; self.refused('ARCHIVE_BOUND_SYNTAX', V.evaluate, self.m, e)
        e['rows'][i]['bounds'] = [nought]; self.refused('ARCHIVE_PAIR', V.evaluate, self.m, e)
        with mock.patch.object(V, 'area_bounds', return_value=None): self.refused('ARCHIVE_NOT_COVERED', V.evaluate, self.m, self.e)


if __name__ == '__main__': unittest.main()
