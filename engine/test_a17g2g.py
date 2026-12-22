"""A17g2g tests: unions of overlapping disks, the cover decision, the lens closed form, the
pair-witness candidate, and the shipped study files."""
import contextlib, io, json, random, sys, tempfile, unittest
from fractions import Fraction as F
from math import acos, pi, sqrt
from pathlib import Path
from unittest.mock import patch
import a17g2b_oracle as O
import a17g2e_overlap as E
import a17g2f_independent as I
import a17g2g_study as S
import a17g2g_union as U
import cg_generate as Gn
import cg_verify as V
from cg_contract import Invalid, area, canonical, parse, sha

ROOT = Path(__file__).resolve().parent
DOM = (F(-4), F(4), F(-4), F(4))
UNIT = lambda x, y=0: (F(x), F(y), F(1))
PAIR = (UNIT(F(-1, 2)), UNIT(F(1, 2)))                     # two unit disks, centre distance 1
THIN = (UNIT(F(-15, 16)), UNIT(F(15, 16)))                 # lens of width 1/8
HOLE = (UNIT(0), UNIT(F(3, 2)), UNIT(F(3, 4), F(9, 5)))    # pairwise overlap, uncovered middle
STAR = (UNIT(1), UNIT(F(-3, 5), F(4, 5)), UNIT(F(-3, 5), F(-4, 5)))   # three circles through 0, union covers a neighbourhood of 0
TRIPLE = (UNIT(0), UNIT(F(6, 5)), UNIT(F(3, 5), F(4, 5)))             # rational distances, the three disks share area
BIG = (F(-8), F(8), F(-8), F(8))


def raises(test, code, f, *a, **k):
    try: f(*a, **k)
    except Invalid as e: test.assertEqual(str(e), code); return
    except Exception as e: test.fail(f'{code} expected, got {type(e).__name__}: {e}')
    test.fail(f'{code} expected, nothing raised')


def meets(a, b): return a[0] <= b[1] and b[0] <= a[1]


def box(*v): return tuple(F(x) for x in v)


def claim(matrix, eps='1', domain=('-2', '2', '-2', '2')):
    return dict(schema='cg-a3-claim-v1', matrix=matrix, epsilon=eps, domain=list(domain), depth=6, budget=64, target_unknown='1/3')


def diag(*v): return S.matrix(tuple(('D', str(x), '0') for x in v))


def inside(x, y, ds): return any((x - d[0]) ** 2 + (y - d[1]) ** 2 <= d[2] for d in ds)


def samples(b, n=8):
    return [(b[0] + (b[1] - b[0]) * F(i, n), b[2] + (b[3] - b[2]) * F(j, n)) for i in range(n + 1) for j in range(n + 1)]


class Model(unittest.TestCase):
    def test_blocks(self):
        self.assertEqual(U.disks(claim(diag('-1/2', '1/2'))), PAIR)
        self.assertEqual(U.disks(claim(S.matrix((('J', '0', '0', '3'), ('D', '1/2', '0'))))), ((F(0), F(0), F(4)), (F(1, 2), F(0), F(1))))
        self.assertEqual(U.disks(claim(S.matrix((('J', '-1', '2', '-5/4'), ('J', '1', '0', '5/4'))))), ((F(-1), F(2), F(9, 4)), (F(1), F(0), F(9, 4))))
        self.assertEqual(U.disks(claim(diag('0', '0', '0'))), (UNIT(0),))                      # equal disks are one disk

    def test_agrees_with_the_oracle_on_its_models(self):
        import a17g2_design as Dn
        for fam in ('diagonal', 'jordan'):
            for _, c in Dn.family(fam): self.assertEqual(set(U.disks(c)), set(O.disks(c)))

    def test_refuses_what_it_does_not_cover(self):
        z = ['0', '0']; raises(self, 'UNION_EPSILON', U.disks, claim(diag('0', '1'), eps='0'))
        for m in ([[z, ['1', '0']], [['1', '0'], z]],                       # coupling below the diagonal
                  [[z, ['1', '1']], [z, z]],                                # complex coupling
                  [[z, ['1', '0']], [z, ['1', '0']]],                       # triangular, two eigenvalues
                  [[z, ['1', '0'], z], [z, z, ['1', '0']], [z, z, z]],      # 3x3 Jordan block
                  [[z, z, ['1', '0']], [z, z, z], [z, z, z]]):              # coupling across blocks
            self.assertIsNone(U.disks(claim(m)))

    def test_direct_sum_rule_against_the_exact_gram_test(self):
        """sigma_min(zI - A) > eps  <=>  the Gram matrix is positive definite (cg_verify.point_pd),
        which shares no code with the disk model."""
        for m in S.HELDOUT + S.EXPLORATION:
            c = S.claim(m, m['domains'][0]); q = parse(c); ds = U.disks(c); n = 0
            for x, y in samples(q.domain, 12):
                self.assertEqual(V.point_pd(q, (x, y)), not inside(x, y, ds), (m['label'], x, y)); n += not inside(x, y, ds)
            self.assertTrue(0 < n < 169, m['label'])
        c = claim(diag('-1/2', '1/2')); q = parse(c)
        for z in ((F(0), F(0)), (F(3, 2), F(0)), (F(-1, 2), F(1))): self.assertFalse(V.point_pd(q, z))      # interior and boundary points
        self.assertTrue(V.point_pd(q, (F(0), F(1))))


