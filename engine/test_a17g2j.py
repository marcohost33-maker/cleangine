import copy, io, itertools, json, random, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction as F
from pathlib import Path
from unittest import mock
import a14_checker as I, a17g2h_search as S, a17g2h_study as T, a17g2h_vector as X, a17g2j_bound as B, a17g2j_plan as L, a17g2j_run as R, a17g2j_search as J, a17g2j_study as D, a17g2j_vector as W
import a9_partition as V, cg_generate as G
from cg_contract import Invalid, area, canonical, parse, sha

LCG = random.Random


def claim(a, eps='1', domain=('-2', '2', '-2', '2'), depth=6, budget=64):
    return dict(schema='cg-a3-claim-v1', matrix=[[[str(F(x)), str(F(y))] for x, y in r] for r in a], epsilon=str(eps), domain=[str(v) for v in domain], depth=depth, budget=budget, target_unknown='1/3')


def rnd(g, n, k=4, d=2): return [[(F(g.randint(-k, k), d), F(g.randint(-k, k), d)) for _ in range(n)] for _ in range(n)]
def small(family, n, frame='wide', **x): return dict(T.claim(family, n, frame), **x)
def width(c): return F(c['interval'][1]) - F(c['interval'][0])


def brute(k, depth, budget, decided):
    """Smallest open area by listing the fronts of ALL trees, no pruning, no reuse. {leaves: open area}."""
    d = depth - k[0] - k[2]
    if decided(k): return {1: 0}
    out = {1: 1 << d}
    if d:
        for x in (0, 1):
            l, r = (brute(c, depth, budget, decided) for c in L.children(k, x))
            for (n, u), (m, w) in itertools.product(l.items(), r.items()):
                if n + m <= budget: out[n + m] = min(out.get(n + m, u + w), u + w)
    return out


