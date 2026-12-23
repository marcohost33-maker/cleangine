import copy, io, itertools, json, os, random, subprocess, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction as F
from pathlib import Path
from unittest import mock
import a14_checker as I, a17g2d_families as D, a17g2g_ceiling as C, a17g2h_run as R, a17g2h_search as S, a17g2h_study as T, a17g2h_vector as X
import a8_basis, a9_partition as V, a9_search as A9, families, cg_generate as G, cg_verify as CV
from cg_contract import Invalid, area, canonical, parse, sha

ROOT = Path(__file__).resolve().parent
EXPLORED = [json.loads(x) for x in (ROOT / 'A17g2h_EXPLORATION.jsonl').read_text().splitlines()]
ROWS = {r['label']: r for r in EXPLORED if r['schema'] == T.ROW}


def problem(a, eps='1', domain=('-4', '4', '-4', '4')):
    return parse(dict(schema='cg-a3-claim-v1', matrix=[[[str(x), str(y)] for x, y in r] for r in a], epsilon=str(eps), domain=[str(v) for v in domain], depth=6, budget=64, target_unknown='1/3'))


def rnd(g, n, k=6, d=(1, 2, 3)): return [[(F(g.randint(-k, k), g.choice(d)), F(g.randint(-k, k), g.choice(d))) for _ in range(n)] for _ in range(n)]
def box(g, scale=(1, 2, 4)):
    x, y, w, h = F(g.randint(-9, 9), 4), F(g.randint(-9, 9), 4), F(1, g.choice(scale)), F(1, g.choice(scale)); return x, x + w, y, y + h
def corner(q, z, v):
    """|(zI - A)v|^2 written out, no code of the stage."""
    out = F(0)
    for i in range(q.n):
        x = y = F(0)
        for j in range(q.n):
            r, s = (z[0] if i == j else 0) - q.a[i][j][0], (z[1] if i == j else 0) - q.a[i][j][1]; x += r * v[j][0] - s * v[j][1]; y += r * v[j][1] + s * v[j][0]
        out += x * x + y * y
    return out


def determinant(m):
    m = [r[:] for r in m]; d = F(1)
    for i in range(len(m)):
        k = next((r for r in range(i, len(m)) if m[r][i]), None)
        if k is None: return F(0)
        if k != i: m[i], m[k] = m[k], m[i]; d = -d
        d *= m[i][i]
        for r in range(i + 1, len(m)): f = m[r][i] / m[i][i]; m[r] = [a - f * b for a, b in zip(m[r], m[i])]
    return d


def no_vector(q, b, p):
    """CG-F92 decided from the definition: phi(p) = r2 - |p|^2 + sigma_min(z I - A)^2 with z = centre + p, on the
    2n x 2n real form, by leading minors."""
    n = q.n; hx, hy = (b[1] - b[0]) / 2, (b[3] - b[2]) / 2; z = (b[0] + hx + p[0], b[2] + hy + p[1]); t = q.eps ** 2 - hx * hx - hy * hy + p[0] ** 2 + p[1] ** 2
    m = [[None] * (2 * n) for _ in range(2 * n)]
    for i in range(n):
        for j in range(n):
            r, s = (z[0] if i == j else 0) - q.a[i][j][0], (z[1] if i == j else 0) - q.a[i][j][1]; m[i][j] = m[i + n][j + n] = F(r); m[i][j + n] = -F(s); m[i + n][j] = F(s)
    h = [[sum(m[k][i] * m[k][j] for k in range(2 * n)) - (t if i == j else 0) for j in range(2 * n)] for i in range(2 * n)]
    return all(determinant([r[:k] for r in h[:k]]) > 0 for k in range(1, 2 * n + 1))