class Cover(unittest.TestCase):
    def test_decisions(self):
        self.assertEqual(U.cover(box('-1/4', '1/4', '0', '1/4'), PAIR), ('COVERED', 1))
        self.assertEqual(U.cover(box('-1/4', '1/4', '1/2', '3/4'), PAIR), ('COVERED', 2))
        v, w = U.cover(box('-1/4', '1/4', '3/4', 1), PAIR); self.assertEqual(v, 'OPEN'); self.assertFalse(inside(*w, PAIR))
        v, w = U.cover(box('1/4', '5/4', '1/4', '5/4'), HOLE); self.assertEqual(v, 'OPEN'); self.assertFalse(inside(*w, HOLE))     # the hole is found
        self.assertEqual(U.cover(box('0', '3/2', '-1/4', '1/4'), HOLE)[0], 'COVERED')

    def test_the_search_is_breadth_first(self):
        """A box that is open only near the cusp of two disks: a depth-first search would follow the
        covered boxes around the cusp; breadth first reaches a corner in the open wedge."""
        b = box('-3/16', '5/16', '13/16', '7/8'); self.assertEqual(U.cover(b, PAIR)[0], 'OPEN'); self.assertEqual(U.classify(b, PAIR), 'CROSSING')
        b = box('-5/16', '3/16', '55/64', '57/64'); v, w = U.cover(b, PAIR); self.assertEqual(v, 'OPEN')
        self.assertTrue(b[0] <= w[0] <= b[1] and b[2] <= w[1] <= b[3] and not inside(*w, PAIR))

    def test_undecided_is_reported_not_guessed(self):
        b = box('-1/8', '1/8', '-1/8', '1/8')
        self.assertTrue(all(inside(x, y, STAR) for x, y in samples(b, 16)))            # the box is covered ...
        self.assertEqual(U.cover(b, STAR, 256), ('UNDECIDED', None))                   # ... but 0 lies on three circles, interior to none
        self.assertEqual(U.classify(b, STAR, 256), 'UNDECIDED')
        self.assertEqual(U.cover(box('-1/4', '1/4', '1/2', '3/4'), PAIR, 1), ('UNDECIDED', None))
        raises(self, 'UNION_LIMIT', U.cover, b, STAR, 0); raises(self, 'UNION_LIMIT', U.cover, b, STAR, True)

    def test_against_sampling(self):
        r = random.Random(1722); seen = {}
        for _ in range(400):
            ds = tuple(sorted({(F(r.randint(-8, 8), 4), F(r.randint(-8, 8), 4), F(r.randint(1, 12), 4)) for _ in range(r.randint(1, 4))}))
            x, y = F(r.randint(-12, 12), 8), F(r.randint(-12, 12), 8); b = (x, x + F(r.randint(1, 8), 8), y, y + F(r.randint(1, 8), 8))
            k = U.classify(b, ds); seen[k] = seen.get(k, 0) + 1; pts = samples(b)
            if k in ('INSIDE_ONE', 'INSIDE_JOINT'): self.assertTrue(all(inside(x, y, ds) for x, y in pts), (b, ds))
            if k == 'INSIDE_JOINT': self.assertFalse(any(all(inside(x, y, (d,)) for x, y in pts) for d in ds))
            if k in ('OUTSIDE', 'TOUCH'): self.assertFalse(any((x - d[0]) ** 2 + (y - d[1]) ** 2 < d[2] for x, y in pts for d in ds), (b, ds))
            if k == 'CROSSING': w = U.cover(b, ds)[1]; self.assertTrue(b[0] <= w[0] <= b[1] and b[2] <= w[1] <= b[3] and not inside(*w, ds))
        self.assertTrue(all(seen.get(k, 0) >= 5 for k in ('INSIDE_ONE', 'INSIDE_JOINT', 'OUTSIDE', 'CROSSING')), seen)
        self.assertNotIn('UNDECIDED', seen)

    def test_refines_the_oracle_classes(self):
        """Same answer where the a17g2b oracle decides; its UNRESOLVED class is split."""
        r = random.Random(7); split = set()
        same = dict(INSIDE='INSIDE_ONE', OUTSIDE='OUTSIDE', TOUCH='TOUCH', CROSSING='CROSSING')
        for _ in range(600):
            ds = tuple(sorted({(F(r.randint(-6, 6), 4), F(r.randint(-6, 6), 4), F(r.randint(2, 9), 4)) for _ in range(r.randint(2, 3))}))
            x, y = F(r.randint(-12, 12), 8), F(r.randint(-12, 12), 8); b = (x, x + F(r.randint(1, 6), 8), y, y + F(r.randint(1, 6), 8))
            o = O.classify(b, ds, O.disjoint_union(ds)); u = U.classify(b, ds)
            if o == 'UNRESOLVED': self.assertIn(u, ('INSIDE_JOINT', 'CROSSING')); split.add(u)
            else: self.assertEqual(u, same[o], (b, ds))
        self.assertEqual(split, {'INSIDE_JOINT', 'CROSSING'})

    def test_limit_counts_examined_boxes(self):
        self.assertEqual(U.cover(box('-1/4', '1/4', 0, '1/4'), PAIR, 1), ('COVERED', 1))             # one box examined, limit 1
        self.assertEqual(U.cover(box('-1/4', '1/4', '1/2', '3/4'), PAIR, 3), ('COVERED', 2)); self.assertEqual(U.cover(box('-1/4', '1/4', '1/2', '3/4'), PAIR, 2)[0], 'UNDECIDED')
        self.assertEqual(U.cover(box('-1/4', '1/4', '1/4', '3/4'), PAIR), ('COVERED', 2))            # a square is cut across x first
        self.assertIs(U.common_area_zero(UNIT(0), UNIT(5), UNIT(10), 1), True); self.assertIsNone(U.common_area_zero(*TRIPLE, 1))
        self.assertEqual(U.cover(box(0, 1, 0, '1/2'), tuple(UNIT(i) for i in range(16)))[0], 'COVERED')

    def test_rejects(self):
        b = box(0, 1, 0, 1)
        raises(self, 'UNION_BOX', U.cover, (0, 1, 0, 1), PAIR); raises(self, 'UNION_BOX', U.cover, box(1, 1, 0, 1), PAIR)
        raises(self, 'UNION_BOX', U.cover, box(0, 1, 1, 1), PAIR); raises(self, 'UNION_BOX', U.cover, (F(0), F(1), F(0), 1), PAIR)
        raises(self, 'UNION_DISKS', U.cover, b, tuple(UNIT(i) for i in range(17))); raises(self, 'UNION_DISK', U.cover, b, ((F(0), F(0), 1),))
        raises(self, 'UNION_LIMIT', U.common_area_zero, *TRIPLE, 0); raises(self, 'UNION_LIMIT', U.cover, b, PAIR, (1 << 20) + 1)
        raises(self, 'UNION_LIMIT', U.common_area_zero, *TRIPLE, (1 << 20) + 1); self.assertIs(U.common_area_zero(*TRIPLE, 1 << 20), False)
        self.assertEqual(U.cover(box(0, 1, 0, '1/2'), (UNIT(0), UNIT(1)), 1 << 20)[0], 'COVERED')
        raises(self, 'UNION_DISKS', U.cover, b, ()); raises(self, 'UNION_DISKS', U.cover, b, list(PAIR)); raises(self, 'UNION_DISKS', U.cover, b, PAIR + PAIR[:1])
        raises(self, 'UNION_DISK', U.cover, b, ((F(0), F(0), F(0)),)); raises(self, 'UNION_DISK', U.cover, b, ((0, 0, 1),))