class Plan(unittest.TestCase):
    def test_keys_are_the_boxes_of_the_certificate(self):
        q = parse(claim(rnd(LCG(1), 2), domain=('-1/3', '2', '1/7', '5'))); g = LCG(2)
        for _ in range(60): p = ''.join(g.choice('0123') for _ in range(g.randint(0, 6))); self.assertEqual(L.box(q, L.key(p)), V.box_for(q, p))
        k = L.every(6); self.assertEqual((len(k), len(set(k))), (769, 769)); order = {x: i for i, x in enumerate(k)}
        self.assertTrue(all(order[c] < order[x] for x in k if x[0] + x[2] < 6 for a in (0, 1) for c in L.children(x, a)))

    def test_shadow_agrees_with_exact_points(self):
        g = LCG(3); seen = {1: 0, -1: 0}
        for _ in range(12):
            q = parse(claim(rnd(g, g.randint(1, 4)))); s = L.Shadow(q)
            for _ in range(40):
                p = g.randint(0, 128), g.randint(0, 128); z = s.place(*p); self.assertEqual(s.spot(*p), tuple(map(float, z))); r = s.sign(*p); outside = I.positive(I.gram(q, z, F(0)))
                if r: self.assertEqual(r > 0, outside); seen[r] += 1
                t = F(g.randint(0, 8), 16); e = I.positive(I.gram(q, z, t))
                if abs(float(t)) > 0: self.assertTrue(s.positive(*map(float, z), s.e2 + float(t) - 1e-6) if e else not s.positive(*map(float, z), s.e2 + float(t) + 1e-6))
        self.assertTrue(min(seen.values()) > 50, seen)

    def test_points_of_a_box(self):
        q = parse(claim(rnd(LCG(4), 1), depth=3)); s = L.Shadow(q)
        for k in L.every(3):
            x0, x1, y0, y1 = L.box(q, k); self.assertEqual([s.place(*p) for p in s.lattice(k)], [(x0 + (x1 - x0) * F(i, 2), y0 + (y1 - y0) * F(j, 2)) for i, j in L.ORDER])

    def test_nine_points(self): self.assertEqual((L.ORDER[0], len(L.ORDER), set(L.ORDER)), ((1, 1), 9, {(i, j) for i in range(3) for j in range(3)}))

    def test_outside_and_vector_against_the_exact_tests(self):
        g = LCG(13); n = {}
        for _ in range(10):
            q = parse(claim(rnd(g, g.randint(2, 3)), eps=g.choice(('1', '3')), domain=('-5', '3', '-2', '4'), depth=4)); s = L.Shadow(q)
            for k in g.sample(L.every(4), 25):
                b = L.box(q, k); x0, x1, y0, y1 = b; h = ((x1 - x0) ** 2 + (y1 - y0) ** 2) / 4; test = lambda q: all(G.schur(G.gram(q, c, h)) is None for c in itertools.product(b[:2], b[2:])) or G.bernstein_out(q, b)
                exact = test(q); self.assertEqual(s.outside(k), exact)
                l, hx, hy = X.local(q, b); no = lambda x: X.cut_off(l, q.eps ** 2 * x - hx * hx - hy * hy, F(0), F(0)); self.assertTrue(no(F(1000001, 10 ** 6)) <= (not s.vector(k)) <= no(F(1)))
                for c in (('out', exact), ('vector', no(F(1)))): n[c] = n.get(c, 0) + 1
        self.assertTrue(len(n) == 4 and min(n.values()) > 10, n); q = parse(claim([[(0, 0)]], eps='5', domain=('-3', '3', '-4', '4'))); self.assertTrue(L.Shadow(q).vector(L.ROOT))       # equality is a certificate

    def test_too_close_to_say(self):
        s = L.Shadow(parse(claim([[(0, 0)]]))); self.assertEqual([s.sign(*p) for p in ((96, 64), (97, 64), (95, 64))], [0, 1, -1])       # |z| = 1 = eps on the boundary

    def test_crossing_means_no_certificate(self):
        g = LCG(5); n = 0
        for _ in range(6):
            q = parse(claim(rnd(g, 2), depth=4)); s = L.Shadow(q)
            for k in L.every(4):
                if s.tag(k) == 'CROSSING': n += 1; self.assertEqual(J.classify(q, [], L.box(q, k), S.counters())['tag'], 'UNKNOWN')
        self.assertGreater(n, 100)

    def test_guess_is_optimistic(self):
        """The assumption of CG-F99 on whole maps: what the classifier decides, the shadow never calls undecided."""
        n = 0
        for f, m, k in (('frank', 3, 'narrow'), ('lesp', 2, 'wide'), ('dense', 4, 'wide'), ('perturbed_jordan', 3, 'wide')):
            o = small(f, m, k, depth=5); q = parse(o); bank = J.generate(o, 1)[0]['bank']; s = L.Shadow(q, bank); self.assertTrue(bank)
            for x in L.every(5):
                if s.tag(x) in ('CROSSING', 'OPEN'): self.assertEqual(J.classify(q, bank, L.box(q, x), S.counters())['tag'], 'UNKNOWN', (f, x)); n += 1
        self.assertGreater(n, 200)

    def test_bank_shadow(self):
        """A point where a vector fails is a point where it fails, by the definition of the certificate."""
        o = T.claim('perturbed_jordan', 3, 'wide'); q = parse(o); bank = J.generate(o, 1)[0]['bank']; s = L.Shadow(q, bank); g = LCG(12); n = {0: 0, 1: 0}
        for _ in range(60):
            p = g.randint(0, 128), g.randint(0, 128); z = s.place(*p); m = s.works(*p)
            for i, w in enumerate(bank):
                v = [I.csum(I.mul(I.cpair(c, 256), x) for c, x in zip(poly, I.powers(z, 9))) for poly in w['vector']]; u = w['basis']
                if u is not None: v = [I.csum(I.scale(v[j], F(u[r][j])) for j in range(3)) for r in range(3)]
                r = [I.csum([I.mul(z, v[a]), *(I.scale(I.mul(q.a[a][b], v[b]), -1) for b in range(3))]) for a in range(3)]; d = sum(map(I.norm, r)) - q.eps ** 2 * sum(map(I.norm, v)); self.assertEqual(m >> i & 1, d <= 0); n[int(d <= 0)] += 1
        self.assertTrue(min(n.values()) > 10, n)
        decided = [k for k in L.every(4) if any(J.P.prove(q, L.box(q, k), v) or J.B.prove(q, L.box(q, k), v) for v in bank)]; self.assertGreater(len(decided), 3); self.assertTrue(all(s.polynomial(k) for k in decided))
        self.assertFalse(L.Shadow(q).polynomial(L.ROOT))

    def test_closed_forms(self):
        """DIAGONAL and JORDAN settle OUTSIDE for every box; nine points can miss a small disk in a large box."""
        for a in ([[(0, 0), (0, 0)], [(0, 0), (F(5, 4), 0)]], [[(0, 0), (F(1, 4), 0)], [(0, 0), (0, 0)]]):
            o = claim(a, eps='1/4', domain=('-1', '9/4', '-5/3', '4/3'), depth=5); q = parse(o); s = L.Shadow(q); self.assertTrue(s.closed); missed = 0
            for k in L.every(5):
                hit = (G.diag(q, L.box(q, k)) or G.jordan(q, L.box(q, k)) or {}).get('tag'); g = s.tag(k); self.assertEqual(g == 'OUTSIDE', hit == 'OUTSIDE'); self.assertTrue(hit is None or g == hit); missed += g == 'OPEN' and {s.sign(*p) for p in s.lattice(k)} == {1}
            self.assertGreater(missed, 3)
        for a in ([[(0, 0), (2, 0)], [(0, 0), (1, 0)]], [[(0, 0), (2, 0)], [(1, 0), (0, 0)]]): self.assertFalse(L.Shadow(parse(claim(a))).closed)

    def test_a_tie_is_settled_exactly(self):
        q = parse(claim([[(0, 0), (1, 0)], [(1, 0), (0, 0)]], eps='1/2')); s = L.Shadow(q); self.assertFalse(s.closed)                # normal, eigenvalues 1 and -1: distance 1/2 at 3/2
        self.assertFalse(s.clear(F(3, 2), F(0), 0)); self.assertTrue(s.clear(F(3, 2) + F(1, 10 ** 12), F(0), 0)); self.assertFalse(s.clear(F(3, 2) - F(1, 10 ** 12), F(0), 0)); self.assertTrue(s.clear(F(2), F(0), F(3, 4) - F(1, 10 ** 13))); self.assertFalse(s.clear(F(2), F(0), F(3, 4)))

    def test_best_plan_against_all_trees(self):
        g = LCG(6); hit = set()
        for t in range(60):
            depth = g.choice((1, 2, 3)); budget = g.choice((1, 2, 3, 4, 5, 6, 8, 20)); q = parse(claim([[(0, 0)]], depth=depth, budget=budget)); p = g.choice((.2, .5, .8)); known = {k: g.random() < p for k in L.every(depth)}
            f = brute(L.ROOT, depth, budget, known.get); w, leaves = L.Planner(q, known.get).plan(); self.assertEqual(w, min(f.values())); self.assertLessEqual(len(leaves), budget)
            self.assertEqual(len(leaves), min(n for n, u in f.items() if u == w)); self.assertEqual(sum(1 << (depth - k[0] - k[2]) for _, k in leaves if not known[k]), w)
            self.assertTrue(all(L.key(x) == k for x, k in leaves)); self.assertEqual(sum(area(L.box(q, k)) for _, k in leaves), area(q.domain)); hit.add(budget >= 1 << depth)
            self.assertEqual(B.least(q, lambda k: not known[k]) >= w, True)
        self.assertEqual(hit, {True, False})

    def test_forget_is_a_new_plan(self):
        g = LCG(7)
        for budget in (9, 64):
            q = parse(claim([[(0, 0)]], depth=5, budget=budget)); known = {k: g.random() < .4 for k in L.every(5)}; p = L.Planner(q, known.get)
            for _ in range(40): p.plan(); k = g.choice(list(known)); known[k] = not known[k]; p.forget(k); self.assertEqual(p.plan(), L.Planner(q, known.get).plan())