class Vector(unittest.TestCase):
    def test_corner_identity(self):
        g = random.Random(1)
        for _ in range(60):
            q = problem(rnd(g, g.randint(1, 4)), F(g.randint(1, 6), 2)); b = box(g); v = [(F(g.randint(-3, 3)), F(g.randint(-3, 3), 2)) for _ in range(q.n)]; l, hx, hy = X.local(q, b)
            worst = max(corner(q, z, v) for z in itertools.product(b[:2], b[2:])); self.assertEqual(X.excess(l, hx, hy, q.eps, v), worst - q.eps ** 2 * sum(x * x + y * y for x, y in v))

    def test_leaf_is_what_the_delivered_check_accepts(self):
        g = random.Random(2); n = [0, 0]
        for _ in range(300):
            q = problem(rnd(g, 2, 2), F(g.randint(2, 6), 2)); b = box(g); v = [(F(g.randint(-1, 1)), F(g.randint(-1, 1))) for _ in range(2)]; w = X.leaf(*X.local(q, b), q.eps, v)
            bare = dict(tag='INSIDE', method='VECTOR', witness=[[str(x) for x in z] for z in v]); n[w is not None] += 1
            if w is not None: self.assertEqual(w, bare); self.assertEqual(CV.check_leaf(q, b, w), 'INSIDE')
            else:
                with self.assertRaises(Invalid): CV.check_leaf(q, b, bare)
        self.assertTrue(min(n) > 20, n)

    def test_equality_is_a_certificate(self):
        q = problem([[(F(0), F(0))]], '5'); v = [(F(1), F(0))]
        self.assertEqual(X.excess(*X.local(q, (F(0), F(3), F(0), F(4))), q.eps, v), 0); self.assertIsNotNone(X.leaf(*X.local(q, (F(0), F(3), F(0), F(4))), q.eps, v))
        self.assertIsNone(X.leaf(*X.local(q, (F(0), F(3), F(0), F(4))), q.eps, [(F(0), F(0))]))

    def test_every_cut_is_a_bound(self):
        g = random.Random(3)
        for _ in range(60):
            q = problem(rnd(g, g.randint(1, 4))); b = box(g); l, hx, hy = X.local(q, b); v = [(F(g.randint(-3, 3)), F(g.randint(-3, 3))) for _ in range(q.n)]; p = (hx * F(g.randint(-4, 4), 4), hy * F(g.randint(-4, 4), 4))
            nn = sum(x * x + y * y for x, y in v); z = (b[0] + hx + p[0], b[2] + hy + p[1])
            self.assertLessEqual(corner(q, z, v) + (hx * hx + hy * hy - p[0] ** 2 - p[1] ** 2) * nn, X.excess(l, hx, hy, q.eps, v) + q.eps ** 2 * nn)

    def test_exclusion_equals_the_definition(self):
        g = random.Random(4); n = [0, 0]
        for _ in range(120):
            q = problem(rnd(g, g.randint(1, 3)), F(g.randint(3, 8), 2)); b = box(g); l, hx, hy = X.local(q, b); s = q.eps ** 2 - hx * hx - hy * hy; p = (hx * F(g.randint(-2, 2), 2), hy * F(g.randint(-2, 2), 2)); r = X.cut_off(l, s, *p); n[r] += 1
            self.assertEqual(r, no_vector(q, b, p))
        self.assertTrue(min(n) > 20, n)

    def test_exclusion_point_is_only_a_hint(self):
        q = problem([[(F(0), F(0)), (F(3), F(0))], [(F(0), F(0)), (F(0), F(0))]], '1/2'); b = (F(3), F(13, 4), F(0), F(1, 4)); self.assertTrue(X.excluded(q, b)); self.assertTrue(X.excluded(q, b, (1e9, -1e9)))
        inside = (F(-1, 16), F(1, 16), F(-1, 16), F(1, 16))
        for p in ((0, 0), (1e9, 1e9), (-0.01, 0.02)): self.assertFalse(X.excluded(q, inside, p))

    def test_equality_is_no_exclusion(self):
        zero = problem([[(F(0), F(0))] * 2] * 2, '1/2'); b = (F(-3, 10), F(3, 10), F(-4, 10), F(4, 10))       # half diagonal = eps, every vector certifies
        self.assertIsNotNone(X.leaf(*X.local(zero, b), zero.eps, [(F(1), F(0)), (F(0), F(0))])); self.assertFalse(X.excluded(zero, b))
        for a in ([[1]], [[1, 0], [0, 5]], [[5, 0], [0, 1]]):                          # 1 + 2^2 + 2^2 = 3^2: phi(0) = eps^2, a zero pivot
            q = problem([[(F(x), F(0)) for x in r] for r in a], 3); l, hx, hy = X.local(q, (F(-2), F(2), F(-2), F(2))); self.assertFalse(X.cut_off(l, F(1), F(0), F(0))); self.assertTrue(X.cut_off(l, F(99, 100), F(0), F(0)))

    def test_exclusion_tries_every_grid(self):
        q = problem([[(F(0), F(0))]]); b = (F(0), F(1, 2), F(0), F(1, 2))
        for k in range(len(X.GRID)):
            n = iter(range(9))
            with mock.patch.object(X, 'cut_off', lambda *a: next(n) == k): self.assertTrue(X.excluded(q, b))
        with mock.patch.object(X, 'cut_off', lambda *a: False): self.assertFalse(X.excluded(q, b))

    def test_float_image_against_complex_numbers(self):
        g = random.Random(10); c = lambda z: complex(float(z[0]), float(z[1]))
        for _ in range(20):
            q = problem(rnd(g, 3)); l, hx, hy = X.local(q, box(g)); f = X.Problem(l, hx, hy, q.eps); b = [[c(z) for z in r] for r in l]; px, py = g.uniform(-1, 1), g.uniform(-1, 1); R3 = range(3)
            h = [[sum(b[k][i].conjugate() * b[k][j] for k in R3) - px * (b[i][j] + b[j][i].conjugate()) - py * (b[i][j] - b[j][i].conjugate()) / 1j for j in R3] for i in R3]
            w, e = f.lowest(px, py)
            for t, v in zip(w, e): u = [complex(*z) for z in zip(*v)]; self.assertTrue(all(abs(sum(h[i][j] * u[j] for j in R3) - t * u[i]) < 1e-9 for i in R3))
            x, y = ([[g.uniform(-1, 1) for _ in R3] for _ in (0, 1)] for _ in (0, 1)); s, t = g.uniform(-1, 1), complex(g.uniform(-1, 1), g.uniform(-1, 1)); m = X.mix(x, y, t.real, t.imag, s)
            for i in R3: self.assertAlmostEqual(complex(m[0][i], m[1][i]), s * complex(x[0][i], x[1][i]) + t * complex(y[0][i], y[1][i]))
            v = [(F(g.randint(1, 4)), F(g.randint(-4, 4))) for _ in R3]; nn = sum(a * a + d * d for a, d in v); self.assertAlmostEqual(f.worst(([float(a) for a, _ in v], [float(d) for _, d in v])), float(X.excess(l, hx, hy, q.eps, v) / nn + q.eps ** 2), places=8)

    def test_eigen(self):
        g = random.Random(5)
        for n in range(1, 9):
            m = [[complex(g.uniform(-2, 2), g.uniform(-2, 2)) for _ in range(n)] for _ in range(n)]; h = [[(m[i][j] + m[j][i].conjugate()) / 2 for j in range(n)] for i in range(n)]
            w, e = X.eigen([[z.real for z in r] for r in h], [[z.imag for z in r] for r in h]); self.assertEqual(w, sorted(w)); u = [[complex(a, b) for a, b in zip(*v)] for v in e]
            for i in range(n):
                self.assertTrue(all(abs(sum(h[r][c] * u[i][c] for c in range(n)) - w[i] * u[i][r]) < 1e-12 for r in range(n)))
                for j in range(n): self.assertAlmostEqual(abs(sum(x.conjugate() * y for x, y in zip(u[i], u[j]))), float(i == j), places=12)

    def test_next_point_maximizes(self):
        g = random.Random(6)
        for _ in range(40):
            cuts = [(g.uniform(0, 3), g.uniform(-2, 2), g.uniform(-2, 2)) for _ in range(g.randint(1, 6))]; top, px, py = X.next_point(cuts, 0.5, 0.25); f = lambda x, y: min(a - 2 * x * p - 2 * y * q for a, p, q in cuts)
            self.assertTrue(abs(px) <= 0.5 + 1e-9 and abs(py) <= 0.25 + 1e-9); self.assertAlmostEqual(f(px, py), top)
            self.assertTrue(all(f(-0.5 + i / 20, -0.25 + j / 40) <= top + 1e-9 for i in range(21) for j in range(21)))

    def test_cells_of_the_last_stage(self):
        x = json.loads((ROOT / 'A17g2g_CEILING.json').read_text()); h = json.loads((ROOT / 'A17g2g_HELDOUT.json').read_text()); claims = {(r['model'], tuple(r['domain'])): r['claim'] for r in h['rows']}; n = {}
        for c in x['cells']:
            q = parse(claims[c['model'], tuple(c['domain'])]); b = tuple(map(F, c['box'])); t = {}; w = X.propose(q, b, t); k = c['oracle'].startswith('INSIDE'), t['result']; n[k] = n.get(k, 0) + 1
            if w is not None: self.assertEqual(CV.check_leaf(q, b, w), 'INSIDE'); self.assertTrue(k[0])
        self.assertEqual({k: v for k, v in n.items() if k[0]}, {(True, 'EIGENVECTOR'): 11, (True, 'MIXTURE'): 11, (True, 'POLISHED'): 4}); self.assertEqual(sum(n.values()), len(x['cells']))

    def test_one_of_two_answers_and_both_agree_with_the_ceiling(self):
        g = random.Random(7); n = {}
        for i in range(150):
            q = problem(rnd(g, g.choice((3, 4)), 3), 1); b = box(g, (2, 4)); t = {}; w = X.propose(q, b, t); n[t['result']] = n.get(t['result'], 0) + 1
            if w is not None: self.assertEqual(CV.check_leaf(q, b, w), 'INSIDE'); self.assertFalse(X.excluded(q, b, t['point'])); self.assertFalse(X.excluded(q, b))
            else: self.assertEqual(t['result'], 'EXCLUDED'); self.assertTrue(X.excluded(q, b, t['point']))
            if i < 12:
                c = dict(schema='cg-a3-claim-v1', matrix=[[[str(x), str(y)] for x, y in r] for r in q.a], epsilon='1', domain=['-4', '4', '-4', '4'], depth=6, budget=64, target_unknown='1/3'); self.assertEqual(C.decide(c, b)[0], 'VECTOR' if w is not None else 'NONE')
        self.assertTrue(n['EXCLUDED'] > 20 and sum(n.values()) - n['EXCLUDED'] > 20, n)

    def test_half_diagonal_above_epsilon_has_no_vector(self):
        g = random.Random(8); q = problem([[(F(0), F(0))] * 3] * 3, '1/2')                        # A = 0: every vector is an eigenvector
        t = {}; self.assertIsNone(X.propose(q, (F(-3, 10), F(3, 10), F(-41, 100), F(41, 100)), t)); self.assertEqual((t['result'], t['eigenproblems']), ('TOO_LARGE', 0)); self.assertTrue(X.excluded(q, (F(-3, 10), F(3, 10), F(-41, 100), F(41, 100))))
        t = {}; self.assertIsNotNone(X.propose(q, (F(-3, 10), F(3, 10), F(-4, 10), F(4, 10)), t)); self.assertEqual(t['result'], 'EIGENVECTOR')   # equality
        for _ in range(50):
            p = problem(rnd(g, 2, 1), '1/2'); v = [(F(g.randint(-3, 3)), F(g.randint(-3, 3))) for _ in range(2)]; self.assertIsNone(X.leaf(*X.local(p, (F(0), F(1), F(0), F(1, 8))), p.eps, v))

    def test_extreme_scales_do_not_raise(self):
        for e in ('1/' + '9' * 40, '9' * 40):
            for a in ('0', '1/' + '9' * 40, '9' * 40):
                q = problem([[(F(a), F(0)), (F(1), F(0))], [(F(0), F(0)), (F(a), F(0))]], e); w = q.eps / 2; b = (F(a) - w, F(a) + w, -w, w); r = X.propose(q, b)
                if r is not None: self.assertEqual(CV.check_leaf(q, b, r), 'INSIDE')
        self.assertIsNone(X.propose(problem([[(F('1' + '0' * 46), F(0))]], '1'), (F(0), F(1, 2), F(0), F(1, 2))))

    def test_dimension_one_and_two(self):
        q = problem([[(F(1), F(0))]], 1); self.assertIsNotNone(X.propose(q, (F(1, 2), F(3, 2), F(0), F(1, 2)))); self.assertIsNone(X.propose(q, (F(3), F(4), F(0), F(1, 2))))
        g = random.Random(9)
        for _ in range(150):                                                         # a gap is allowed for n = 2, two contradicting answers are not
            q = problem(rnd(g, 2, 3), 1); b = box(g, (2, 4)); t = {}; w = X.propose(q, b, t); self.assertFalse(w is not None and X.excluded(q, b, t['point']))
            if w is not None: self.assertEqual(CV.check_leaf(q, b, w), 'INSIDE')

    def test_only_plain_float_operations(self):
        text = (ROOT / 'a17g2h_vector.py').read_text().split('# ---- floating point')[1]
        for bad in ('hypot', 'fsum', 'sum(', '**', 'complex', 'cos', 'sin', 'exp(', 'log('): self.assertNotIn(bad, text)


