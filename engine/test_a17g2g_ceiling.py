"""Tests of the post-hoc vector ceiling (a17g2g_ceiling) and of the distinct-partition counts."""
import contextlib, io, json, random, sys, tempfile, unittest
from collections import Counter
from fractions import Fraction as F
from math import sqrt
from pathlib import Path
from unittest.mock import patch
import a17g2g_ceiling as C
import a17g2g_study as S
import a17g2g_union as U
import cg_generate as Gn
import cg_verify as V
from cg_contract import Invalid, area, parse, sha
from test_a17g2g import box, claim, diag, raises

ROOT = Path(__file__).resolve().parent
J2 = S.matrix((('J', '-1', '0', '5/4'), ('J', '1', '0', '5/4')))
DENSE = [[['1/2', '1/4'], ['1', '-1/2'], ['0', '3/8']], [['-1/4', '0'], ['-1/2', '1/8'], ['3/4', '0']], [['1/8', '-1'], ['0', '1/2'], ['1/4', '-1/4']]]


def norms(m, v, z):
    """|(zI - A)v|^2 and |v|^2 by direct rational arithmetic, no engine code."""
    w = []
    for i, row in enumerate(m):
        x = z[0] * v[i][0] - z[1] * v[i][1]; y = z[0] * v[i][1] + z[1] * v[i][0]
        for (a, b), (c, d) in zip(row, v): x -= F(a) * c - F(b) * d; y -= F(a) * d + F(b) * c
        w.append(x * x + y * y)
    return sum(w), sum(a * a + b * b for a, b in v)


def diag3(*c): return S.matrix(tuple(('D', x, y) for x, y in c))


def vector(g, n): return [(F(g.randint(-9, 9), 4), F(g.randint(-9, 9), 4)) for _ in range(n - 1)] + [(F(1), F(0))]


class Theory(unittest.TestCase):
    def test_one_vector_certifies_one_disk(self):
        """CG-F89: |(z - A)v|^2/|v|^2 = |z - c|^2 + |Av|^2 - |c|^2, c = v*Av (|v| = 1)."""
        g = random.Random(1)
        for _ in range(40):
            v = vector(g, 3); a0, n = norms(DENSE, v, (F(0), F(0))); f = lambda x, y: norms(DENSE, v, (F(x), F(y)))[0] / n
            cx, cy = (f(-1, 0) - f(1, 0)) / 4, (f(0, -1) - f(0, 1)) / 4                                # from the polarisation of f
            self.assertGreaterEqual(a0 / n, cx * cx + cy * cy)                                         # so the squared radius is <= eps^2
            z = F(g.randint(-20, 20), 7), F(g.randint(-20, 20), 7)
            self.assertEqual(f(*z), (z[0] - cx) ** 2 + (z[1] - cy) ** 2 + a0 / n - cx * cx - cy * cy)

    def test_weighted_corners(self):
        """CG-F90: the weighted corner sum depends on the weights only through their mean."""
        g = random.Random(2)
        for _ in range(40):
            b = box(F(g.randint(-9, 0), 4), F(g.randint(1, 9), 4), F(g.randint(-9, 0), 3), F(g.randint(1, 9), 3)); v = vector(g, 3)
            w = [F(g.randint(0, 5)) for _ in range(3)] + [F(1)]; w = [x / sum(w) for x in w]; zs = U._corners(b)
            p = tuple(sum(a * z[i] for a, z in zip(w, zs)) for i in (0, 1)); n = norms(DENSE, v, p)[1]
            self.assertEqual(sum(a * norms(DENSE, v, z)[0] for a, z in zip(w, zs)), norms(DENSE, v, p)[0] + C.spread(b, p) * n)

    def test_excludes_is_the_strict_inequality(self):
        q = parse(claim(diag('0', '0', '0')))                                                          # sigma_min(p) = |p|
        self.assertFalse(C.excludes(q, box('-3/5', '3/5', '-4/5', '4/5'), (F(0), F(0))))               # half-diagonal exactly eps
        self.assertTrue(C.excludes(q, box('-3/5', '3/5', '-41/50', '4/5'), (F(0), F(0))))
        self.assertFalse(C.excludes(q, box('0', '1', '0', '1/8'), (F(0), F(0)))); self.assertTrue(C.excludes(q, box('0', '1', '0', '1/8'), (F(1), F(1, 8))))
        for p in ((F(2), F(0)), (F(0), F(-1)), (0.0, 0.0), (F(0), 0.5), [F(0), F(0)]): raises(self, 'CEILING_POINT', C.excludes, q, box('0', '1', '0', '1'), p)