class Lens(unittest.TestCase):
    def closed(self, ds, dom=DOM):
        a = U.lens_union(ds, dom, 'oracle'); b = U.lens_union(ds, dom, 'independent')
        self.assertTrue(meets(a, b) and a[1] - a[0] < F(1, 1 << 150) and b[1] - b[0] < F(1, 1 << 150)); return b

    def overlap(self, r, s, d):
        return r * r * acos((d * d + r * r - s * s) / (2 * d * r)) + s * s * acos((d * d + s * s - r * r) / (2 * d * s)) \
            - sqrt((-d + r + s) * (d + r - s) * (d - r + s) * (d + r + s)) / 2

    def test_known_values(self):
        v = self.closed(PAIR); self.assertAlmostEqual(float(v[0]), 4 * pi / 3 + sqrt(3) / 2, places=12)
        for (r2, s2, d) in ((F(1), F(4), F(3, 2)), (F(9, 4), F(1), F(2)), (F(1), F(1), F(15, 8)), (F(1, 4), F(9), F(11, 4)), (F(2), F(3), F(1))):
            ds = ((F(0), F(0), r2), (d, F(0), s2)); v = self.closed(ds, BIG)
            self.assertAlmostEqual(float(v[0]), pi * float(r2 + s2) - self.overlap(sqrt(r2), sqrt(s2), float(d)), places=11, msg=str((r2, s2, d)))

    def test_centre_beyond_the_radical_line(self):
        """r = 1 at 0 and r = 2 at 3/2: t1 = -3/16 < 0, the small disk contributes more than half."""
        a, b = (F(0), F(0), F(1)), (F(3, 2), F(0), F(4)); v = U.lens(a, b)
        self.assertTrue(v[0] > F(157, 100)); self.assertTrue(meets(v, U.lens(b, a))); self.assertTrue(meets(v, U.lens(a, b, 'oracle')))

    def test_rotation_and_position_do_not_matter(self):
        v = self.closed(((F(0), F(0), F(1)), (F(3, 5), F(4, 5), F(1)))); self.assertTrue(meets(v, self.closed(PAIR)))
        self.assertTrue(meets(v, self.closed(((F(1), F(-1), F(1)), (F(1), F(0), F(1))))))

    def test_pair_relations_off_axis(self):
        a = (F(0), F(0), F(1)); self.assertTrue(U._apart(a, (F(3), F(4), F(16))) and U._apart((F(3), F(4), F(16)), a))       # d = 5 = 1 + 4
        self.assertFalse(U._apart(a, (F(3), F(4), F(17)))); self.assertFalse(U._apart((F(1), F(1), F(1)), (F(2), F(2), F(1))))
        self.assertTrue(U._apart((F(-1), F(-2), F(1)), (F(2), F(2), F(4)))); self.assertTrue(U._apart((F(1), F(2), F(1)), (F(4), F(6), F(9))))
        self.assertFalse(U._apart((F(1), F(2), F(1)), (F(4), F(6), F(17)))); self.assertFalse(U._apart(a, a))
        small = (F(3, 10), F(2, 5), F(1, 4)); self.assertTrue(U._within(small, a)); self.assertFalse(U._within(a, small))       # d + r = 1
        self.assertFalse(U._within((F(3, 10), F(2, 5), F(26, 100)), a)); self.assertFalse(U._within((F(-3, 10), F(-2, 5), F(26, 100)), a))
        self.assertTrue(U._within((F(13, 10), F(-8, 5), F(1, 4)), (F(1), F(-2), F(1)))); self.assertTrue(U._within(a, a))
        self.assertFalse(U._within((F(5), F(5), F(1, 4)), a)); self.assertFalse(U._within((F(2), F(0), F(1)), (F(0), F(0), F(4))))
        v = self.closed(((F(1), F(1), F(1)), (F(1), F(2), F(1)))); self.assertTrue(meets(v, self.closed(PAIR)))                 # both centres off both axes

    def test_domain_edges(self):
        for dom in (box('-5/4', 4, -4, 4), box(-4, '5/4', -4, 4), box(-4, 4, '-3/4', 4), box(-4, 4, -4, '3/4'), box(1, 4, -4, 4), box(-4, -1, -4, 4), box(-4, 4, 1, 4), box(-4, 4, -4, -1)):
            self.assertIsNone(U.lens_union(PAIR, dom), dom)
        self.assertTrue(meets(self.closed(PAIR, box('-3/2', '3/2', -1, 1)), self.closed(PAIR)))        # touching the edges from inside is inside
        one = ((F(2), F(1), F(1)),); self.assertIsNotNone(U.lens_union(one, box(1, 3, 0, 2)))
        for dom in (box('3/2', 4, -1, 3), box(0, '5/2', -1, 3), box(0, 4, '1/2', 3), box(0, 4, -1, '3/2')): self.assertIsNone(U.lens_union(one, dom), dom)
        for bits in (64, 512): self.assertIsNotNone(U.lens_union(PAIR, DOM, 'oracle', bits))
        for bits in (63, 513, 200.0): raises(self, 'UNION_BITS', U.lens_union, PAIR, DOM, 'oracle', bits)

    def test_degenerate_pairs(self):
        one = self.closed((UNIT(0),)); two = self.closed((UNIT(0), UNIT(2)))                         # tangent: no lens
        self.assertTrue(two[0] <= 2 * one[1] and 2 * one[0] <= two[1])
        self.assertTrue(meets(self.closed((UNIT(0), (F(1, 2), F(0), F(1, 4)))), one))                # inside, touching from within
        self.assertTrue(meets(self.closed(((F(0), F(0), F(4)), UNIT(F(1, 2)), UNIT(F(-1, 2)))), self.closed(((F(0), F(0), F(4)),))))
        three = self.closed((UNIT(0), UNIT(2), UNIT(4)), BIG); self.assertTrue(meets(three, (3 * one[0], 3 * one[1])))

    def test_refuses_what_it_does_not_cover(self):
        self.assertIsNone(U.lens_union((UNIT(0), UNIT(1, 1)), DOM))                                  # distance sqrt(2)
        self.assertIsNone(U.lens_union(PAIR, box(-1, 4, -4, 4)))                                     # a disk leaves the domain
        self.assertIsNone(U.lens_union(TRIPLE, DOM)); self.assertIs(U.common_area_zero(*TRIPLE), False)     # three disks share area
        self.assertIs(U.common_area_zero(*HOLE), True); self.assertIs(U.common_area_zero(*STAR), True)       # 0 becomes a corner: decided
        moved = tuple((x + F(1, 3), y, r) for x, y, r in STAR[1:] + STAR[:1])                              # the common point never becomes a corner
        self.assertIsNone(U.common_area_zero(*moved, 512))                                                  # undecided is not "zero"
        with patch.object(U, '_rational_root', lambda x: F(1)): self.assertIsNone(U.lens_union(moved, BIG, limit=512))
        self.assertIsNone(U.lens(UNIT(0), UNIT(2))); self.assertIsNone(U.lens(UNIT(0), (F(0), F(0), F(4))))
        raises(self, 'UNION_KIT', U.lens_union, PAIR, DOM, 'float'); raises(self, 'UNION_BITS', U.lens_union, PAIR, DOM, 'oracle', 32)

    def test_meets_the_strip_enclosures(self):
        for ds, dom in ((PAIR, box(-2, 2, -2, 2)), (HOLE, box('-3/2', 3, '-3/2', 3)), ((UNIT(F(-3, 2)), UNIT(0), UNIT(F(3, 2))), box(-3, '7/2', '-3/2', '3/2')),
                        (((F(-1), F(0), F(9, 4)), UNIT(1)), box(-3, '5/2', -2, 2))):
            v = self.closed(ds, dom); e = E.enclose(list(ds), dom, target_width=F(1, 50), max_leaves=4096); s = I.slices(ds, dom, 512)
            self.assertTrue(meets(v, (e['lower'], e['upper'])) and meets(v, s[:2]), ds)

    def test_the_comparison_has_teeth(self):
        """A wrong radical line, a dropped pair term and a skipped triple test each leave the strip enclosure."""
        dom = box(-2, 2, -2, 2); e = E.enclose(list(PAIR), dom, target_width=F(1, 100), max_leaves=4096); ref = (e['lower'], e['upper'])
        with patch.object(U, '_rational_root', lambda x: F(11, 10)): self.assertFalse(meets(U.lens_union(PAIR, dom), ref))
        with patch.object(U, 'lens', lambda *a, **k: (F(0), F(0))): self.assertFalse(meets(U.lens_union(PAIR, dom), ref))
        e = E.enclose(list(TRIPLE), DOM, target_width=F(1, 100), max_leaves=8192)
        with patch.object(U, 'common_area_zero', lambda *a, **k: True): self.assertFalse(meets(U.lens_union(TRIPLE, DOM), (e['lower'], e['upper'])))
        for kit in U.KITS:                                                                  # each kit alone is wrong when its cap is wrong
            mod, name = (O, 'cap_bounds') if kit == 'oracle' else (I, 'half_plane')
            with patch.object(mod, name, lambda *a, **k: (F(0), F(0))): self.assertFalse(meets(U.lens_union(PAIR, dom, kit), ref))