class Search(unittest.TestCase):
    def claims(self): return [ROWS[k]['claim'] for k in ('dense-3-narrow', 'frank-3-shifted', 'lesp-2-wide', 'perturbed_jordan-4-narrow')]

    def test_without_vectors_it_is_the_delivered_search(self):
        house = dict(next(x['claim'] for x in families.suite() if x['id'] == 'householder-3'), domain=['-2', '0', '-1', '1'], depth=6, budget=64)      # has a basis
        self.assertIsNotNone(a8_basis.propose(parse(house))); small = [dict(self.claims()[0], budget=5), dict(self.claims()[0], depth=2)]
        for o in self.claims() + [house] + small:
            a, t = A9.generate(o, 33); b, u = S.generate(o, 33, vectors=False); self.assertEqual(canonical(a), canonical(b)); self.assertEqual(t['epoch_probes_reported'], u['epoch_probes_reported'])
            self.assertEqual(canonical(A9.generate(o, 21, a)[0]), canonical(S.generate(o, 21, a, vectors=False)[0]))

    def test_upgrade_is_a_verified_refinement(self):
        added = 0
        for o in self.claims():
            a, _ = A9.generate(o, 65); keep = copy.deepcopy(a); u, t = S.upgrade(o, a); self.assertEqual(a, keep); added += t['added']
            if t['added'] == 0: self.assertIs(u, a); continue
            for f in (V, I): self.assertEqual(f.verify(o, u, a)['transition'], 'VERIFIED_REFINEMENT')
            self.assertEqual([x['path'] for x in a['leaves']], [x['path'] for x in u['leaves']]); self.assertEqual(sum(x != y for x, y in zip(a['leaves'], u['leaves'])), t['added'])
            self.assertEqual(a['interval'][1], u['interval'][1]); self.assertLess(F(a['interval'][0]), F(u['interval'][0])); self.assertIs(S.upgrade(o, u)[0], u)
            c, _ = A9.generate(o, 33, u); self.assertEqual(V.verify(o, c, u)['transition'], 'VERIFIED_REFINEMENT')   # the delivered search goes on from it
        self.assertGreater(added, 0)

    def test_search_extends_every_tag(self):
        o = self.claims()[0]; q = parse(o); g, t = S.generate(o, 65); self.assertEqual(V.verify(o, g)['optimization'], 'NOT_PROVEN_OPTIMAL'); I.verify(o, g, None); new = 0
        for x in g['leaves']:
            b = V.box_for(q, x['path']); p = G.classify(q, b)
            if p['tag'] != 'UNKNOWN': self.assertEqual(p, x['proof'])
            else: self.assertNotEqual(x['proof']['tag'], 'OUTSIDE'); new += x['proof']['method'] == 'VECTOR'
        self.assertGreater(new, 0); self.assertEqual(sum(t['vectors']['results'].values()), t['vectors']['offered'])

    def test_continue_offers_the_leaves_of_the_parent(self):
        o = self.claims()[0]; a, _ = A9.generate(o, 65); c, _ = S.generate(o, 1, a); u, _ = S.upgrade(o, a); self.assertEqual(c['leaves'], u['leaves']); self.assertEqual(V.verify(o, c, a)['transition'], 'VERIFIED_REFINEMENT')

    def test_exclusions_account_for_every_unknown_leaf(self):
        o = self.claims()[0]; a, _ = A9.generate(o, 65); u, t = S.upgrade(o, a); x, y = S.exclusions(o, a), S.exclusions(o, u); self.assertEqual(len(x['missed']), t['added']); self.assertEqual((y['missed'], y['open']), ([], []))
        self.assertEqual(y['unknown'], y['excluded']); self.assertEqual(x['unknown'] - y['unknown'], t['added'])
        with mock.patch.object(X, 'excluded', lambda *a: False): self.assertEqual(len(S.exclusions(o, u)['open']), y['unknown'])

    def test_same_certificate_on_every_host(self):
        r = ROWS['dense-4-wide']; self.assertEqual(S.generate(r['claim'], r['work'])[0], r['runs']['search']['certificate']); self.assertEqual(S.upgrade(r['claim'], r['runs']['delivered']['certificate'])[0], r['runs']['upgrade']['certificate'])