class Search(unittest.TestCase):
    def both(self, o, c, old=None): a, b = V.verify(o, c, old), I.verify(o, c, old); self.assertEqual(a['interval'], b['interval']); self.assertEqual(a['optimization'], 'NOT_PROVEN_OPTIMAL'); return a

    def test_same_classifier_as_the_greedy_search(self):
        for f, n, k in (('frank', 3, 'narrow'), ('dense', 4, 'shifted'), ('perturbed_jordan', 3, 'wide')):
            o = T.claim(f, n, k); q = parse(o); c, _ = S.generate(o, 65)
            for x in c['leaves']: self.assertEqual(J.classify(q, c['bank'], V.box_for(q, x['path']), S.counters()), x['proof'])
            self.assertEqual(J.generate(o, 1)[0]['bank'], c['bank'])

    def test_confirmed_is_optimal_for_the_classifier(self):
        """Against a program over the exact classification of every box, at several budgets."""
        for f, n, k in (('frank', 3, 'narrow'), ('lesp', 2, 'wide'), ('perturbed_jordan', 3, 'wide'), ('dense', 3, 'shifted')):
            o = small(f, n, k, depth=5); q = parse(o); bank = J.generate(o, 1)[0]['bank']; exact = {x: J.classify(q, bank, L.box(q, x), S.counters())['tag'] != 'UNKNOWN' for x in L.every(5)}
            for budget in (7, 16, 32):
                p = dict(o, budget=budget); c, t = J.generate(p, 385); self.both(p, c); self.assertEqual(t['plan']['status'], 'CONFIRMED'); best = L.Planner(parse(p), exact.get).plan()[0]
                self.assertEqual((t['plan']['open_cells'], width(c)), (best, best * area(q.domain) / 32)); self.assertEqual(best, B.least(parse(p), lambda x: not exact[x])); g, _ = S.generate(p, 385); self.assertLessEqual(width(c), width(g))

    def test_a_lying_shadow_costs_width_never_soundness(self):
        g = LCG(8); o = small('frank', 3, 'wide', depth=4); tags = 'INSIDE', 'OUTSIDE', 'CROSSING', 'OPEN'; q = parse(o)
        for t in range(16):
            table = {}; lie = lambda s, k: table.setdefault(k, g.choice(tags[t % 4:] or tags))
            with mock.patch.object(L.Shadow, 'tag', lie): c, x = J.generate(o, g.choice((5, 20, 129)))
            self.both(o, c)
            for y in c['leaves']: self.assertEqual(y['proof'], y['proof'] if y['proof']['tag'] == 'UNKNOWN' else J.classify(q, c['bank'], V.box_for(q, y['path']), S.counters()))

    def test_what_looks_undecided_is_tried(self):
        o = claim([[(0, 0)]], eps='9')
        with mock.patch.object(L.Shadow, 'tag', lambda s, k: 'OPEN'): c, t = J.generate(o, 9)
        self.assertEqual((width(c), t['plan']['late'], t['plan']['status'], t['epoch_probes_reported']), (0, 1, 'CONFIRMED', 1))
        with mock.patch.object(L.Shadow, 'tag', lambda s, k: 'CROSSING'): c, t = J.generate(o, 9)
        self.assertEqual((c['leaves'], t['epoch_probes_reported']), ([dict(path='', proof=S.UNKNOWN)], 0)); self.both(o, c)             # never probed: UNKNOWN

    def test_a_refusal_is_planned_around(self):
        o = small('frank', 3, 'wide', depth=5); real = L.Shadow.tag; honest, _ = J.generate(o, 385); blind = lambda s, k: 'INSIDE' if real(s, k) == 'OPEN' or real(s, k) == 'CROSSING' and k[0] + k[2] < 4 else real(s, k)
        with mock.patch.object(L.Shadow, 'tag', blind): c, t = J.generate(o, 385)
        self.both(o, c); self.assertGreater(t['plan']['refused']['INSIDE'], 5); self.assertEqual((width(c), t['plan']['status']), (width(honest), 'CONFIRMED'))

    def test_work_is_a_limit(self):
        o = T.claim('frank', 3, 'shifted'); last = None; real = J.classify
        for work in (1, 2, 5, 17, 33, 129):
            n = []
            with mock.patch.object(J, 'classify', lambda q, bank, b, c: n.append(b) or real(q, bank, b, c)): c, t = J.generate(o, work)
            self.assertEqual((len(n), len(set(n))), (t['epoch_probes_reported'],) * 2); self.assertLessEqual(len(n), work); self.both(o, c); self.assertEqual(t['plan']['status'], 'CONFIRMED' if work >= 33 else 'WORK_LIMIT')
            q = parse(o); self.assertTrue({V.box_for(q, x['path']) for x in c['leaves'] if x['proof']['tag'] != 'UNKNOWN'} <= set(n)); self.assertTrue(last is None or width(c) <= last); last = width(c)
        for bad in (0, 770, 1.0, True):
            with self.assertRaises(Invalid): J.generate(o, bad)

    def test_edges(self):
        for x in (dict(depth=0), dict(budget=1), dict(depth=0, budget=1), dict(depth=1, budget=2)):
            for a in ([[(0, 0)]], rnd(LCG(9), 3)): o = claim(a, **x); c, t = J.generate(o, 9); self.both(o, c); self.assertLessEqual(len(c['leaves']), o['budget'])
        o = claim([[(0, 0)]], eps='9'); c, t = J.generate(o, 1); self.assertEqual((width(c), t['epoch_probes_reported'], len(c['leaves']), t['plan']['status']), (0, 1, 1, 'CONFIRMED'))
        o = claim([[(9, 0)]]); c, t = J.generate(o, 1); self.assertEqual((c['interval'], t['epoch_probes_reported']), (['0', '0'], 1))
        o = claim([[(F(10) ** 20, 0), (F(1, 10 ** 20), 0)], [(1, 0), (0, 0)]], eps='0'); c, _ = J.generate(o, 20); self.both(o, c)

    def test_continue(self):
        o = T.claim('frank', 3, 'wide'); q = parse(o)
        for old, _ in (S.generate(o, 33), J.generate(o, 9), S.generate(o, 1)):
            c, t = J.generate(o, 129, old); r = self.both(o, c, old); self.assertEqual(r['transition'], 'VERIFIED_REFINEMENT'); self.assertLess(width(c), width(old)); new = {x['path']: x['proof'] for x in c['leaves']}
            self.assertTrue(all(new[x['path']] == x['proof'] for x in old['leaves'] if x['proof']['tag'] != 'UNKNOWN')); self.assertEqual(t['plan']['status'], 'CONFIRMED')
            again, t = J.generate(o, 129, c); self.both(o, again, c); self.assertEqual(again['leaves'], c['leaves'])
        tight = dict(o, budget=len(old['leaves']) + 3); old, _ = S.generate(tight, 9); tight = dict(tight, budget=128); self.assertRaises(Invalid, J.generate, tight, 9, old)       # another claim

    def test_continue_within_the_budget(self):
        o = small('dense', 3, 'wide', budget=20); old, _ = S.generate(o, 41); n = len(old['leaves']); self.assertTrue(5 < n < 20, n); c, _ = J.generate(o, 129, old); self.both(o, c, old); self.assertTrue(n <= len(c['leaves']) <= 20)
        known = {x['path']: x['proof']['tag'] != 'UNKNOWN' for x in old['leaves']}; q = parse(o); s = L.Shadow(q); hope = lambda k: s.tag(k) in ('INSIDE', 'OUTSIDE'); w, leaves = L.Planner(q, hope, old).plan()
        fronts = [{1: 0}if known[p] else brute4(L.key(p), q, hope) for p in known]; total = {0: 0}
        for f in fronts: total = {k: min(u + v for a, u in total.items() for b, v in f.items() if a + b == k) for k in {a + b for a in total for b in f if a + b <= 20}}
        self.assertEqual(w, min(total.values())); self.assertTrue(all(any(p.startswith(x) for x in known) for p, _ in leaves))

    def test_no_worse_than_known_optima(self):
        for name, best, probes in (('frank-3-narrow', F(1), 60), ('dense-3-wide', F(6), 60), ('perturbed_jordan-3-wide', F(0), 60)):
            f, n, k = name.rsplit('-', 2); c, t = J.generate(T.claim(f, int(n), k), 129); self.assertEqual(width(c), best); self.assertLessEqual(t['epoch_probes_reported'], probes)