class Proposals(unittest.TestCase):
    def test_eigen(self):
        g = random.Random(3)
        for n in (1, 2, 3, 4, 6):
            m = [[complex(g.uniform(-1, 1), g.uniform(-1, 1)) for _ in range(n)] for _ in range(n)]; h = [[m[i][j] + m[j][i].conjugate() for j in range(n)] for i in range(n)]
            e, u = C._eigen(h); self.assertEqual(e, sorted(e))
            for l, v in zip(e, u):
                self.assertAlmostEqual(sum(abs(x) ** 2 for x in v), 1, places=10)
                for i in range(n): self.assertAlmostEqual(abs(sum(h[i][j] * v[j] for j in range(n)) - l * v[i]), 0, places=9)

    def test_certifies(self):
        q = parse(claim(diag('0', '1'))); one, zero = (F(1), F(0)), (F(0), F(0)); b = box('-1/2', '1/2', '-1/2', '1/2')
        self.assertEqual(C.certifies(q, b, [one, zero])['witness'], [['1', '0'], ['0', '0']]); self.assertIsNone(C.certifies(q, b, [zero, one])); self.assertIsNone(C.certifies(q, b, [zero, zero]))
        with self.assertRaises(Invalid): C.certifies(q, b, [one])                                      # only FALSE_VECTOR is an answer, other codes are errors