class Witness(unittest.TestCase):
    C = claim(diag('-15/16', '15/16'))

    def test_weights_and_leaf(self):
        q = parse(self.C); b = box('-1/8', '1/8', 0, '1/4')
        self.assertEqual(U.classify(b, THIN), 'INSIDE_JOINT'); self.assertEqual(U.pair_weights(b, *THIN), (F(49, 120), F(71, 120)))
        w = U.pair_witness(self.C, b); self.assertEqual((w['leaf']['witness'], w['pair']), ([['1', '0'], ['1', '0']], [0, 1]))
        self.assertEqual(V.check_leaf(q, b, w['leaf']), 'INSIDE')
        b = box('-1/3', '1/6', 0, '1/4'); w = U.pair_witness(self.C, b); lo, hi = map(F, w['weights']); s = F(w['leaf']['witness'][0][0])
        self.assertTrue(lo <= s * s / (s * s + 1) <= hi and s != 1)                           # the weight of the returned vector is admissible

    def test_the_verifier_rejects_a_weight_outside_the_interval(self):
        q = parse(self.C); b = box('-1/3', '1/6', 0, '1/4')
        for v in (['1', '1'], ['2', '1'], ['1', '0'], ['0', '1']):
            raises(self, 'FALSE_VECTOR', V.check_leaf, q, b, dict(tag='INSIDE', method='VECTOR', witness=[[v[0], '0'], [v[1], '0']]))

    def test_joint_box_without_a_pair_witness(self):
        b = box('-1/2', '1/2', '-1/8', '1/8')                                                # long box across the lens: covered, in no witness disk
        self.assertEqual(U.classify(b, THIN), 'INSIDE_JOINT'); self.assertIsNone(U.pair_weights(b, *THIN)); self.assertIsNone(U.pair_witness(self.C, b))

    def test_single_disk_and_open_boxes(self):
        b = box('-1', '-1/2', 0, '1/4'); w = U.pair_witness(self.C, b); self.assertEqual(w['leaf']['witness'], [['1', '0'], ['0', '0']])
        self.assertIsNone(U.pair_witness(self.C, box('-1/8', '1/8', '1/4', '1/2')))          # crosses the boundary
        raises(self, 'UNION_NOT_DIAGONAL', U.pair_witness, claim(S.matrix((('J', '0', '0', '1'),))), b)
        raises(self, 'UNION_PAIR_RADIUS', U.pair_weights, b, UNIT(0), (F(1), F(0), F(4)))

    def test_a_witness_implies_the_cover_decision(self):
        """Two proofs that share nothing: the algebraic witness and the geometric subdivision."""
        r = random.Random(88); found = {}
        for n in range(600):
            if n % 2:                                                                       # a thin lens and small boxes near its axis
                h = F(r.randint(24, 31), 32); ev = [(str(-h), '0'), (str(h), '0')] + [('0', str(F(r.randint(12, 15), 8)))] * (n % 4 == 3); e = '1'
                x, y = F(r.randint(-6, 2), 32), F(r.randint(-12, 8), 32); b = (x, x + F(r.randint(1, 8), 32), y, y + F(r.randint(1, 8), 32))
            else:
                ev = sorted({(str(F(r.randint(-8, 8), 8)), str(F(r.randint(-4, 4), 8))) for _ in range(r.randint(2, 3))}); e = str(F(r.randint(4, 12), 8))
                x, y = F(r.randint(-10, 10), 8), F(r.randint(-10, 10), 8); b = (x, x + F(r.randint(1, 5), 16), y, y + F(r.randint(1, 5), 16))
            c = claim(S.matrix(tuple(('D', a, b) for a, b in ev)), eps=e); ds = U.disks(c)
            w = U.pair_witness(c, b); k = U.classify(b, ds)
            if w is not None: self.assertIn(k, ('INSIDE_ONE', 'INSIDE_JOINT'), (c, b)); found[k] = found.get(k, 0) + 1
            if k == 'INSIDE_ONE': self.assertIsNotNone(w)
        self.assertTrue(found.get('INSIDE_JOINT', 0) >= 5 and found.get('INSIDE_ONE', 0) >= 5, found)

    def test_the_delivered_generator_is_block_local_and_the_policy_is_fixed(self):
        q = parse(self.C); b = box('-1/8', '1/8', 0, '1/4')
        self.assertEqual(Gn.classify(q, b), dict(tag='UNKNOWN', method='NONE')); self.assertEqual(V.policy_tag(q, b), 'UNKNOWN')
        h = Gn.gram(q, (F(0), F(1, 8))); self.assertEqual([x.r for x in Gn.schur(h)], [1, 0])     # the first non-positive pivot: one eigenvector

    def test_boundary_weights(self):
        a, b = UNIT(F(-3, 5)), UNIT(F(3, 5))                                                 # cusps at (0, +-4/5)
        self.assertEqual(U.pair_weights(box(0, '1/8', '1/2', '4/5'), a, b), (F(0), F(43, 96)))            # a corner on both circles decides nothing
        only = box('-12/25', '12/25', '-16/25', '16/25')                                     # corners on the circle of the weight 1/2
        self.assertEqual(U.pair_weights(only, a, b), (F(1, 2), F(1, 2)))
        c = claim(diag('-3/5', '3/5')); w = U.pair_witness(c, only); self.assertEqual(w['leaf']['witness'], [['1', '0'], ['1', '0']])
        self.assertEqual(U.classify(only, (a, b)), 'INSIDE_JOINT')                           # the subdivision agrees
        self.assertIsNone(U.pair_weights(box('-12/25', '12/25', '-16/25', '17/25'), a, b))

    def test_post_conditions_fail_closed(self):
        b = box('-1/8', '1/8', 0, '1/4')
        with patch.object(V, 'check_leaf', lambda *a: 'UNKNOWN'):
            raises(self, 'UNION_WITNESS_REJECTED', U.pair_witness, self.C, b)
            w = S.witnesses(self.C, [dict(box=[str(v) for v in b], tag='UNKNOWN')], ['INSIDE_JOINT'])
            self.assertEqual((w['offered'], w['rejected'], w['returned'], w['recovered_cells'], w['joint_cells']), (1, 1, 0, 0, 1))
        with patch.object(U, '_apart', lambda a, b: False): raises(self, 'UNION_LENS_GEOMETRY', U.lens, UNIT(0), UNIT(3))
        with patch.object(U, 'lens', lambda *a, **k: (F(100), F(100))): raises(self, 'UNION_LENS_ORDER', U.lens_union, PAIR, DOM)
        w = S.witnesses(self.C, [dict(box=[str(v) for v in b], tag='UNKNOWN')], ['CROSSING']); self.assertEqual(len(w['conflicts']), 1)     # a witness against the class is reported

    def test_simplest_square(self):
        self.assertEqual(U._simplest_square(F(1, 4), F(4)), 1); self.assertEqual(U._simplest_square(F(2), F(2)), None)
        self.assertEqual(U._simplest_square(F(9, 4), F(9, 4)), F(3, 2)); self.assertEqual(U._simplest_square(F(2), F(3)), F(3, 2))