class Run(unittest.TestCase):
    o = ROWS['dense-3-narrow']['claim']

    def test_roles_and_stored_calls(self):
        s = ROWS['dense-3-narrow']; old = None
        for m in R.MODES:
            z = R.run(self.o, {'delivered': 'delivered', 'search': 'search', 'upgrade': 'upgrade'}[m], s['work'], s['runs']['delivered']['certificate'] if m == 'upgrade' else None, **T.LIMITS); self.assertEqual(z['certificate'], s['runs'][m]['certificate'])
            for k, v in s['runs'][m]['calls'].items(): self.assertLess(abs(z['roles'][k]['arithmetic']['method_calls'] / v - 1), 1e-3)      # the hash seed moves the count a little
            if m != 'delivered': self.assertEqual(z['telemetry']['classifier'], S.CLASSIFIER)

    def test_limits_name_the_role(self):
        with self.assertRaisesRegex(Invalid, r'^GENERATE:WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT'): R.run(self.o, work=33, ops=1000)
        with self.assertRaisesRegex(Invalid, r'^GENERATE:WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_BIT_BOUND|^GENERATE:WORKER_ERROR:2:ArithmeticLimit: RATIONAL_RESULT_BITS'): R.run(self.o, work=33, bits=64)
        for k in (dict(mode='other'), dict(mode='upgrade')):
            with self.assertRaisesRegex(Invalid, 'RUN_'): R.run(self.o, **k)
        with self.assertRaises(Invalid): R.run(self.o, unknown=1)

    def test_nothing_unverified_is_returned(self):
        real = R.propose
        def forged(*a):
            z, m = real(*a); c = z['certificate']; x = next(x for x in c['leaves'] if x['proof']['tag'] == 'UNKNOWN'); x['proof'] = dict(tag='INSIDE', method='VECTOR', witness=[['1', '0'], ['0', '0'], ['0', '0']]); q = parse(self.o)
            lo = sum(area(V.box_for(q, y['path'])) for y in c['leaves'] if y['proof']['tag'] == 'INSIDE'); un = sum(area(V.box_for(q, y['path'])) for y in c['leaves'] if y['proof']['tag'] == 'UNKNOWN'); c['interval'] = [str(lo), str(lo + un)]; c['digest'] = V.identity(c); return z, m
        with mock.patch.object(R, 'propose', forged), self.assertRaisesRegex(Invalid, '^VERIFY:WORKER_ERROR:2'): R.run(self.o, work=33)

    def test_generate_role_is_bounded_and_measured(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'c'; f.write_bytes(canonical(self.o)); r = R.J.reservation(9, 5, 30, 2_000_000, 8192, 256); now = R.time.monotonic
            with self.assertRaisesRegex(Invalid, '^DEADLINE$'): R.propose('search', f, '-', 9, now() - 1, r)
            with self.assertRaisesRegex(Invalid, '^WORKER_TIMEOUT$'): R.propose('search', f, '-', 9, now() + 0.01, r)
            z, m = R.propose('search', f, '-', 9, now() + 30, r); self.assertTrue(0 < m['child_cpu_us'] <= 5_000_000 and 0 < m['worker_wall_us'] < 30_000_000); self.assertLessEqual(z['telemetry']['epoch_probes_reported'], 9)
            real = R.load
            for k, v in (('limit', 1), ('bit_bound_limit', 1)):
                def other(*a): x = real(*a); x['arithmetic'][k] = v; return x
                with mock.patch.object(R, 'load', other), self.assertRaisesRegex(Invalid, 'METER_PROFILE'): R.propose('search', f, '-', 9, now() + 30, r)
            with self.assertRaisesRegex(Invalid, 'WORKER_ERROR:2:ValueError: MODE'): R.propose('other', f, '-', 9, now() + 30, r)

    def cli(self, *a):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err): code = R.main([str(x) for x in a])
        return code, out.getvalue(), err.getvalue()

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); claim = d / 'claim.json'; claim.write_bytes(canonical(self.o)); base = d / 'base.json'; base.write_bytes(canonical(A9.generate(self.o, 65)[0]))
            code, out, err = self.cli(claim, '--out', d / 'a.json', '--work', 65); self.assertEqual((code, err), (0, '')); z = json.loads(out); c = json.loads((d / 'a.json').read_bytes()); self.assertEqual((z['status'], z['digest'], z['release']), ('VERIFIED_BY_BOTH', c['digest'], 'HOLD')); V.verify(self.o, c)
            before = (d / 'a.json').read_bytes(); code, out, err = self.cli(claim, '--out', d / 'a.json'); self.assertEqual((code, out, json.loads(err)['reason']), (2, '', 'OUTPUT_EXISTS')); self.assertEqual((d / 'a.json').read_bytes(), before)
            for flag, name in (('--upgrade', 'b.json'), ('--continue', 'c.json')):
                code, out, err = self.cli(claim, '--out', d / name, flag, base, '--work', 9); self.assertEqual((code, err), (0, '')); c = json.loads((d / name).read_bytes()); self.assertEqual(V.verify(self.o, c, json.loads(base.read_bytes()))['transition'], 'VERIFIED_REFINEMENT')
            code, out, err = self.cli(claim, '--out', d / 'e.json', '--ops', 1000); self.assertEqual((code, out), (2, '')); self.assertFalse((d / 'e.json').exists())
            u = d / 'u.json'; u.write_bytes((d / 'b.json').read_bytes()); code, out, err = self.cli(claim, '--out', d / 'f.json', '--upgrade', u); self.assertEqual(code, 0); self.assertEqual((d / 'f.json').read_bytes(), u.read_bytes())
            self.assertEqual(sorted(x.name for x in d.iterdir()), ['a.json', 'b.json', 'base.json', 'c.json', 'claim.json', 'f.json', 'u.json'])
            with self.assertRaises(FileExistsError): R.publish(d / 'a.json', b'x')
            self.assertEqual((d / 'a.json').read_bytes(), before); self.assertEqual(len(list(d.iterdir())), 7)


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [r for r in EXPLORED if r['schema'] == T.ROW and r['n'] <= 3]; p = [x for x in T.plan('exploration') if x['n'] <= 3]; cls.plan = p
        with mock.patch.object(T, 'plan', lambda part: p): cls.base = T.evaluate(copy.deepcopy(cls.rows), 'exploration')

    def facts(self): return {x['label']: copy.deepcopy(x) for x in self.base['facts']}
    def judge(self, f): return T.judge(f, [T.label(x) for x in self.plan], {T.label(x): x['n'] for x in self.plan})

    def test_stored_exploration(self):
        self.assertEqual(sorted(ROWS), sorted(T.label(x) for x in T.plan('exploration'))); self.assertEqual(self.base['counted'], 24); self.assertEqual((self.base['missing'], self.base['outside']), ([], []))
        self.assertEqual(self.base['hypotheses'], dict.fromkeys(('H1', 'H2', 'H3', 'H4', 'H5', 'H6'), 'NOT_FALSIFIED')); self.assertEqual({h['id'] for h in T.HYPOTHESES}, set(self.base['hypotheses']))
        t = self.base['total']; self.assertEqual(t['claims'], 24); self.assertEqual(t['wider'], dict(upgrade=0, search=0)); self.assertLess(F(t['width']['search']), F(t['width']['delivered'])); self.assertEqual(sum(x['claims'] for x in self.base['by']['frame'].values()), 24)

    def test_missing_evidence_never_helps(self):
        for k, x in self.facts().items():
            f = self.facts(); del f[k]; v = self.judge(f); self.assertEqual({v[h] for h in ('H1', 'H2', 'H3', 'H4', 'H6')}, {'INCONCLUSIVE'}); self.assertEqual(v['H5'], 'INCONCLUSIVE' if '-3-' in k else 'NOT_FALSIFIED')
        self.assertEqual(set(self.judge({}).values()), {'INCONCLUSIVE'}); self.assertEqual(set(T.judge({}, [], {}).values()), {'INCONCLUSIVE'})
        f = self.facts(); f['dense-3-wide']['runs']['upgrade'] = dict(read=False, reason='GENERATE:X'); v = self.judge(f); self.assertEqual([v[h] for h in ('H1', 'H2', 'H3', 'H4', 'H5', 'H6')], ['INCONCLUSIVE'] * 2 + ['NOT_FALSIFIED'] * 4)
        f = self.facts(); f['dense-3-wide']['runs']['search'] = dict(read=False, reason='GENERATE:X'); del f['dense-3-wide']['exclusions']; v = self.judge(f); self.assertEqual([v[h] for h in ('H1', 'H2', 'H3', 'H4', 'H5', 'H6')], ['INCONCLUSIVE', 'NOT_FALSIFIED'] + ['INCONCLUSIVE'] * 4)

    def test_one_counterexample_decides(self):
        def change(h, f):
            x = self.facts(); del x['frank-3-wide']; f(x['dense-3-wide']); v = self.judge(x); self.assertEqual(v[h], 'FALSIFIED'); self.assertEqual({v[k] for k in v if k not in (h, 'H3' if h == 'H4' else h)}, {'INCONCLUSIVE'})
        change('H1', lambda x: x.update(rejected=['search'])); change('H1', lambda x: x.update(conflicts=1)); change('H2', lambda x: x.update(upgrade_kept=False))
        change('H3', lambda x: x['runs']['search'].update(width='1000')); change('H5', lambda x: x['exclusions'].update(open=['0'])); change('H5', lambda x: x['exclusions'].update(missed=['0']))
        f = self.facts(); f['dense-2-wide']['exclusions'].update(open=['0']); self.assertEqual(self.judge(f)['H5'], 'NOT_FALSIFIED')        # n = 2 is not claimed

    def test_totals_at_the_threshold(self):
        f = self.facts()
        for x in f.values(): x['runs']['delivered'].update(width='10'); x['runs']['search'].update(width='9'); x['runs']['delivered']['calls']['generate'] = 100; x['runs']['search']['calls']['generate'] = 105
        v = self.judge(f); self.assertEqual((v['H4'], v['H6']), ('NOT_FALSIFIED', 'NOT_FALSIFIED')); x = f['dense-3-wide']['runs']['search']; x['width'] = '91/10'; x['calls']['generate'] = 106; v = self.judge(f); self.assertEqual((v['H3'], v['H4'], v['H6']), ('NOT_FALSIFIED', 'FALSIFIED', 'FALSIFIED'))

    def one(self, change, label='dense-3-narrow'): r = copy.deepcopy(ROWS[label]); change(r); return T.inspect(r)

    def test_rows_are_read_from_certificates(self):
        def bad(r): r['runs']['search']['certificate']['interval'][0] = '3'
        x = self.one(bad); self.assertEqual(x['rejected'], ['search']); self.assertFalse(x['runs']['search']['read']); self.assertNotIn('exclusions', x)
        def lowered(r):
            c = r['runs']['upgrade']['certificate'] = r['runs']['search']['certificate']
        self.assertFalse(self.one(lowered)['upgrade_kept'])
        def failed(r, reason): r['runs']['search'] = dict(status='FAILED', reason=reason, wall_us=1)
        for reason, n in (('VERIFY:WORKER_ERROR:2:Invalid: INTERVAL', 1), ('INDEPENDENT:WORKER_ERROR:2:Invalid: X', 1), ('VERIFY:WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT', 0), ('VERIFY:WORKER_TIMEOUT', 0), ('VERIFY:WORKER_ERROR:-9:', 0), ('GENERATE:WORKER_ERROR:2:Invalid: CERT_SIZE', 0)):
            x = self.one(lambda r: failed(r, reason)); self.assertEqual((len(x['rejected']), x['runs']['search']['read']), (n, False), reason)

    def test_upgrade_of_another_certificate_is_rejected(self):
        row = next(r for r in T.load_rows([ROOT / 'A17g2h_EXPLORATION.jsonl'])[1] if r['runs']['upgrade']['certificate']['parent'] is not None); self.assertEqual(T.inspect(row)['rejected'], [])
        other = {**row, 'runs': {**row['runs'], 'delivered': row['runs']['search']}}; self.assertEqual(T.inspect(other)['rejected'], ['upgrade'])

    def test_upgrade_kept_needs_every_part(self):
        a = ROWS['dense-3-narrow']['runs']['delivered']['certificate']
        for f in (lambda c: c['leaves'].pop(), lambda c: next(x for x in c['leaves'] if x['proof']['tag'] == 'INSIDE').update(proof=dict(tag='INSIDE', method='other')), lambda c: c['interval'].__setitem__(1, '9'), lambda c: c['interval'].__setitem__(0, '0')):
            def change(r): c = r['runs']['upgrade']['certificate'] = copy.deepcopy(a); f(c)
            real = V.verify
            with mock.patch.object(V, 'verify', lambda o, c, old=None: real(o, c, old) if c == a or 'DIAG' in str(c['parent']) else dict(interval=['0', '1'])), mock.patch.object(I, 'verify', lambda o, c, old: real(o, c, None) if c == a else dict(interval=['0', '1'])), mock.patch.object(S, 'exclusions', lambda *x: {}): x = self.one(change)
            self.assertIs(x['upgrade_kept'], False)
        self.assertIs(self.one(lambda r: None)['upgrade_kept'], True); x = self.one(lambda r: r['runs'].update(delivered=dict(status='FAILED', reason='GENERATE:X'))); self.assertNotIn('upgrade_kept', x)
        with mock.patch.object(I, 'verify', lambda *a: dict(interval=['0', '1'])): self.assertEqual(self.one(lambda r: None)['rejected'], list(T.MODES))

    def test_a_failed_first_run_is_a_row(self):
        x = T.plan('exploration')[0]
        with mock.patch.object(T, 'LIMITS', {**T.LIMITS, 'ops': 100}): r = T.measure(x)
        self.assertEqual([r['runs'][m]['status'] for m in T.MODES], ['FAILED'] * 3); self.assertEqual(r['runs']['upgrade']['reason'], 'NO_CERTIFICATE_TO_UPGRADE'); self.assertTrue(r['runs']['search']['reason'].startswith('GENERATE:') and 0 < r['runs']['search']['wall_us'] < 60_000_000); self.assertEqual(T.inspect(r)['rejected'], [])

    def test_totals(self):
        run = lambda w, c: dict(read=True, width=w, bytes=2, calls=dict(generate=c, verify=2, independent=3), cpu_us=dict(generate=5)); e = dict(unknown=4, excluded=2, open=['0'], missed=['1'])
        f = [dict(runs=dict(delivered=run('4', 10), upgrade=run('3', T.LEDGER_LIMIT), search=run('2', T.LEDGER_LIMIT + 1)), exclusions=e), dict(runs=dict(delivered=run('4', 1), upgrade=run('4', 1), search=run('5', 1)), exclusions=e), dict(runs=dict(delivered=run('4', 1), upgrade=dict(read=False), search=run('5', 1)), exclusions=e)]
        t = T.totals(f); self.assertEqual((t['claims'], t['width'], t['reduction']), (2, dict(delivered='8', upgrade='7', search='7'), dict(upgrade=0.125, search=0.125))); self.assertEqual((t['narrower'], t['wider']), (dict(upgrade=1, search=1), dict(upgrade=0, search=1)))
        self.assertEqual((t['above_ledger_limit'], t['exclusions'], t['generate_calls']['delivered'], t['bytes']['search'], t['independent_calls']['search']), (dict(delivered=0, upgrade=0, search=1), dict(unknown=8, excluded=4, open=2, missed=2), 11, 4, 6)); self.assertIsNone(T.totals([])['reduction']['search'])

    def test_registration_is_the_running_code(self): self.assertEqual(T.registered(ROOT / 'A17g2h_PREREGISTRATION.json'), sha((ROOT / 'A17g2h_PREREGISTRATION.json').read_bytes()))

    def test_arguments(self):
        for a, e in ((['--part', 'preregister'], 'STUDY_EXPLORATION'), (['--part', 'evaluate'], 'STUDY_ROWS'), (['--part', 'exploration', '--shard', '3/2'], 'STUDY_SHARD')):
            with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(Invalid, e): T.main(a + ['--out', d + '/x'])

    def test_conflicts_need_shared_area(self):
        self.assertTrue(T.meets((0, 2, 0, 2), (1, 3, 1, 3))); self.assertFalse(T.meets((0, 1, 0, 1), (1, 2, 0, 1))); self.assertFalse(T.meets((0, 1, 0, 1), (0, 1, 1, 2))); self.assertFalse(T.meets((1, 2, 0, 1), (0, 1, 0, 1))); self.assertFalse(T.meets((0, 1, 1, 2), (0, 1, 0, 1)))
        real = T.cells
        with mock.patch.object(T, 'cells', lambda q, c: [(b, 'OUTSIDE' if c['leaves'][0]['proof'].get('method') == 'x' else t) for b, t in real(q, c)]): self.assertEqual(self.one(lambda r: None)['conflicts'], 0)
        flip = iter(('INSIDE', 'OUTSIDE', 'UNKNOWN'))
        with mock.patch.object(T, 'cells', lambda q, c: [(q.domain, next(flip))]): self.assertEqual(self.one(lambda r: None)['conflicts'], 1)

    def test_rows_outside_the_design_count_for_nothing(self):
        r = copy.deepcopy(self.rows[:3]); p = self.plan
        with mock.patch.object(T, 'plan', lambda part: p):
            twice = T.evaluate(r + r[:1] * 2, 'exploration'); self.assertEqual((twice['counted'], len(twice['outside'])), (2, 3)); self.assertIn(r[0]['label'], twice['missing'])
            for k, v in (('label', 'x'), ('work', 1), ('schema', 'x'), ('claim', r[1]['claim'])): x = copy.deepcopy(r); x[0][k] = v; y = T.evaluate(x, 'exploration'); self.assertEqual((y['counted'], len(y['outside'])), (2, 1), k)

    def test_files_are_bound_and_complete(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); f = d / 'r.jsonl'; head = dict(schema=T.HEADER, code_sha256=T.code()); f.write_bytes(canonical(head) + b'\n' + canonical(dict(a=1)) + b'\n'); self.assertEqual(T.load_rows([f]), ([head], [dict(a=1)]))
            f.write_bytes(f.read_bytes() * 2); self.assertEqual(T.load_rows([f]), ([head] * 2, [dict(a=1)] * 2)); f.write_bytes(f.read_bytes() + canonical({**head, 'code_sha256': {}}) + b'\n'); self.assertRaisesRegex(Invalid, 'STUDY_HEADER', T.load_rows, [f])
            f.write_bytes(f.read_bytes() + b'{"a"'); self.assertRaisesRegex(Invalid, 'STUDY_TORN_FILE', T.load_rows, [f]); f.write_bytes(canonical({**head, 'code_sha256': {}}) + b'\n'); self.assertRaisesRegex(Invalid, 'STUDY_HEADER', T.load_rows, [f])
            # a crash in the second claim keeps the first
            real = T.measure; calls = []
            def crash(x):
                calls.append(x)
                if len(calls) == 2: raise RuntimeError('host')
                return dict(schema=T.ROW, label=T.label(x), runs={m: dict(status='FAILED', reason='X') for m in T.MODES})
            with mock.patch.object(T, 'measure', crash), redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError): T.main(['--part', 'exploration', '--shard', '2/3', '--out', str(d / 'x.jsonl')])
            heads, rows = T.load_rows([d / 'x.jsonl']); self.assertEqual([r['label'] for r in rows], [T.label(T.plan('exploration')[1])]); self.assertEqual(heads[0]['shard'], '2/3')
            with self.assertRaises(FileExistsError): T.main(['--part', 'exploration', '--out', str(d / 'x.jsonl')])
            reg = d / 'reg.json'; T.main(['--part', 'preregister', '--rows', str(d / 'x.jsonl'), '--out', str(reg)]); self.assertEqual(T.registered(reg), sha(reg.read_bytes())); r = json.loads(reg.read_text())
            for k in ('design', 'design_sha256', 'code_sha256'): reg.write_text(json.dumps({**r, k: {}})); self.assertRaisesRegex(Invalid, 'STUDY_REGISTRATION', T.registered, reg)
            with self.assertRaisesRegex(Invalid, 'STUDY_REGISTRATION'): T.main(['--part', 'heldout', '--out', str(d / 'h.jsonl')])
            self.assertFalse((d / 'h.jsonl').exists())

    def test_heldout_models(self):
        p = T.plan('heldout'); self.assertEqual((len(p), len({T.label(x) for x in p})), (96, 96)); self.assertFalse(set(T.HELDOUT['families']) & set(D.FAMILIES)); self.assertEqual(len({canonical(x['claim']['matrix']) for x in p}), 32)
        for x in p: q = parse(x['claim']); self.assertEqual(q.n, x['n']); self.assertLessEqual(D.gershgorin_radius(q.a), 2)
        for n in T.HELDOUT['sizes']:
            a = T.raw('circulant', n); mul = lambda s, t: [[(sum(s[i][k][0] * t[k][j][0] - s[i][k][1] * t[k][j][1] for k in range(n)), sum(s[i][k][0] * t[k][j][1] + s[i][k][1] * t[k][j][0] for k in range(n))) for j in range(n)] for i in range(n)]; h = [[(a[j][i][0], -a[j][i][1]) for j in range(n)] for i in range(n)]; self.assertEqual(mul(a, h), mul(h, a))
        self.assertEqual(T.raw('clement', 3), [[(0, 0), (1, 0), (0, 0)], [(2, 0), (0, 0), (2, 0)], [(0, 0), (1, 0), (0, 0)]]); self.assertEqual(T.raw('parter', 2), [[(2, 0), (-2, 0)], [(F(2, 3), 0), (2, 0)]]); self.assertRaisesRegex(Invalid, 'STUDY_FAMILY', T.raw, 'x', 2)
        self.assertEqual(T.raw('bullhead', 4)[3], [(F(7, 10), 0), (1, 0), (0, 0), (0, 0)]); self.assertEqual(T.raw('bullhead', 4)[0][1], (0, 2)); self.assertEqual(T.raw('limacon', 3)[0], [(0, 0), (1, 0), (1, 0)]); self.assertEqual(T.raw('triw', 3)[1], [(0, 0), (1, 0), (-1, 0)]); self.assertEqual(T.raw('convdiff', 2), [[(2, 0), (F(-1, 4), 0)], [(F(-7, 4), 0), (2, 0)]])