def brute4(k, q, decided):
    """Fronts below one leaf, written with lists of leaves instead of cuts."""
    d = q.depth - k[0] - k[2]
    if decided(k): return {1: 0}
    return {n + 1: v for n, v in enumerate(steps(k, q, decided, {}))} if d else {1: 1}


def steps(k, q, decided, memo):
    if k in memo: return memo[k]
    d = q.depth - k[0] - k[2]; row = [0] * q.budget if decided(k) else [1 << d] * q.budget
    if d and not decided(k):
        for x in (0, 1):
            l, r = (steps(c, q, decided, memo) for c in L.children(k, x))
            for n in range(1, q.budget): row[n] = min(row[n], row[n - 1], *(l[i] + r[n - 1 - i] for i in range(n)))
    memo[k] = row; return row


class Vector(unittest.TestCase):
    def descents(self, o, work):
        """Arguments of every descent of one search."""
        seen = []; real = W.polish
        def spy(g, best, others): others = list(others); seen.append((g, best, others)); return real(g, best, others)
        with mock.patch.dict(W.propose.__globals__, polish=spy): J.generate(o, work)
        return seen

    def test_same_descent_where_the_old_one_ends(self):
        n = 0
        for o in (D.claim('lesp', 3, 'few'), D.claim('dense', 3, 'narrow')):
            for x in self.descents(o, 17): self.assertEqual(W.polish(*x), X.polish(*x)); n += 1
        self.assertGreater(n, 5)

    def test_the_old_descent_does_not_end(self):
        """hanowa-8-wide of round 2: past ten times the allowed rounds the old loop still runs; the new search ends."""
        class Long(Exception): pass
        class Counted:
            def __init__(self, g, cap): self.g, self.e2, self.left = g, g.e2, cap
            def worst(self, w):
                self.left -= 1
                if self.left < 0: raise Long
                return self.g.worst(w)
        late = 0
        for g, best, others in self.descents(D.claim('hanowa', 8, 'wide'), 17):
            cap = 1 + 4 * len(others) * W.ROUNDS; W.polish(Counted(g, cap), best, others)
            try: X.polish(Counted(g, cap), best, others)
            except Long:
                late += 1
                if late == 1: self.assertRaises(Long, X.polish, Counted(g, 10 * cap), best, others)
        self.assertGreater(late, 0)

    def test_only_the_descent_differs(self):
        self.assertIs(W.propose.__code__, X.propose.__code__); self.assertIs(W.propose.__globals__['polish'], W.polish); self.assertIs(J.X, W); self.assertIsNot(X.polish, W.polish)
        self.assertEqual({k for k, v in W.propose.__globals__.items() if k in vars(X) and vars(X)[k] is not v}, {'polish'})


