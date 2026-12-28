import copy, functools, io, itertools, json, random, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import a17g2_coverage as C, a17g2j_plan as L, a17g2j_search as J, a17g2k_forecast as K, a17g2k_review as W, a17g2k_review_study as T, a17g2k_study as S
import test_a17g2k as B
from cg_contract import Invalid, canonical, parse, sha

ROOT = Path(__file__).resolve().parent


def trees(k, depth, budget):
    """Every partition of a box into at most `budget` boxes, as tuples of keys."""
    out = {(k,)}
    if k[0] + k[2] < depth and budget > 1:
        for axis in (0, 1):
            l, r = L.children(k, axis)
            for x in trees(l, depth, budget - 1): out |= {x + y for y in trees(r, depth, budget - len(x))}
    return out


class Ceiling(unittest.TestCase):
    N = 4; DEPTH = 2; SCALE = 3                       # 4 x 4 tiles, points on 9 x 9; a region is a set of points

    def world(self, rng, m=3):
        """A chain of regions, given by the level of each point, and everything a sound partition can say about it."""
        size = (1 << self.SCALE) + 1; cut = rng.uniform(0, 2), rng.uniform(0, 2), rng.uniform(.2, 1.2)
        level = {(x, y): max(0, min(m, int(((x / 4 - cut[0]) ** 2 + (y / 4 - cut[1]) ** 2) ** .5 / cut[2] + rng.random() * .3))) for x in range(size) for y in range(size)}
        def truth(s, k): v = {level[p] <= s for p in level if self.inside(k, p)}; return None if len(v) == 2 else v.pop()
        return level, truth
    def inside(self, k, p): a, i, b, j = k; return i << (self.SCALE - a) <= p[0] <= (i + 1) << (self.SCALE - a) and j << (self.SCALE - b) <= p[1] <= (j + 1) << (self.SCALE - b)
    def bits(self, k): a, i, b, j = k; w, h = self.N >> a, self.N >> b; return sum(1 << 8 * (y * self.N + x) for x in range(i * w, (i + 1) * w) for y in range(j * h, (j + 1) * h))
    def result(self, truth, s, leaves):
        out = [0, 0]
        for k in leaves:
            t = truth(s, k)
            if t is not None: out[0 if t else 1] |= self.bits(k)
        return tuple(out)

    def test_against_every_partition_there_is(self):
        """CG-F102 with the best of all sound partitions of every candidate; with all points known the ceiling of one candidate is reached."""
        rng = random.Random(8); every = {b: trees(L.ROOT, self.DEPTH, b) for b in (2, 3)}; full = int.from_bytes(b'\1' * 16, 'little'); tight = strict = 0
        for case in range(24):
            m = 3; level, truth = self.world(rng); budget = 2 + case % 2; ids = list('abc'); rel = [[i <= j for j in range(m)] for i in range(m)]; inst = C.instance(ids, rel, [0] * m, [0] * m, full, F(1)); can = [0, 1, 2]
            results = [{self.result(truth, s, x) for x in every[budget]} for s in range(m)]; qs = [SimpleNamespace(depth=self.DEPTH, budget=budget)] * m; keep = 1 if case % 3 else .3
            points = [[[list(p) for p in level if (level[p] <= s) == (side == 0) and rng.random() < keep] for side in (0, 1)] for s in range(m)]
            for made in ((0,), (1,), (0, 2)):
                real = {s: rng.choice(sorted(results[s])) for s in made}
                for size in (1, 2):
                    got, most = W.most(qs, inst, self.N, real, can, size, points, self.SCALE); self.assertEqual(got, C.realized(inst, [real.get(s, (0, 0)) for s in range(m)], made)); best = 0
                    for b in itertools.combinations(can, size):
                        for r in itertools.product(*(([real[s]] if s in real else results[s]) for s in b)): out = [(0, 0)] * m; [out.__setitem__(s, x) for s, x in zip(b, r)]; best = max(best, C.realized(inst, out, b))
                    self.assertGreaterEqual(most, best); strict += most > best
                    if keep == 1 and size == 1: self.assertEqual(most, best); tight += 1
        self.assertGreater(tight, 20); self.assertGreater(strict, 5)

    def test_ceiling_is_exactly_the_best_partition(self):
        """Not only an upper bound: equal to the plain recursion over all cuts and all shares of the leaves, for every budget."""
        rng = random.Random(3); steps = 0
        for depth in (0, 1, 2, 3, 4):
            n = 1 << depth; full = int.from_bytes(b'\1' * (n * n), 'little'); keys_ = list(L.every(depth))
            for _ in range(3):
                pick = lambda p: sum(1 << 8 * i for i in range(n * n) if rng.random() < p); a = pick(.2); b = pick(.2) & ~a; now = C.instance(['a', 'b'], [[True, True], [False, True]], [a, a], [b, b], full, F(1)); bans = [{k for k in keys_ if rng.random() < .3} for _ in (0, 1)]
                def weight(k):
                    x, i, y, j = k; w, h = n >> x, n >> y; tiles = sum(1 << 8 * (v * n + u) for u in range(i * w, (i + 1) * w) for v in range(j * h, (j + 1) * h)); free = (tiles & full & ~a & ~b).bit_count()
                    return max(0 if k in bans[0] or tiles & b else 2 * free, 0 if k in bans[1] or tiles & a else free)
                @functools.lru_cache(None)
                def ref(k, c):
                    v = [weight(k)] + ([ref(k, c - 1)] if c > 1 else [])
                    if k[0] + k[2] < depth: v += [ref(x, e) + ref(y, c - e) for x, y in (L.children(k, 0), L.children(k, 1)) for e in range(1, c)]
                    return max(v)
                values = [W.ceiling(SimpleNamespace(depth=depth, budget=c), n, now, now, 0, *bans) for c in range(1, n + 4)]; self.assertEqual(values, [ref(L.ROOT, c) for c in range(1, n + 4)]); steps += len(set(values)) > 2
        self.assertGreater(steps, 5)

    def test_touched_is_closed(self):
        for p in [(0, 0), (8, 8), (4, 4), (4, 1), (3, 5), (2, 8), (7, 6)]: self.assertEqual(W.touched([p], self.DEPTH, self.SCALE), {k for k in L.every(self.DEPTH) if self.inside(k, p)})

    def test_table(self):
        rng = random.Random(1); g = [[rng.randint(0, 9) for _ in range(6)] for _ in range(6)]; s = W.table(g)
        for x0, x1, y0, y1 in itertools.product(range(7), repeat=4):
            if x0 <= x1 and y0 <= y1: self.assertEqual(s(x0, x1, y0, y1), sum(g[y][x] for x in range(x0, x1) for y in range(y0, y1)))


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s, cls.c = B.series(candidates=('1/4', '1/2', '3/2')); cls.r = [(o, J.generate(o, 9)[0]) for o in cls.c]; cls.z = W.review(cls.s, cls.c, cls.r[:1])
    def sealed(self, z): z = {k: v for k, v in z.items() if k != 'digest'}; return dict(z, digest=sha(b'CG-A17G2K-REVIEW-V1\0' + canonical(z)))

    def test_receipt(self):
        t = W.check(self.s, self.c, self.r[:1], json.loads(canonical(self.z))); inst, n = K.instance(self.s, self.c); real = [K.masks(K.decided(c), n) for _, c in self.r]; gain = [C.realized(inst, real, (i,)) for i in range(3)]
        self.assertEqual(F(t['gained']), gain[0]); self.assertGreaterEqual(F(t['most']), max(gain)); self.assertEqual(F(t['loss_at_most']), F(t['most']) - gain[0]); self.assertEqual(t['proven_best'], t['most'] == t['gained']); self.assertGreater(t['points'], 10)
        every = W.check(self.s, self.c, self.r, W.review(self.s, self.c, self.r)); self.assertEqual((every['loss_at_most'], every['proven_best']), ('0', True))                             # nothing left to choose
        two = W.check(self.s, self.c, self.r[:1], W.review(self.s, self.c, self.r[:1], 2)); self.assertGreaterEqual(F(two['most']), F(t['most'])); self.assertEqual(two['size'], 2)
        less = W.check(self.s, self.c, self.r, W.review(self.s, self.c, self.r, 1)); self.assertEqual((F(less['most']), less['loss_at_most'], less['proven_best']), (max(gain), '0', True))        # all known: exact

    def test_forged_files(self):
        """Every field, with the digest made again. A wrong side is refused, however good the bound looks."""
        def bad(reason, f, runs=None): z = json.loads(canonical(self.z)); f(z); self.assertRaisesRegex(Invalid, reason, W.check, self.s, self.c, runs or self.r[:1], self.sealed(z))
        self.assertRaisesRegex(Invalid, 'REVIEW_REPLAY', W.check, self.s, self.c, self.r[:1], dict(self.z, digest='0' * 64))
        for i, side in itertools.product(range(3), (0, 1)):
            if self.z['points'][i][side]: bad('REVIEW_SIDE', lambda z: z['points'][i].__setitem__(1 - side, sorted(z['points'][i][1 - side] + z['points'][i][side][:1])))
        bad('REVIEW_ORDER', lambda z: z['points'][0][1].append(z['points'][0][1][-1])); bad('REVIEW_ORDER', lambda z: z['points'][0][1].reverse())
        for k, v in (('most', self.z['gained']), ('gained', '0'), ('sources', []), ('candidates', self.z['candidates'][::-1]), ('runs', [])): bad('REVIEW_REPLAY', lambda z: z.update({k: v}))
        for k, v in (('schema', 'x'), ('release', 'OK')): bad('REVIEW_PROFILE', lambda z: z.update({k: v}))
        bad('FIELDS', lambda z: z.update(note=1)); bad('REVIEW_POINTS', lambda z: z['points'].pop()); bad('REVIEW_POINTS', lambda z: z['points'][0].pop()); bad('REVIEW_POINT$', lambda z: z['points'][0][0].append([1])); bad('INTEGER_RANGE', lambda z: z['points'][0][0].append([-1, 0])); bad('INTEGER_RANGE', lambda z: z['points'][0][0].append([0, (1 << z['scale']) + 1]))
        bad('INTEGER_RANGE', lambda z: z.update(size=0)); bad('INTEGER_RANGE', lambda z: z.update(scale=3)); bad('INTEGER_RANGE', lambda z: z.update(scale=17)); bad('REVIEW_REPLAY', lambda z: None, self.r[1:2])
        with mock.patch.object(W.B, 'MAX_POINTS', 1): bad('REVIEW_POINTS', lambda z: None)

    def test_fewer_points_never_lower_the_bound(self):
        z = json.loads(canonical(self.z)); z['points'] = [[ps[::3] for ps in sides] for sides in z['points']]; w = W.value(self.s, self.c, self.r[:1], 1, z['points'], z['scale']); self.assertGreaterEqual(F(W.check(self.s, self.c, self.r[:1], w)['most']), F(self.z['most']))

    def test_runs(self):
        o, c = self.r[0]; forged = copy.deepcopy(c); forged['leaves'][0]['proof'] = dict(tag='INSIDE', method='VECTOR', vector=[['1', '0'], ['0', '0']]); self.assertRaises((Invalid, KeyError, TypeError), W.prepare, self.s, self.c, [(o, forged)])
        for runs, reason in (([], 'RUN_COUNT'), ([self.r[0]] * 2, 'RUN_NOT_A_CANDIDATE'), ([self.s[0]], 'RUN_NOT_A_CANDIDATE')): self.assertRaisesRegex(Invalid, reason, W.prepare, self.s, self.c, runs)
        self.assertRaisesRegex(Invalid, 'RUN_NOT_A_CANDIDATE', W.prepare, self.r[:1], self.c, self.r[:1])                                            # known before
        with mock.patch.object(W.I, 'verify', return_value=dict(interval=['0', '1'])): self.assertRaisesRegex(Invalid, 'INTERVALS', W.verified, o, c)

    def test_other_matrix_and_depth(self):
        """No transfer between unrelated matrices, and candidates of different depth on one grid."""
        other = [B.claim([[(0, 0), (0, 0)], [(0, 0), (1, 0)]], '1/2', depth=2, budget=4), self.c[1]]; r = [(o, J.generate(o, 9)[0]) for o in other]
        for i in (0, 1):
            t = W.check([], other, [r[i]], W.review([], other, [r[i]])); inst, n = K.instance([], other); real = [K.masks(K.decided(c), n) for _, c in r]; self.assertGreaterEqual(F(t['most']), max(C.realized(inst, real, (j,)) for j in (0, 1))); self.assertEqual(F(t['gained']), C.realized(inst, real, (i,)))

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = lambda n, x: (Path(d, n).write_bytes(canonical(x)), str(Path(d, n)))[1]; base = ['--source', p('s', self.s[0][0]), p('sc', self.s[0][1]), '--candidate', *(p(f'c{i}', o) for i, o in enumerate(self.c)), '--run', str(Path(d, 'c0')), p('r', self.r[0][1])]; out = str(Path(d, 'z'))
            def run(*a, code=0):
                with redirect_stdout(io.StringIO()) as x, redirect_stderr(io.StringIO()) as e: self.assertEqual(W.main([*base, *a]), code)
                return json.loads(x.getvalue() or e.getvalue())
            a = run('--out', out); self.assertEqual(a, run('--check', out)); self.assertEqual(a['math'], 'PASS_SCOPED'); self.assertEqual(run('--out', out, code=2)['reason'], 'OUTPUT_EXISTS'); self.assertEqual(run('--check', out, '--size', '2', code=2)['reason'], 'REVIEW_SIZE')