class Audit(unittest.TestCase):
    C = claim(diag('-15/16', '15/16'), domain=('-3/8', '5/8', '-1/2', '1/2'))         # the lens axis x = 0 is no grid line

    def cells(self, tag):
        out = []
        for i in range(4):
            for j in range(4):
                b = (F(-3, 8) + F(i, 4), F(-1, 8) + F(i, 4), F(-1, 2) + F(j, 4), F(-1, 4) + F(j, 4)); out.append(dict(box=[str(v) for v in b], tag=tag(b, U.classify(b, THIN))))
        return out

    def test_ideal_labelling(self):
        ideal = dict(INSIDE_ONE='INSIDE', INSIDE_JOINT='INSIDE', OUTSIDE='OUTSIDE', TOUCH='UNKNOWN', CROSSING='UNKNOWN')
        a = U.audit(self.C, self.cells(lambda b, k: ideal[k]))
        self.assertEqual((a['violations'], a['boundary_contacts'], a['undecided'], a['overlapping']), ([], [], [], True))
        self.assertEqual(sum(F(v['area']) for v in a['certified'].values()), F(a['interval'][0])); self.assertEqual(F(a['certified']['INSIDE_JOINT']['area']), F(a['certified']['INSIDE_JOINT']['cells'], 16))
        self.assertEqual(a['interval'], a['ideal_interval']); self.assertTrue(a['ideal_complete'])
        self.assertEqual(a['certified']['INSIDE_JOINT']['cells'], a['classes'].count('INSIDE_JOINT')); self.assertTrue(a['certified']['INSIDE_JOINT']['cells'] >= 2)

    def test_block_local_labelling_leaves_joint_cells_open(self):
        a = U.audit(self.C, self.cells(lambda b, k: 'INSIDE' if k == 'INSIDE_ONE' else 'OUTSIDE' if k == 'OUTSIDE' else 'UNKNOWN'))
        self.assertEqual(a['violations'], []); self.assertTrue(F(a['unknown_by_class']['INSIDE_JOINT']) > 0)
        self.assertEqual(F(a['ideal_interval'][0]) - F(a['interval'][0]), F(a['unknown_by_class']['INSIDE_JOINT']))
        self.assertEqual(sum(F(v) for v in a['unknown_by_class'].values()), F(a['width']))

    def test_interval_with_outside_cells(self):
        c = claim(diag('-15/16', '15/16'), domain=('-2', '2', '-2', '2')); cells = []; n = dict(INSIDE=0, OUTSIDE=0, UNKNOWN=0)
        for i in range(8):
            for j in range(8):
                b = (F(i - 4, 2), F(i - 3, 2), F(j - 4, 2), F(j - 3, 2)); k = U.classify(b, THIN); t = 'INSIDE' if k == 'INSIDE_ONE' else 'OUTSIDE' if k == 'OUTSIDE' else 'UNKNOWN'
                n[t] += 1; cells.append(dict(box=[str(v) for v in b], tag=t))
        a = U.audit(c, cells); self.assertTrue(n['OUTSIDE'] >= 4 and n['UNKNOWN'] >= 4 and n['INSIDE'] >= 4)
        lo, hi, w = F(n['INSIDE'], 4), 16 - F(n['OUTSIDE'], 4), F(n['UNKNOWN'], 4)
        self.assertEqual((a['interval'], a['width'], a['ideal_interval'], a['ideal_width']), ([str(lo), str(hi)], str(w), [str(lo), str(hi)], str(w)))

    def test_wrong_labels_are_violations(self):
        a = U.audit(self.C, self.cells(lambda b, k: 'INSIDE' if k == 'CROSSING' else 'UNKNOWN'))
        self.assertEqual(len(a['violations']), a['classes'].count('CROSSING')); self.assertTrue(all(v['oracle'] == 'CROSSING' and v['tag'] == 'INSIDE' for v in a['violations']))
        a = U.audit(self.C, self.cells(lambda b, k: 'OUTSIDE' if k == 'INSIDE_JOINT' else 'UNKNOWN'))
        self.assertEqual(len(a['violations']), a['classes'].count('INSIDE_JOINT')); self.assertTrue(len(a['violations']) >= 2)

    def test_contacts_and_undecided(self):
        c = claim(diag('-1', '1'), domain=('-1/2', '1/2', '-1/2', '1/2'))                     # two unit disks touching at 0
        cells = [dict(box=['-1/2', '1/2', '-1/2', '-1/4'], tag='UNKNOWN'), dict(box=['-1/2', '1/2', '-1/4', '1/2'], tag='UNKNOWN')]
        self.assertEqual(U.audit(c, cells)['classes'], ['CROSSING', 'CROSSING'])
        c = claim(diag('1', '3'), domain=('-1', '0', '-1/2', '1/2'))                          # the domain touches a disk at 0
        a = U.audit(c, [dict(box=['-1', '0', '-1/2', '1/2'], tag='OUTSIDE')]); self.assertEqual((a['violations'], len(a['boundary_contacts'])), ([], 1))
        c = claim(S.matrix((('D', '1', '0'), ('D', '-3/5', '4/5'), ('D', '-3/5', '-4/5'))), domain=('-1/8', '1/8', '-1/8', '1/8'))
        a = U.audit(c, [dict(box=['-1/8', '1/8', '-1/8', '1/8'], tag='INSIDE')], 128)
        self.assertEqual((a['violations'], a['undecided'], a['ideal_complete'], a['interval'], a['ideal_interval']), ([], [0], False, ['1/16', '1/16'], ['0', '1/16']))
        a = U.audit(c, [dict(box=['-1/8', '1/8', '-1/8', '1/8'], tag='OUTSIDE')], 128); self.assertEqual(len(a['violations']), 1)    # positive area inside is certain

    def test_rejects(self):
        raises(self, 'UNION_MODEL_NOT_COVERED', U.audit, claim([[['0', '0'], ['1', '0']], [['1', '0'], ['0', '0']]]), [])
        with self.assertRaises(Invalid): U.audit(self.C, self.cells(lambda b, k: 'UNKNOWN')[:-1])           # not a partition


class Series(unittest.TestCase):
    def test_gregory_bounds_nest_over_grids_exactly(self):
        """Coarse grids make a rounding fault visible that a fine grid hides (review 2026-12-21,
        coarse-grid self-inclusion). Exact comparison, no floating point."""
        for x in (F(1, 3), F(2, 5), F(7, 10), F(1, 57), F(1, 239), F(12, 17)):
            lo, hi = I._gregory(x, True, 256), I._gregory(x, False, 256); self.assertTrue(lo < hi and hi - lo <= F(3, 1 << 256))
            last = None
            for q in (2, 3, 4, 6, 8, 10, 12, 20, 40, 80, 128):
                a, b = I._gregory(x, True, q), I._gregory(x, False, q); self.assertTrue(a <= lo and hi <= b, (x, q))
                if last is not None and q % last[0] == 0: self.assertTrue(last[1] <= a and b <= last[2], (x, q))
                last = (q, a, b)

    def test_a_rounding_fault_is_caught_on_a_coarse_grid(self):
        truth = {x: (I._gregory(x, True, 256), I._gregory(x, False, 256)) for x in (F(1, 3), F(2, 5), F(7, 10))}
        dn, up = I._dn, I._up
        def broken(q): return sum(not (I._gregory(x, True, q) <= t[0] and t[1] <= I._gregory(x, False, q)) for x, t in truth.items())
        with patch.object(I, '_dn', up): self.assertTrue(all(broken(q) for q in (2, 4, 6, 8, 12)))          # lower bound rounded up
        with patch.object(I, '_dn', up): self.assertEqual(I._gregory(F(1, 3), True, 6), F(21, 64))              # the review's witness value
        self.assertEqual((I.gaussian_identity(), 2 * 5 ** 6 * 13 ** 6), (150837781250, 150837781250))
        x = F(1, 3); self.assertLess(x - x ** 3 / 3 + x ** 5 / 5, F(21, 64)); self.assertEqual(I._gregory(x, True, 6), F(5, 16))   # an exact upper partial sum refutes it
        with patch.object(I, '_up', dn): self.assertTrue(all(broken(q) for q in (2, 4, 6, 8, 12)))          # upper bound rounded down