class Decision(unittest.TestCase):
    def check(self, c, b):
        """The answer with its own exact proof, checked without the module's decision code."""
        q = parse(c); a, w = C.decide(c, b)
        if a == 'VECTOR': self.assertEqual(V.check_leaf(q, b, w), 'INSIDE')
        if a == 'NONE':
            self.assertTrue(b[0] <= w[0] <= b[1] and b[2] <= w[1] <= b[3]); g = random.Random(4)
            self.assertTrue(V.point_pd(q, w, -C.spread(b, w)))
            for _ in range(5): v = vector(g, q.n); self.assertTrue(any(x > q.eps ** 2 * n for x, n in (norms(c['matrix'], v, z) for z in U._corners(b))))
        return a

    def test_known_boxes(self):
        thin, jordan = claim(diag('0', '7/4')), claim(J2)
        self.assertEqual(self.check(claim(diag('-1/2', '1/2')), box('-1/4', '1/4', '-1/4', '1/4')), 'VECTOR')
        self.assertEqual(self.check(thin, box('5/8', '9/8', '-1/8', '1/8')), 'VECTOR')
        self.assertEqual(self.check(claim(diag('-1/2', '1/2')), box('-1', '1', '-1/2', '1/2')), 'NONE')   # covered by the union, half-diagonal > eps
        self.assertEqual(U.classify(box('-1', '1', '-1/2', '1/2'), U.disks(claim(diag('-1/2', '1/2')))), 'INSIDE_JOINT')
        b = box('-7/4', '-1/4', '-3/4', '3/4')                                                           # in one Jordan disk of radius 3/2, half-diagonal > eps
        self.assertEqual(U.classify(b, U.disks(jordan)), 'INSIDE_ONE'); self.assertEqual(self.check(jordan, b), 'NONE')

    def test_where_eigenvalues_meet(self):
        """Common point of three circles, and ridges of two disks at the edge of the box."""
        three = claim(diag3(('-9/10', '0'), ('9/20', '39/50'), ('9/20', '-39/50'))); b = box('-3/10', '3/10', '-3/10', '3/10')
        with patch.object(C, '_cluster', lambda *a: None): self.assertEqual(self.check(three, b), 'UNDECIDED')
        self.assertEqual(self.check(three, b), 'VECTOR')
        for m, b in ((diag3(('-1', '13/20'), ('13/20', '-1/5'), ('-19/20', '1/5')), box('-3/10', '1/2', '-2/5', '2/5')),
                     (diag3(('-19/20', '-9/20'), ('3/10', '1'), ('11/20', '2/5')), box('-9/20', '1/20', '-1/20', '9/20'))): self.assertEqual(self.check(claim(m), b), 'VECTOR')

    def test_the_scale_of_the_problem_does_not_matter(self):
        for b in (box('0', '1/4', '0', '1/4'), box('-1', '-3/4', '1/2', '1'), box('-3/4', '1/4', '-1', '0'), box('1', '2', '1', '2')):
            seen = {self.check(claim([[[str(F(v) * k) for v in z] for z in r] for r in DENSE], str(k), [str(4 * k * i) for i in (-1, 1, -1, 1)]), tuple(v * k for v in b)) for k in (F(1), F(1, 10 ** 8), F(10 ** 6))}
            self.assertEqual(len(seen), 1); self.assertNotIn('UNDECIDED', seen)

    def test_cluster(self):
        far = ([0.0, 1.0], [[1, 0], [0, 1]]); self.assertIsNone(C._cluster(far, None)); self.assertIsNone(C._cluster(([0.0, 2e-4, 1.0], [[1, 0, 0], [0, 1, 0], [0, 0, 1]]), None))
        want = [0.6, 0.48j, -0.64]; e = [0.0, 1e-5, 1e-5], [[1, 0, 0], [0, 1, 0], [0, 0, 1]]                  # largest value 1e-5: only the first is in the cluster
        self.assertIsNone(C._cluster(e, None)); e = [0.0, 1e-5, 2e-5, 1.0], [[float(i == j) for j in range(4)] for i in range(4)]
        def f(v): t = sqrt(sum(abs(x) ** 2 for x in v)); return 1 + 1 - abs(sum(complex(a).conjugate() * b for a, b in zip(want + [0], v))) / t
        v = C._cluster(e, f); self.assertLess(f(v), 1 + 1e-6); self.assertEqual(v[3], 0)

    def test_random_sums_against_the_reference(self):
        g = random.Random(5); seen = Counter()
        for _ in range(12):
            m = S.matrix(tuple(('J', str(F(g.randint(-8, 8), 8)), '0', str(F(g.randint(1, 16), 8))) if g.random() < .5 else ('D', str(F(g.randint(-8, 8), 8)), str(F(g.randint(-4, 4), 8))) for _ in range(2))); c = claim(m); ds = U.disks(c)
            for _ in range(5):
                w = F(1, g.choice((1, 2, 4))); x, y = F(g.randint(-24, 16), 16), F(g.randint(-24, 16), 16); b = (x, x + w, y, y + w)
                a, k = self.check(c, b), U.classify(b, ds); t = Gn.classify(parse(c), b)['tag']; seen[a] += 1; self.assertNotEqual(a, 'UNDECIDED')
                if a == 'VECTOR': self.assertIn(k, ('INSIDE_ONE', 'INSIDE_JOINT'))
                if t == 'INSIDE' and len(m) > 2: self.assertEqual(a, 'VECTOR')                           # n > 2: INSIDE comes from a vector
        self.assertGreater(min(seen['VECTOR'], seen['NONE']), 5)

    def test_dense(self):
        d = C.dense(7, 6); self.assertEqual((d['boxes'], sum(d['count'].values())), (36, 36)); self.assertFalse([k for k in d['count'] if 'UNDECIDED' in k]); self.assertEqual(d['count'], C.dense(7, 6)['count'])
        self.assertTrue(all((k.count(':') == 2) == k.startswith('UNKNOWN:VECTOR') for k in d['count'])); self.assertTrue(any(k.startswith('UNKNOWN:VECTOR') for k in d['count']))
        with patch.object(C, 'decide', lambda c, b: ('NONE', None)): raises(self, 'CEILING_CONTRADICTION', C.dense, 7, 6)
        with patch.object(C, 'decide', lambda c, b: ('VECTOR', None)): raises(self, 'CEILING_CONTRADICTION', C.dense, 7, 6)

    def test_a_bad_proposal_costs_an_answer_never_a_wrong_one(self):
        c, b = claim(diag('-1/2', '1/2')), box('-1/4', '1/4', '-1/4', '1/4')
        with patch.object(C, '_mixtures', lambda e: iter([[1 + 0j, 9 + 0j]])): self.assertEqual(self.check(c, box('-3/4', '-1/4', '-1/2', '1/2')), 'UNDECIDED')
        with patch.object(C, '_golden', lambda f, lo, hi: hi + 5): self.assertIn(self.check(c, b), ('VECTOR', 'UNDECIDED'))   # clamped to the box

    def test_centre(self):
        c = claim(J2); b = box('-3/2', '-1', '0', '1/2'); n, leaf = C.centre(c, b); self.assertEqual(n, 'EIGENVECTOR'); self.assertEqual(V.check_leaf(parse(c), b, leaf), 'INSIDE')
        c = claim(diag('-1/2', '1/2')); b = box('-1/4', '1/4', '3/8', '3/4'); self.assertIn(C.centre(c, b)[0], ('EIGENVECTOR', 'MIXTURE'))
        self.assertEqual(C.centre(c, box('1', '2', '1', '2')), (None, None)); at = []; real = C._model
        def spy(q, x): b, f, w = real(q, x); return b, lambda *p: at.append(p) or f(*p), w
        with patch.object(C, '_model', spy): C.centre(c, box('1/4', '3/4', '1/8', '5/8'))
        self.assertEqual(at, [(0.5, 0.375)])                                                             # one eigenproblem, at the centre

    def test_mixtures(self):
        m = list(C._mixtures([[1, 0], [0, 1]])); self.assertEqual((len(m), m[0], m[-4]), (65, [1, 0], [0, 1])); self.assertEqual(len(list(C._mixtures([[1]]))), 1)
        for v in m: self.assertAlmostEqual(sum(abs(x) ** 2 for x in v), 1)

    def test_pieces(self):
        c = claim(diag('-1/2', '1/2')); self.assertEqual(C.pieces(c, box('-1/8', '1/8', '-1/8', '1/8')), ('INSIDE', 1)); self.assertEqual(C.pieces(c, box('7/4', '2', '1', '2')), ('OUTSIDE', 1))
        t, n = C.pieces(c, box('-1', '1', '-1/2', '1/2')); self.assertEqual(t, 'INSIDE'); self.assertGreater(n, 1); self.assertIsNone(C.pieces(c, box('-1', '1', '-1/2', '1/2'), 2)); self.assertEqual(C.pieces(c, box('-1', '1', '-1/2', '1/2'), 2 * n - 1), (t, n)); self.assertIsNone(C.pieces(c, box('-1', '1', '-1/2', '1/2'), 2 * n - 2))
        self.assertIsNone(C.pieces(c, box('-2', '2', '-2', '2')))                                         # pieces with different tags