class Stored(unittest.TestCase):
    def test_no_bound_below_the_best(self):
        z = json.loads((ROOT / 'A17g2k_REVIEW.json').read_text()); e = {x['label']: x for x in json.loads((ROOT / 'A17g2k_EVALUATION.json').read_text())['facts']}; self.assertEqual(z['total'], T.summary(z['facts'])); self.assertEqual((z['total']['decisions'], z['total']['below_best'], z['status']), (384, 0, 'DESCRIPTIVE_NOT_REGISTERED'))
        for f in z['facts']:
            for k, v in f['sizes'].items(): r = e[f['label']]['sizes'][k]; self.assertEqual((v['batch'], v['gained'], v['best']), (r['rules']['forecast']['batch'], r['rules']['forecast']['gain'], r['best']))
        self.assertEqual(z['code_sha256'], {m: sha((ROOT / m).read_bytes()) for m in z['code_sha256']}); self.assertEqual(z['rows'], dict(file='A17g2k_HELDOUT.jsonl.gz', content_sha256=sha(S.content(ROOT / 'A17g2k_HELDOUT.jsonl.gz'))))

    def test_same_search_for_every_objective(self):
        """Registered rules are found again under their own search; the texts quote these shares."""
        z = json.loads((ROOT / 'A17g2k_REVIEW.json').read_text()); e = {x['label']: x for x in json.loads((ROOT / 'A17g2k_EVALUATION.json').read_text())['facts']}
        for f in z['facts']:
            for k, v in f['sizes'].items():
                r = e[f['label']]['sizes'][k]; self.assertTrue(v['corrected_same']); self.assertEqual(v['mean'], r['mean'])
                for rule, how in (('uniform', 'greedy'), ('rates', 'every'), ('forecast', 'every')): self.assertEqual(v['alike'][rule][how], r['rules'][rule]['gain'])
        self.assertEqual({k: (v['greedy']['share_of_best'], v['every']['share_of_best']) for k, v in z['total']['alike'].items()}, dict(uniform=(.9482, .9573), rates=(.949, .9588), forecast=(.9935, .9978))); self.assertEqual({k for k, v in z['family'].items() if v['alike']['rates']['every']['share_of_best'] < v['alike']['uniform']['every']['share_of_best']}, {'absdist', 'dense6', 'forsythe'})
        self.assertEqual((z['total']['proven_share'], z['total']['proven_best']), (.8801, 78))

    def test_measured_again(self):
        z = {f['label']: f for f in json.loads((ROOT / 'A17g2k_REVIEW.json').read_text())['facts']}; r = next(x for x in S.load_rows([ROOT / 'A17g2k_HELDOUT.jsonl.gz'])[1] if x['label'] == 'lauchli-2-between'); self.assertEqual(json.loads(canonical(T.measure(r))), z['lauchli-2-between'])


if __name__ == '__main__': unittest.main()