class Heldout(unittest.TestCase):
    """The stored result follows from the stored rows. Small dimensions are verified again in full here."""
    @classmethod
    def setUpClass(cls):
        cls.file = ROOT / 'A17g2h_HELDOUT.jsonl'; cls.heads, cls.rows = T.load_rows([cls.file]); cls.stored = json.loads((ROOT / 'A17g2h_EVALUATION.json').read_text()); cls.facts = {x['label']: x for x in cls.stored['facts']}

    def test_bound_to_the_registration(self):
        r = json.loads((ROOT / 'A17g2h_PREREGISTRATION.json').read_text()); self.assertEqual(self.stored['files'], [dict(file=self.file.name, sha256=sha(self.file.read_bytes()))]); self.assertEqual(self.stored['headers'], self.heads); self.assertEqual(r['exploration'], [dict(file='A17g2h_EXPLORATION.jsonl', sha256=sha((ROOT / 'A17g2h_EXPLORATION.jsonl').read_bytes()))])
        self.assertEqual(sorted(h['shard'] for h in self.heads), ['1/3', '2/3', '3/3'])
        for h in self.heads: self.assertEqual((h['part'], h['registration_sha256'], h['code_sha256']), ('heldout', sha((ROOT / 'A17g2h_PREREGISTRATION.json').read_bytes()), r['code_sha256'])); self.assertGreater(h['started_utc'], r['written_utc'])

    def test_verdicts_and_sums_follow_from_the_facts(self):
        p = T.plan('heldout'); names = [T.label(x) for x in p]; self.assertEqual(sorted(names), sorted(r['label'] for r in self.rows)); self.assertEqual(self.stored['hypotheses'], T.judge(self.facts, names, {T.label(x): x['n'] for x in p})); self.assertEqual(self.stored['total'], T.plain(T.totals(self.stored['facts'])))
        self.assertEqual((self.stored['counted'], self.stored['missing'], self.stored['outside']), (96, [], [])); self.assertEqual(set(self.stored['hypotheses'].values()), {'NOT_FALSIFIED'}); t = self.stored['total']
        self.assertEqual((t['width']['delivered'], t['width']['upgrade'], t['width']['search'], t['reduction']['search'], t['wider'], t['exclusions']), ('15257/32', '24569/64', '23301/64', 0.2364, dict(upgrade=0, search=0), dict(unknown=1669, excluded=1669, open=0, missed=0)))
        for g in ('frame', 'family', 'n'):
            for v, x in self.stored['by'][g].items(): self.assertEqual(x, T.plain(T.totals([self.facts[T.label(y)] for y in p if str(y[g]) == v])))

    def test_facts_follow_from_the_certificates(self):
        rows = [r for r in self.rows if r['n'] == 2 or (r['n'], r['frame']) == (3, 'narrow') or r['label'] == 'clement-5-narrow']; self.assertEqual(len(rows), 33)
        for r in rows: self.assertEqual(self.facts[r['label']], T.plain(T.inspect(r)), r['label'])
        for r in self.rows:                                                          # the others: interval and size as stored
            for m in T.MODES: c = r['runs'][m]['certificate']; f = self.facts[r['label']]['runs'][m]; self.assertEqual((c['interval'], len(c['leaves']), V.identity(c)), (f['interval'], f['leaves'], c['digest']))

    def test_one_registered_search_again(self):
        r = next(r for r in self.rows if r['label'] == 'dense2-3-narrow'); self.assertEqual(S.generate(r['claim'], r['work'])[0], r['runs']['search']['certificate']); self.assertEqual(A9.generate(r['claim'], r['work'])[0], r['runs']['delivered']['certificate'])


if __name__ == '__main__': unittest.main()