class Shipped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / 'A17g2g_HELDOUT.json').read_bytes(); cls.held = json.loads(cls.raw); cls.x = json.loads((ROOT / 'A17g2g_CEILING.json').read_text())
        cls.rows = C.distinct(cls.held['rows']); cls.claims = {r['model']: r['claim'] for r in cls.held['rows']}

    def test_forty_two_runs_are_thirty_three_partitions(self):
        """A larger profile often returns the same cells; sums over runs count those cells again."""
        rows = self.rows; self.assertEqual((len(self.held['rows']), len(rows)), (42, 33)); a = [r['audit'] for r in rows]
        zoom = Counter((r['model'], tuple(r['domain'])) for r in rows); self.assertEqual(sum(zoom.values()), 33)
        self.assertEqual(sum(x['certified']['INSIDE_ONE']['cells'] for x in a), 173); self.assertEqual(sum(x['certified']['INSIDE_JOINT']['cells'] for x in a), 0)
        self.assertEqual(len({(r['model'], tuple(c['box'])) for r in rows for c in r['cells'] if c['tag'] == 'INSIDE'}), 124)        # partitions share boxes
        t = {k: sum(F(x['unknown_by_class'][k]) for x in a) for k in C.SLACK}; self.assertEqual(t, dict(INSIDE_ONE=F(347, 64), INSIDE_JOINT=F(237, 64), OUTSIDE=F(59, 32)))
        w, i = (sum(F(x[k]) for x in a) for k in ('width', 'ideal_width')); self.assertEqual((w, i, w - i), (F(73679, 256), F(70871, 256), sum(t.values())))
        self.assertEqual(sum(F(x['unknown_by_class']['INSIDE_JOINT']) > 0 for x in a), 8)
        leaves = [w for r in rows if r['witness'] for w in r['witness']['leaves']]; self.assertEqual(len(leaves), 9)
        self.assertEqual(len({(r['model'], tuple(r['cells'][w['index']]['box'])) for r in rows if r['witness'] for w in r['witness']['leaves']}), 9)
        self.assertEqual(Counter(tuple(w['leaf']['witness'][i][0] for i in w['pair']) for w in leaves), {('1', '1'): 7, ('3/4', '1'): 2})

    def test_summary_and_binding(self):
        x = self.x; self.assertEqual((x['schema'], x['status'], x['release'], x['heldout_sha256']), (C.SCHEMA, 'POST_HOC_EXPLANATION_NOT_A_REGISTERED_RESULT', 'HOLD', sha(self.raw)))
        self.assertEqual((x['runs'], x['skipped_runs'], x['distinct_partitions'], len(x['cells'])), (42, 0, 33, 30)); self.assertEqual(x['summary'], C.summary(x['cells']))
        n = Counter((c['oracle'], c.get('answer'), c.get('centre')) for c in x['cells'])
        self.assertEqual(n, {('INSIDE_ONE', 'VECTOR', 'EIGENVECTOR'): 11, ('INSIDE_JOINT', 'VECTOR', 'MIXTURE'): 11, ('INSIDE_JOINT', 'VECTOR', None): 4, ('OUTSIDE', None, None): 4})
        self.assertEqual([c['pieces'] for c in x['cells'] if c['oracle'] == 'OUTSIDE'], [['OUTSIDE', 2]] * 4)
        d = x['dense']; self.assertEqual((d['seed'], d['matrices'], d['boxes'], sum(d['count'].values())), (C.SEED, C.MATRICES, 480, 480))
        u = {k: v for k, v in d['count'].items() if k.startswith('UNKNOWN')}; self.assertEqual((sum(u.values()), sum(v for k, v in u.items() if 'VECTOR' in k)), (256, 120))

    def test_every_stored_cell_and_leaf(self):
        want = {(r['model'], tuple(c['box'])): k for r in self.rows for c, k in zip(r['cells'], r['audit']['classes']) if c['tag'] == 'UNKNOWN' and k in C.SLACK}
        self.assertEqual({(c['model'], tuple(c['box'])): c['oracle'] for c in self.x['cells']}, want)
        for c in self.x['cells']:
            b = tuple(map(F, c['box'])); q = parse(self.claims[c['model']]); self.assertEqual(F(c['area']), area(b)); self.assertEqual(V.policy_tag(q, b), 'UNKNOWN')
            if c['oracle'] != 'OUTSIDE': self.assertEqual((c['answer'], V.check_leaf(q, b, c['leaf'])), ('VECTOR', 'INSIDE'))

    def test_reproduces_one_model(self):
        name = 'H7 two Jordan J(-1;5/4) + J(1;5/4)'; new = C.analyse([r for r in self.held['rows'] if r['model'] == name]); self.assertEqual(len(new), 7)
        old = {tuple(c['box']): c for c in self.x['cells'] if c['model'] == name}
        for c in new: self.assertEqual({k: v for k, v in c.items() if k not in ('leaf', 'centre')}, {k: v for k, v in old[tuple(c['box'])].items() if k not in ('leaf', 'centre')})

    def test_a_missing_vector_is_reported(self):
        with patch.object(C, 'decide', lambda c, b: ('NONE', (F(1), F(2)))): c = [c for c in C.analyse(self.held['rows'][:1]) if c['oracle'] != 'OUTSIDE']
        for r in c: self.assertEqual((r['answer'], r['point'], 'leaf' in r), ('NONE', ['1', '2'], False))
        self.assertTrue(c)

    def test_runs_without_an_analysis_are_skipped_and_counted(self):
        good = self.held['rows'][:2]; bare = dict(model='m', domain=['0', '1', '0', '1'], epochs=1, work=33)
        bad = [dict(bare, status='INVALID:X'), dict(bare, status='COMPLETE', cells=good[0]['cells'], analysis_error='Invalid:X')]
        self.assertEqual(C.distinct(bad + good), C.distinct(good)); self.assertEqual(C.analyse(bad), [])
        with tempfile.TemporaryDirectory() as d:
            h, out = Path(d) / 'h.json', Path(d) / 'o.json'; h.write_text(json.dumps(dict(self.held, rows=bad + good[:1])))
            with patch.object(sys, 'argv', ['x', '--heldout', str(h), '--out', str(out)]), patch.object(C, 'MATRICES', 1), contextlib.redirect_stdout(io.StringIO()): C.main()
            x = json.loads(out.read_text()); self.assertEqual((x['runs'], x['skipped_runs'], x['distinct_partitions']), (3, 2, 1))

    def test_main(self):
        with tempfile.TemporaryDirectory() as d:
            h, out = Path(d) / 'h.json', Path(d) / 'o.json'; h.write_text(json.dumps(dict(self.held, rows=self.held['rows'][:2])))
            run = lambda i: patch.object(sys, 'argv', ['x', '--heldout', str(i), '--out', str(out)])
            with run(h), patch.object(C, 'MATRICES', 1), contextlib.redirect_stdout(io.StringIO()): C.main(); self.assertRaises(FileExistsError, C.main)
            x = json.loads(out.read_text()); self.assertEqual((x['runs'], x['heldout_sha256'], x['dense']['boxes']), (2, sha(h.read_bytes()), 6))
            with run(ROOT / 'A17g2g_EXPLORATION.json'): raises(self, 'CEILING_INPUT', C.main)


if __name__ == '__main__': unittest.main()