class Design(unittest.TestCase):
    def test_models(self):
        seen = set()
        for m in S.HELDOUT + S.EXPLORATION:
            for d in m['domains']:
                c = S.claim(m, d); q = parse(c); ds = U.disks(c); self.assertIsNotNone(ds); self.assertFalse(O.disjoint_union(ds), m['label'])
            k = canonical(S.matrix(m['blocks'])); self.assertNotIn(k, seen); seen.add(k)
        self.assertEqual((len(S.HELDOUT), len(S.EXPLORATION), sum(len(m['domains']) for m in S.HELDOUT)), (7, 3, 14))
        self.assertFalse({m['label'] for m in S.HELDOUT} & {m['label'] for m in S.EXPLORATION})

    def test_every_wide_domain_has_a_closed_form(self):
        for m in S.HELDOUT:
            c = S.claim(m, m['domains'][0]); a = U.lens_union(U.disks(c), parse(c).domain, 'oracle'); b = U.lens_union(U.disks(c), parse(c).domain)
            self.assertTrue(a is not None and meets(a, b), m['label'])
            self.assertIsNone(U.lens_union(U.disks(S.claim(m, m['domains'][1])), parse(S.claim(m, m['domains'][1])).domain))

    def test_matrix_and_guards(self):
        self.assertEqual(S.matrix((('J', '1', '2', '3'), ('D', '4', '5'))), [[['1', '2'], ['3', '0'], ['0', '0']], [['0', '0'], ['1', '2'], ['0', '0']], [['0', '0'], ['0', '0'], ['4', '5']]])
        raises(self, 'STUDY_BLOCK', S.matrix, (('X', '0', '0'),)); raises(self, 'STUDY_BLOCK', S.matrix, (('D', '0'),))

    def test_decision_rules(self):
        fam = lambda n, one='0', out='0': dict(complete=n, unknown_area_by_class=dict(INSIDE_ONE=one, OUTSIDE=out))
        base = dict(complete=3, violations=0, verdicts=dict(strips=dict(CONTAINED=3)), references_consistent=True, runs_with_joint_unknown=1,
                    certified=dict(INSIDE_JOINT=dict(cells=0)), witness=dict(rejected=0, conflicts=0, returned=2), by_family=dict(diagonal=fam(2), jordan=fam(1, '1/8')))
        ok = S.evaluate(base); self.assertEqual(set(ok.values()), {'NOT_FALSIFIED'}); self.assertEqual(sorted(ok), [h['id'] for h in sorted(S.HYPOTHESES, key=lambda h: h['id'])])
        def flip(hyp, **change): self.assertEqual({k for k, v in S.evaluate(dict(base, **change)).items() if v == 'FALSIFIED'}, {hyp})
        flip('H1', violations=1); flip('H2', verdicts=dict(strips=dict(VIOLATED=1), slices=dict(CONTAINED=3))); flip('H2', references_consistent=False)
        flip('H3', certified=dict(INSIDE_JOINT=dict(cells=1))); flip('H4', runs_with_joint_unknown=0)
        flip('H5', witness=dict(rejected=1, conflicts=0, returned=2)); flip('H5', witness=dict(rejected=0, conflicts=1, returned=2))
        flip('H6', by_family=dict(diagonal=fam(2, out='1/4'), jordan=fam(1, '1/8'))); flip('H7', by_family=dict(diagonal=fam(2), jordan=fam(1)))
        self.assertEqual(S.evaluate(dict(base, witness=dict(rejected=0, conflicts=0, returned=0)))['H5'], 'INCONCLUSIVE')
        self.assertEqual(S.evaluate(dict(base, by_family=dict(diagonal=fam(0), jordan=fam(0))))['H6'], 'INCONCLUSIVE')
        self.assertEqual(set(S.evaluate(dict(base, complete=0)).values()), {'INCONCLUSIVE'})