class Bound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = T.claim('frank', 3, 'narrow'); cls.c, _ = J.generate(cls.o, 129); cls.b = B.bound(cls.o, cls.c)

    def sealed(self, **x): b = copy.deepcopy(self.b); b.update(x); b['digest'] = B.identity(b); return b

    def test_receipt(self):
        r = B.check(self.o, self.c, self.b); self.assertEqual((r['width'], F(r['gap']), r['release'], r['scope']), ('1', width(self.c) - F(self.b['lower']), 'HOLD', 'LOWER_BOUND_FOR_EVERY_SOUND_PARTITION_OF_THE_CLAIM')); self.assertGreaterEqual(F(self.b['lower']), F(13, 16))
        self.assertEqual((r['optimal'], r['points']), (F(r['gap']) == 0, len(self.b['inside']) + len(self.b['outside']))); o = T.claim('dense', 6, 'wide'); c, _ = J.generate(o, 129); r = B.check(o, c, B.bound(o, c)); self.assertEqual((r['optimal'], r['gap']), (True, '0'))

    def test_bound_holds_for_every_search(self):
        for f, n, k in (('frank', 2, 'wide'), ('lesp', 2, 'narrow'), ('dense', 3, 'shifted')):
            o = T.claim(f, n, k); x = [B.bound(o, S.generate(o, 9)[0], i) for i in (0, 2)]; low = [F(b['lower']) for b in x]; self.assertLessEqual(low[0], low[1]); self.assertGreater(low[0], 0)
            for c in (S.generate(o, 129)[0], S.generate(o, 129, None, False)[0], J.generate(o, 257)[0]): self.assertLessEqual(low[1], width(c))

    def test_bound_against_a_known_region(self):
        o = claim([[(0, 0)]], depth=6); q = parse(o); c, _ = J.generate(o, 257); b = B.bound(o, c)                      # the unit disk: every box by distance
        crossing = lambda k: (lambda d: d[0] <= 1 < d[1])(I.distance(L.box(q, k), (F(0), F(0)))); true = F(B.least(q, crossing), 64) * area(q.domain); self.assertEqual(width(c), true); self.assertLessEqual(F(b['lower']), true); self.assertGreaterEqual(F(b['lower']), true * F(3, 4))

    def test_least_against_all_trees(self):
        g = LCG(10)
        for _ in range(40):
            depth = g.choice((0, 1, 2, 3)); budget = g.choice((1, 2, 3, 5, 6, 8, 9)); q = parse(claim([[(0, 0)]], depth=depth, budget=budget)); p = g.choice((.3, .6, .9)); x = {k: g.random() < p for k in L.every(depth)}
            for k in L.every(depth): x[k] = x[k] or k[0] + k[2] < depth and any(x[c] for a in (0, 1) for c in L.children(k, a))         # as boxes behave: a crossing part makes the whole cross
            self.assertEqual(B.least(q, x.get), min(brute(L.ROOT, depth, budget, lambda k: not x[k]).values()))

    def test_every_guard(self):
        p = self.b['inside'][0]; z = self.b['outside'][0]; other = T.claim('frank', 3, 'wide')
        for reason, x in (('BOUND_SIDE', dict(outside=self.b['outside'] + [p])), ('BOUND_SIDE', dict(inside=self.b['inside'] + [z])), ('BOUND_VALUE', dict(lower='1/2')), ('BOUND_VALUE', dict(inside=[])), ('BOUND_POINT', dict(inside=[[0]])), ('BOUND_POINTS', dict(inside={})),
                          ('BOUND_POINTS', dict(inside=[p] * (B.MAX_POINTS + 1))), ('INTEGER_RANGE', dict(inside=[[-1, 0]])), ('INTEGER_RANGE', dict(inside=[[0, 1 + (1 << self.b['scale'])]])), ('INTEGER_RANGE', dict(inside=[[0.5, 0]])), ('INTEGER_RANGE', dict(scale=17)), ('INTEGER_RANGE', dict(scale=5)),
                          ('BOUND_PROFILE', dict(schema='x')), ('BOUND_PROFILE', dict(release='OPEN')), ('BOUND_BINDING', dict(claim_sha256='0' * 64)), ('BOUND_BINDING', dict(certificate_digest='0' * 64)), ('FIELDS', dict(extra=1))):
            with self.subTest(reason, x=str(x)[:60]), self.assertRaisesRegex(Invalid, reason): B.check(self.o, self.c, self.sealed(**x))
        with self.assertRaisesRegex(Invalid, 'BOUND_DIGEST'): B.check(self.o, self.c, dict(self.b, digest='0' * 64))
        with self.assertRaises(Invalid): B.check(other, self.c, self.b)
        bad = copy.deepcopy(self.c); bad['interval'][0] = '3'; bad['digest'] = V.identity(bad)
        with self.assertRaises(Invalid): B.check(self.o, bad, self.sealed(certificate_digest=bad['digest']))
        with mock.patch.object(B, 'lower', lambda q, b: F(9)), self.assertRaisesRegex(Invalid, 'BOUND_ABOVE_WIDTH'): B.check(self.o, self.c, self.sealed(lower='9'))

    def test_the_certificate_is_verified(self):
        """A certificate whose interval is shrunk to the bound would be `optimal`. Only the independent checker stands against that."""
        lo, hi = map(F, self.c['interval']); low = F(self.b['lower']); self.assertLess(low, hi - lo); bad = copy.deepcopy(self.c); bad['interval'] = [str(lo), str(lo + low)]; bad['digest'] = V.identity(bad); b = self.sealed(certificate_digest=bad['digest'])
        with self.assertRaisesRegex(Invalid, '^A14_'): B.check(self.o, bad, b)
        with mock.patch.object(B.I, 'verify', lambda o, c, p: dict(claim_sha256=sha(canonical(o)))): self.assertTrue(B.check(self.o, bad, b)['optimal'])                 # what the guard prevents

    def test_boundary_point_is_inside(self):
        o = claim([[(0, 0)]], depth=2); q = parse(o); w = B.Points(q, 0); self.assertEqual([w.side(p) for p in ((6, 4), (7, 4), (4, 4))], [False, True, False]); c, _ = J.generate(o, 9); b = B.bound(o, c, 0)
        x = dict(b, inside=[[6, 4]], outside=[]); x['lower'] = '0'; x['digest'] = B.identity(x); B.check(o, c, x); x = dict(b, inside=[], outside=[[6, 4]], lower='0'); x['digest'] = B.identity(x); self.assertRaisesRegex(Invalid, 'BOUND_SIDE', B.check, o, c, x)

    def test_wrong_floats_only_weaken(self):
        g = LCG(11)
        with mock.patch.object(B.Points, 'sign', lambda s, *p: g.choice((-1, 0, 1))): b = B.bound(self.o, self.c, 1)
        r = B.check(self.o, self.c, b); self.assertLessEqual(F(r['lower']), F(r['width']))