class Shipped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {n: (ROOT / f'A17g2g_{n}.json').read_bytes() for n in ('EXPLORATION', 'PREREGISTRATION', 'HELDOUT')}
        cls.expl, cls.reg, cls.held = (json.loads(cls.files[n]) for n in ('EXPLORATION', 'PREREGISTRATION', 'HELDOUT'))

    def test_registration_binds_design_code_and_exploration(self):
        d = S.design(S.HELDOUT); reg, held = self.reg, self.held
        self.assertEqual((reg['schema'], reg['status'], reg['release']), (S.REGISTRATION, 'REGISTERED_BEFORE_HELDOUT_RUNS', 'HOLD'))
        self.assertEqual(reg['design_sha256'], sha(canonical(d))); self.assertEqual(reg['design'], json.loads(canonical(d)))
        self.assertEqual(reg['code_sha256'], S.code()); self.assertEqual(held['code_sha256'], reg['code_sha256'])       # analysis code unchanged since registration
        self.assertEqual(reg['exploration'], dict(file='A17g2g_EXPLORATION.json', sha256=sha(self.files['EXPLORATION']), models=[m['label'] for m in S.EXPLORATION]))
        self.assertEqual(held['registration'], dict(file='A17g2g_PREREGISTRATION.json', sha256=sha(self.files['PREREGISTRATION'])))
        self.assertEqual(S.registered(ROOT / 'A17g2g_PREREGISTRATION.json'), held['registration'])
        self.assertTrue(self.expl['finished_utc'] <= reg['written_utc'] < held['started_utc'])
        self.assertEqual([h['id'] for h in reg['hypotheses']], [h['id'] for h in S.HYPOTHESES]); self.assertEqual(reg['hypotheses'], [dict(h) for h in S.HYPOTHESES])
        self.assertEqual(held['design'], reg['design']); self.assertEqual(sorted(held['hypotheses']), sorted(h['id'] for h in S.HYPOTHESES))

    def test_the_runner_refuses_a_changed_design_or_changed_code(self):
        path = ROOT / 'A17g2g_PREREGISTRATION.json'
        with patch.object(S, 'PROFILES', ((1, 33),)): raises(self, 'STUDY_REGISTRATION_DESIGN', S.registered, path)
        with patch.object(S, 'HELDOUT', S.HELDOUT[:-1]): raises(self, 'STUDY_REGISTRATION_DESIGN', S.registered, path)
        with patch.object(S, 'SEED', 1): raises(self, 'STUDY_REGISTRATION_DESIGN', S.registered, path)
        changed = dict(S.code(), **{'a17g2g_union.py': '0' * 64})
        with patch.object(S, 'code', lambda: changed): raises(self, 'STUDY_REGISTRATION_CODE', S.registered, path)
        raises(self, 'STUDY_REGISTRATION_DESIGN', S.registered, ROOT / 'A17g2g_EXPLORATION.json')
        raises(self, 'STUDY_EXPLORATION', S.registration, ROOT / 'A17g2g_HELDOUT.json')

    def test_a_registration_with_a_forged_design_or_digest_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            for change in (dict(design=dict(self.reg['design'], seed=1)), dict(design_sha256='0' * 64), dict(schema='x'), dict(code_sha256={})):
                f = Path(d) / 'r.json'; f.write_text(json.dumps(dict(self.reg, **change)))
                raises(self, 'STUDY_REGISTRATION_CODE' if 'code_sha256' in change else 'STUDY_REGISTRATION_DESIGN', S.registered, f)
            for change in (dict(schema='x'), dict(part='heldout')):
                f = Path(d) / 'e.json'; f.write_text(json.dumps(dict(self.expl, **change))); raises(self, 'STUDY_EXPLORATION', S.registration, f)

    def test_every_registered_run_is_there_once(self):
        want = sorted((m['label'], list(d), list(p)) for m in S.HELDOUT for d in m['domains'] for p in S.PROFILES)
        rows = self.held['rows']; self.assertEqual(sorted((r['model'], r['domain'], [r['epochs'], r['work']]) for r in rows), want)
        self.assertEqual([r['order'] for r in rows], list(range(42))); self.assertTrue(all(r['status'] == 'COMPLETE' for r in rows))
        models = {m['label']: m for m in S.HELDOUT}
        for r in rows: self.assertEqual(r['claim'], S.claim(models[r['model']], r['domain']))                # the engine certified the registered claim

    def test_heldout_summary(self):
        s = self.held['summary']; self.assertEqual(self.held['status'], 'SINGLE_RUNS_ONE_HOST_REGISTERED')
        self.assertEqual((s['runs'], s['complete'], s['not_complete'], s['analysis_errors']), (42, 42, [], []))
        self.assertEqual((s['violations'], s['boundary_contacts'], s['undecided'], s['ideal_incomplete_runs'], s['intervals_recomputed_equal']), (0, 0, 0, 0, True))
        self.assertEqual(s['certified'], dict(INSIDE_ONE=dict(cells=246, area='17813/256'), INSIDE_JOINT=dict(cells=0, area='0')))
        self.assertEqual(s['unknown_area_by_class'], dict(CROSSING='70055/256', INSIDE_JOINT='243/64', INSIDE_ONE='175/32', OUTSIDE='59/32', TOUCH='15/4', UNDECIDED='0'))
        self.assertEqual((s['runs_with_joint_unknown'], s['engine_width_total'], s['ideal_width_total']), (11, '73859/256', '71015/256'))
        u = s['unknown_area_by_class']; self.assertEqual(F(s['engine_width_total']) - F(s['ideal_width_total']), F(u['INSIDE_JOINT']) + F(u['INSIDE_ONE']) + F(u['OUTSIDE']))
        d, j = s['by_family']['diagonal'], s['by_family']['jordan']; self.assertEqual((d['complete'], j['complete']), (24, 18))
        self.assertEqual((d['unknown_area_by_class']['INSIDE_ONE'], d['unknown_area_by_class']['OUTSIDE'], d['unknown_area_by_class']['INSIDE_JOINT']), ('0', '0', '43/64'))
        self.assertEqual((j['unknown_area_by_class']['INSIDE_ONE'], j['unknown_area_by_class']['OUTSIDE'], j['unknown_area_by_class']['INSIDE_JOINT']), ('175/32', '59/32', '25/8'))
        self.assertEqual(s['witness'], dict(offered=285, returned=15, rejected=0, conflicts=0, joint_cells=15, joint_area='43/64', recovered_cells=15, recovered_area='43/64'))
        self.assertEqual(s['verdicts'], dict(closed_oracle=dict(CONTAINED=21, NOT_SUPPORTED=21), closed_independent=dict(CONTAINED=21, NOT_SUPPORTED=21), strips=dict(CONTAINED=42), slices=dict(CONTAINED=42)))
        self.assertEqual((s['references'], s['references_consistent'], s['references_overlapping'], s['closed_form_available']), (14, True, 14, 7))
        self.assertEqual(set(self.held['hypotheses'].values()), {'NOT_FALSIFIED'})

    def test_rows_summary_and_verdicts_follow_from_the_stored_cells(self):
        """Nothing in the analysis needs the engine again: audit, verdicts, witnesses, summary and
        hypothesis verdicts are recomputed from the stored claims, cells and references."""
        for name in ('held', 'expl'):
            x = getattr(self, name); refs = x['references']
            for r in x['rows']:
                self.assertEqual(U.audit(r['claim'], r['cells']), r['audit'], (r['model'], r['order'])); lo, hi = map(F, r['interval']); ref = refs[r['reference']]
                self.assertEqual(r['verdicts'], {k: I.verdict(None if ref[k] is None else tuple(map(F, ref[k])), lo, hi) for k in S.REFERENCES})
                self.assertEqual(S.witnesses(r['claim'], r['cells'], r['audit']['classes']), r['witness'])
                self.assertEqual(len(r['cells']), r['leaves']); self.assertEqual(ref['disks'], r['audit']['disks'])
            self.assertEqual(S.summary(x['rows'], refs), x['summary'])
        self.assertEqual(S.evaluate(self.held['summary']), self.held['hypotheses']); self.assertIsNone(self.expl['hypotheses'])
        self.assertEqual((self.expl['status'], self.expl['registration'], self.expl['summary']['runs'], self.expl['summary']['violations']), ('SINGLE_RUNS_ONE_HOST_EXPLORATION_NOT_EVIDENCE', None, 21, 0))

    def test_every_witness_leaf_passes_the_delivered_leaf_check(self):
        n = 0
        for r in self.held['rows']:
            if r['witness'] is None: continue
            q = parse(r['claim'])
            for w in r['witness']['leaves']:
                b = tuple(F(v) for v in r['cells'][w['index']]['box']); n += 1
                self.assertEqual(V.check_leaf(q, b, w['leaf']), 'INSIDE'); self.assertEqual(V.policy_tag(q, b), 'UNKNOWN'); self.assertEqual(r['cells'][w['index']]['tag'], 'UNKNOWN')
                self.assertEqual(r['audit']['classes'][w['index']], 'INSIDE_JOINT'); self.assertTrue(all(x != '0' for x, _ in (w['leaf']['witness'][i] for i in w['pair'])))
        self.assertEqual(n, 15)

    def test_stored_references(self):
        refs = self.held['references']; self.assertEqual(len(refs), 14)
        for k, v in refs.items():
            have = [tuple(map(F, v[n])) for n in S.REFERENCES if v[n] is not None]; self.assertTrue(all(meets(a, b) for a in have for b in have), k)
            self.assertEqual(v['strips_status'], 'TARGET_REACHED'); self.assertTrue(F(v['strips'][1]) - F(v['strips'][0]) <= S.STRIP_TARGET)
            if v['closed_oracle'] is not None: self.assertTrue(all(F(v[n][1]) - F(v[n][0]) < F(1, 1 << 150) for n in ('closed_oracle', 'closed_independent')))
        m = S.HELDOUT[1]; c = S.claim(m, m['domains'][1]); self.assertEqual(S.reference(c), refs[m['label'] + '|' + ','.join(m['domains'][1])])    # one recomputed in full
        m = S.HELDOUT[2]; k = m['label'] + '|' + ','.join(m['domains'][1]); self.assertEqual(S.reference(S.claim(m, m['domains'][1])), refs[k])
        self.assertEqual((refs[k]['strips'], refs[k]['slices'], refs[k]['consistent']), (['1', '1'], ['1', '1'], True))          # enclosures of width 0 that touch do meet
        m = S.HELDOUT[3]; c = S.claim(m, m['domains'][0]); k = m['label'] + '|' + ','.join(m['domains'][0])
        self.assertEqual({n: S.pair(U.lens_union(U.disks(c), parse(c).domain, n.split('_')[1])) for n in ('closed_oracle', 'closed_independent')}, {n: refs[k][n] for n in ('closed_oracle', 'closed_independent')})

    def test_summary_counts_only_analysed_runs_and_needs_every_flag(self):
        rows = [dict(r) for r in self.held['rows'][:6]]; refs = dict(self.held['references']); base = S.summary(rows, refs)
        self.assertEqual((base['runs'], base['complete'], base['intervals_recomputed_equal'], base['references_consistent']), (6, 6, True, True))
        one = [dict(rows[0], interval_recomputed_equal=False)] + rows[1:]; self.assertFalse(S.summary(one, refs)['intervals_recomputed_equal'])
        k = next(iter(refs)); self.assertFalse(S.summary(rows, dict(refs, **{k: dict(refs[k], consistent=False)}))['references_consistent'])
        failed = dict(model='m', domain=['0', '1', '0', '1'], epochs=1, work=33, status='COMPLETE', analysis_error='Invalid:X')
        stopped = dict(model='m', domain=['0', '1', '0', '1'], epochs=1, work=33, status='INVALID:X')
        s = S.summary(rows + [failed, stopped], refs); self.assertEqual((s['runs'], s['complete'], len(s['analysis_errors']), len(s['not_complete'])), (8, 6, 1, 1))
        self.assertEqual(s['unknown_area_by_class'], base['unknown_area_by_class'])


class Runner(unittest.TestCase):
    """One real engine run through the study path; it reproduces the stored exploration row."""
    MODEL = dict(S.EXPLORATION[0], domains=S.EXPLORATION[0]['domains'][2:3])

    def stored(self):
        x = json.loads((ROOT / 'A17g2g_EXPLORATION.json').read_text())
        return x, next(r for r in x['rows'] if r['model'] == self.MODEL['label'] and r['domain'] == list(self.MODEL['domains'][0]) and (r['epochs'], r['work']) == (1, 33))

    def test_series_reproduces_the_stored_row(self):
        x, old = self.stored(); lines = []
        with patch.object(S, 'PROFILES', ((1, 33),)): rows, refs = S.series((self.MODEL,), lines.append)
        self.assertEqual((len(rows), len(refs), len(lines)), (1, 1, 1)); new = rows[0]; self.assertIn('joint_unknown=1/16', lines[0])
        for k in ('status', 'claim', 'interval', 'leaves', 'cells', 'cells_sha256', 'audit', 'verdicts', 'witness', 'interval_recomputed_equal', 'reference', 'domain', 'model'):
            self.assertEqual(new[k], old[k], k)
        self.assertEqual(refs[new['reference']], x['references'][old['reference']]); self.assertEqual(new['order'], 0)
        self.assertEqual(new['witness']['recovered_area'], '1/16'); self.assertNotIn('analysis_error', new)

    def test_a_failing_analysis_keeps_the_engine_result(self):
        def boom(*a): raise Invalid('BOOM')
        with patch.object(S, 'PROFILES', ((1, 33),)), patch.object(U, 'audit', boom): rows, refs = S.series((self.MODEL,), lambda s: None)
        r = rows[0]; self.assertEqual((r['status'], r['analysis_error']), ('COMPLETE', 'Invalid:BOOM')); self.assertTrue(r['cells'] and 'audit' not in r and 'witness' not in r)
        s = S.summary(rows, refs); self.assertEqual((s['runs'], s['complete'], len(s['analysis_errors'])), (1, 0, 1)); self.assertEqual(set(S.evaluate(s).values()), {'INCONCLUSIVE'})

    def test_a_rejected_leaf_becomes_an_analysis_error(self):
        """Known weakness of the registered runner (NR14): the run drops out instead of falsifying H5.
        The stored runs have no analysis error, so no rejection was hidden there."""
        with patch.object(S, 'PROFILES', ((1, 33),)), patch.object(U, '_simplest_square', lambda *a: F(50)): rows, refs = S.series((self.MODEL,), lambda s: None)
        s = S.summary(rows, refs); self.assertEqual((rows[0]['analysis_error'], s['complete'], len(s['analysis_errors'])), ('Invalid:FALSE_VECTOR', 0, 1)); self.assertEqual(S.evaluate(s)['H5'], 'INCONCLUSIVE')
        held = json.loads((ROOT / 'A17g2g_HELDOUT.json').read_text()); self.assertEqual((held['summary']['complete'], held['summary']['analysis_errors'], [r for r in held['rows'] if 'analysis_error' in r]), (42, [], []))

    def test_reference_reports_enclosures_that_do_not_meet(self):
        c = S.claim(self.MODEL, self.MODEL['domains'][0]); self.assertTrue(S.reference(c)['consistent'])
        with patch.object(I, 'slices', lambda ds, dom: (F(5), F(6), 1)): self.assertFalse(S.reference(c)['consistent'])
        with patch.object(U, 'disks', lambda c: None): raises(self, 'STUDY_MODEL', S.reference, c)

    def main(self, *argv):
        with patch.object(sys, 'argv', ['a17g2g_study.py', *map(str, argv)]), contextlib.redirect_stdout(io.StringIO()): S.main()

    def test_main_writes_new_files_only_and_checks_the_registration_first(self):
        with tempfile.TemporaryDirectory() as d, patch.object(S, 'PROFILES', ((1, 33),)), patch.object(S, 'EXPLORATION', (self.MODEL,)):
            out = Path(d) / 'e.json'; self.main('--part', 'exploration', '--out', out); x = json.loads(out.read_text())
            self.assertEqual((x['schema'], x['part'], x['status'], x['registration'], x['hypotheses'], x['summary']['runs']), (S.SCHEMA, 'exploration', 'SINGLE_RUNS_ONE_HOST_EXPLORATION_NOT_EVIDENCE', None, None, 1))
            self.assertEqual(x['code_sha256'], S.code()); self.assertEqual(out.read_text(), json.dumps(x, indent=1, sort_keys=True) + '\n')
            with self.assertRaises(FileExistsError): self.main('--part', 'exploration', '--out', out)
            reg = Path(d) / 'r.json'; self.main('--part', 'preregister', '--out', reg, '--exploration', out); r = json.loads(reg.read_text())
            self.assertEqual((r['schema'], r['exploration']['sha256'], r['code_sha256']), (S.REGISTRATION, sha(out.read_bytes()), S.code()))
            held = Path(d) / 'h.json'                                                            # the design was patched after r.json: profiles differ from the code only inside this block
            raises(self, 'STUDY_REGISTRATION', self.main, '--part', 'heldout', '--out', held); raises(self, 'STUDY_EXPLORATION', self.main, '--part', 'preregister', '--out', held)
            with patch.object(S, 'PROFILES', ((1, 17),)): raises(self, 'STUDY_REGISTRATION_DESIGN', self.main, '--part', 'heldout', '--out', held, '--registration', reg)
            self.assertFalse(held.exists())                                                      # refused before the output file is created
            with patch.object(S, 'HELDOUT', (self.MODEL,)):
                reg2 = Path(d) / 'r2.json'; self.main('--part', 'preregister', '--out', reg2, '--exploration', out)
                self.main('--part', 'heldout', '--out', held, '--registration', reg2); h = json.loads(held.read_text())
            self.assertEqual((h['part'], h['status'], h['registration'], h['summary']['runs']), ('heldout', 'SINGLE_RUNS_ONE_HOST_REGISTERED', dict(file='r2.json', sha256=sha(reg2.read_bytes())), 1))
            self.assertEqual(h['hypotheses'], S.evaluate(h['summary'])); self.assertEqual(h['hypotheses']['H4'], 'NOT_FALSIFIED')


if __name__ == '__main__':
    unittest.main()