class Run(unittest.TestCase):
    def cli(self, f, *a):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err): code = f([str(x) for x in a])
        return code, out.getvalue(), err.getvalue()

    def test_bounded_run_and_bound(self):
        o = T.claim('lesp', 3, 'narrow')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); claim = d / 'claim'; claim.write_bytes(canonical(o)); code, out, err = self.cli(R.main, claim, '--out', d / 'a', '--work', 17); self.assertEqual((code, err), (0, '')); a = json.loads((d / 'a').read_bytes()); self.assertEqual(a, J.generate(o, 17)[0])
            x = json.loads(out); self.assertEqual((x['status'], x['release'], x['optimization'], x['digest'], x['plan']['status']), ('VERIFIED_BY_BOTH', 'HOLD', 'NOT_PROVEN_OPTIMAL', a['digest'], 'WORK_LIMIT')); self.assertEqual(set(x['calls']), {'generate', 'verify', 'independent'})
            code, out, err = self.cli(R.main, claim, '--out', d / 'b', '--continue', d / 'a'); self.assertEqual((code, err), (0, '')); b = json.loads((d / 'b').read_bytes()); self.assertEqual(V.verify(o, b, a)['transition'], 'VERIFIED_REFINEMENT'); self.assertLess(width(b), width(a))
            before = (d / 'a').read_bytes(); code, out, err = self.cli(R.main, claim, '--out', d / 'a'); self.assertEqual((code, out), (2, '')); self.assertIn('OUTPUT_EXISTS', err); self.assertEqual((d / 'a').read_bytes(), before)
            code, out, err = self.cli(R.main, claim, '--out', d / 'c', '--ops', 1000); self.assertEqual((code, out), (2, '')); self.assertIn('GENERATE:', err); self.assertFalse((d / 'c').exists())
            code, out, err = self.cli(B.main, claim, d / 'b', '--out', d / 'e'); self.assertEqual((code, err), (0, '')); r = json.loads(out); self.assertEqual((F(r['width']), r['release']), (width(b), 'HOLD')); self.assertEqual(self.cli(B.main, claim, d / 'b', '--check', d / 'e'), (0, out, ''))
            raw = (d / 'e').read_bytes(); self.assertEqual(self.cli(B.main, claim, d / 'a', '--check', d / 'e')[0], 2); self.assertEqual(self.cli(B.main, claim, d / 'b', '--out', d / 'e')[0], 2); self.assertEqual((d / 'e').read_bytes(), raw)
            self.assertEqual(sorted(x.name for x in d.iterdir()), ['a', 'b', 'claim', 'e'])

    def test_the_generator_protocol(self):
        r = dict(memory_mib=256, cpu_s=30, arithmetic_calls=300, bits=64); meter = dict(method_calls=5, limit=100, bit_bound_limit=64, peak_conservative_bits=1, scope='x')

        def answer(m, code=0, err=b''): return lambda cmd, stdout, stderr, **k: (stdout.write(canonical(dict(result=1, arithmetic=m))), stderr.write(err), mock.Mock(returncode=code))[2]
        far = R.time.monotonic() + 60
        with mock.patch.object(R.subprocess, 'run', answer(meter)): z, o = R.propose('c', '-', 9, far, r); self.assertEqual((z, o['arithmetic']), (1, meter)); self.assertRaisesRegex(Invalid, 'DEADLINE', R.propose, 'c', '-', 9, R.time.monotonic() - 1, r)
        for bad in (dict(limit=101), dict(bit_bound_limit=65), dict(method_calls=101), dict(method_calls=-1)):
            with mock.patch.object(R.subprocess, 'run', answer({**meter, **bad})), self.assertRaises(Invalid): R.propose('c', '-', 9, far, r)
        with mock.patch.object(R.subprocess, 'run', answer(meter, 2, b'why')), self.assertRaisesRegex(Invalid, 'WORKER_ERROR:2:why'): R.propose('c', '-', 9, far, r)

    def test_nothing_unverified_is_returned(self):
        o = T.claim('dense', 2, 'narrow'); good, t = J.generate(o, 9); c = copy.deepcopy(good); k = next(x for x in c['leaves'] if x['proof']['tag'] == 'UNKNOWN'); k['proof'] = {'tag': 'OUTSIDE', 'method': 'AFFINE'}; q = parse(o); hi = F(c['interval'][1]) - area(V.box_for(q, k['path'])); c['interval'][1] = str(hi); c['digest'] = V.identity(c)
        role = dict(arithmetic=dict(method_calls=0), child_cpu_us=0)
        with mock.patch.object(R, 'propose', lambda *a: (dict(certificate=c, telemetry=t), role)), self.assertRaisesRegex(Invalid, '^VERIFY:'): R.run(o, 9)
        with mock.patch.object(R, 'propose', lambda *a: (dict(certificate=good, telemetry=t), role)): self.assertEqual(R.run(o, 9)['certificate'], good)
        with mock.patch.object(R, 'propose', lambda *a: (dict(certificate=good, telemetry=t), role)), self.assertRaises(Invalid): R.run(o, 9, S.generate(o, 5)[0])


    def test_every_guard_of_a_run(self):
        """The parts of `run` behind the two verifiers, one at a time. Each case ends well with the guard removed."""
        o = T.claim('dense', 2, 'narrow'); role = dict(arithmetic=dict(method_calls=0), child_cpu_us=0); good, t = J.generate(o, 9); real = R.J.child
        with mock.patch.object(R, 'propose', lambda *a: (dict(certificate=good, telemetry=t), role)):
            def child(change): return lambda mode, *a: (lambda z: (change(mode, dict(z[0])), z[1]))(real(mode, *a))
            def alter(at, **k): return child(lambda mode, x: {**x, **k} if mode == at else x)
            with mock.patch.object(R.J, 'child', alter('none')): self.assertEqual(R.run(o, 9)['certificate'], good)
            for reason, f in (('RECEIPT_BINDING', alter('verify', digest='0' * 64)), ('INDEPENDENT', alter('independent', math='FAIL')), ('INDEPENDENT', alter('independent', digest='0' * 64))):
                with self.subTest(reason), mock.patch.object(R.J, 'child', f), self.assertRaisesRegex(Invalid, reason): R.run(o, 9)
            with mock.patch.object(R.J, 'child', alter('verify', digest='0' * 64)), mock.patch.object(R.J, 'bind_independent', lambda *a: None), self.assertRaisesRegex(Invalid, 'RECEIPT_BINDING'): R.run(o, 9)
            with mock.patch.object(R.J, 'child', child(lambda mode, x: {**x, 'transition': 'VERIFIED_REFINEMENT'})), mock.patch.object(R.J, 'bind_independent', lambda *a: None), self.assertRaisesRegex(Invalid, 'TRANSITION'): R.run(o, 9)
        with mock.patch.object(R, 'propose', side_effect=AssertionError('started')), self.assertRaises(Invalid): R.run(dict(o, depth=99), 9)          # refused before a process starts

    def test_the_worker_limits_itself_first(self):
        """CPU, memory, file size and core dumps, before the engine is loaded."""
        import a17g2j_worker as K
        seen = {}; stop = RuntimeError('engine')
        with mock.patch.object(K.resource, 'setrlimit', lambda k, v: seen.__setitem__(k, v)), mock.patch.object(K.sys, 'argv', ['w', '256', '7', '1000', '0', '64', 'c', '-', '9']), mock.patch('a10_arithmetic.Meter', side_effect=stop), self.assertRaisesRegex(RuntimeError, 'engine'): K.main()
        r = K.resource; self.assertEqual(seen, {r.RLIMIT_AS: (256 << 20,) * 2, r.RLIMIT_CPU: (7, 7), r.RLIMIT_FSIZE: (1000, 1000), r.RLIMIT_CORE: (0, 0)})


if __name__ == '__main__': unittest.main()
