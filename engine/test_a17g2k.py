import copy, io, itertools, json, random, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction as F
from pathlib import Path
from unittest import mock
import a17g2_coverage as C, a17g2j_plan as L, a17g2j_search as J, a17g2k_forecast as K, a17g2k_study as S
import a9_partition as V
from families import make
from cg_contract import Invalid, canonical, parse


def claim(a, eps='1/2', r='2', depth=4, budget=16):
    return dict(schema='cg-a3-claim-v1', matrix=[[[str(F(x)), str(F(y))] for x, y in row] for row in a], epsilon=eps, domain=['-' + r, r, '-' + r, r], depth=depth, budget=budget, target_unknown='1/3')


NILPOTENT = [[(0, 0), (1, 0)], [(0, 0), (0, 0)]]
def series(a=NILPOTENT, sources=('1',), candidates=('1/4', '1/2', '3/2'), work=9, **k):
    s = [claim(a, e, **k) for e in sources]; return [(o, J.generate(o, work)[0]) for o in s], [claim(a, e, **k) for e in candidates]


class Forecast(unittest.TestCase):
    def test_foretold_is_what_the_search_decides(self):
        """Nearly: the areas differ by at most 1/32 of the domain and no cell lies on the other side, also where the limit of probes binds."""
        bound = 0
        for family, n in (('lesp', 2), ('dense', 3), ('frank', 3)):
            for kind, work in (('below', 9), ('spread', 65)):
                for o in S.claims(family, n, kind)[1][1:4:2]:
                    c, t = J.generate(o, work); f = K.forecast(o, work); bound += t['plan']['status'] == 'WORK_LIMIT'
                    a, b = (sum(F(1, 1 << len(p)) for t in K.TAGS for p in x[t]) for x in (f, K.decided(c))); self.assertLessEqual(abs(a - b), F(1, 32))
                    x, y = K.masks(f, 64), K.masks(K.decided(c), 64); self.assertFalse(x[0] & y[1] or x[1] & y[0])
        self.assertGreater(bound, 2)

    def test_the_limit_binds(self):
        o = S.claims('lesp', 3, 'above')[1][2]
        for w in (1, 4, 9): self.assertLessEqual(sum(map(len, K.forecast(o, w).values())), w)
        self.assertGreater(sum(map(len, K.forecast(o, 129).values())), 9)
        for w in (0, 770, True): self.assertRaises(Invalid, K.forecast, o, w)

    def test_nothing_is_classified(self):
        """The forecast costs no exact classification of a box."""
        with mock.patch.object(J, 'classify', side_effect=AssertionError), mock.patch.object(J.G, 'classify', side_effect=AssertionError): K.forecast(claim(NILPOTENT), 33)

    def test_masks_against_the_delivered_grid(self):
        for family, n in (('dense', 2), ('lesp', 3)):
            for o in S.claims(family, n, 'spread')[1][:3]:
                q = parse(o); c = J.generate(o, 33)[0]; cells = [dict(box=[str(v) for v in V.box_for(q, x['path'])], tag=x['proof']['tag']) for x in c['leaves']]
                self.assertEqual(K.masks(K.decided(c), 64), C.masks(q, cells, 64))
        self.assertRaisesRegex(Invalid, 'FORECAST_OVERLAP', K.masks, dict(INSIDE=['0'], OUTSIDE=['02']), 16); self.assertRaisesRegex(Invalid, 'FORECAST_OVERLAP', K.masks, dict(INSIDE=['0', '00'], OUTSIDE=[]), 16)
        for p in ('000', '222'): self.assertRaisesRegex(Invalid, 'FORECAST_DEPTH', K.masks, dict(INSIDE=[p], OUTSIDE=[]), 4)
        self.assertEqual(K.masks(dict(INSIDE=['11'], OUTSIDE=[]), 4), (sum(1 << 8 * (4 * y + 3) for y in range(4)), 0)); self.assertEqual(K.masks(dict(INSIDE=[], OUTSIDE=['32']), 4), (0, sum(1 << 8 * (4 * 2 + x) for x in range(4))))

    def test_the_bank_of_the_search(self):
        """Same vectors in the same order as a17g2j_search, with the basis of A8."""
        o = dict(make('householder', 3)['claim'], depth=4, budget=16); seen = []; real = L.Shadow
        def spy(q, bank=()): seen.append(list(bank)); return real(q, bank)
        with mock.patch.object(L, 'Shadow', spy): K.forecast(o, 9); J.generate(o, 9)
        self.assertEqual(seen[0], seen[1]); self.assertEqual(seen[0], J.generate(o, 1)[0]['bank']); self.assertGreater(len(seen[0]), 1); self.assertIsNotNone(K.a8_basis.propose(parse(o)))


class Choice(unittest.TestCase):
    def random(self, rng, m=4, n=4):
        """A chain with known tiles and outcomes that respect the order, as certificates do."""
        level = [rng.randint(0, m) for _ in range(n * n)]; full = int.from_bytes(b'\1' * n * n, 'little'); bit = lambda f: sum(1 << 8 * i for i in range(n * n) if f(i))
        some = lambda p: [bit(lambda i: rng.random() < p) for _ in range(m)]; a, b = some(.6), some(.6); out = [(bit(lambda i: level[i] <= t) & a[t], bit(lambda i: level[i] > t) & b[t]) for t in range(m)]
        x, y = some(.1), some(.1); ids = [chr(97 + i) for i in range(m)]; rng.shuffle(ids)
        return C.instance(ids, [[i <= j for j in range(m)] for i in range(m)], [bit(lambda i: level[i] <= t) & x[t] for t in range(m)], [bit(lambda i: level[i] > t) & y[t] for t in range(m)], full, F(1, 3)), out

    def test_gain_is_the_realized_reduction(self):
        """For outcomes that can be true both count the same area."""
        rng = random.Random(3)
        for _ in range(60):
            inst, out = self.random(rng)
            for r in range(5):
                for b in itertools.combinations(range(4), r): self.assertEqual(K.gain(inst, out, b), C.realized(inst, out, b))

    def test_a_forecast_against_a_certificate(self):
        """What is proven stays; two forecasts that contradict each other count for nothing."""
        full = 0x01010101; inst = C.instance(['a', 'b'], [[True, True], [False, True]], [0x1, 0], [0, 0x01000000], full, F(1))
        self.assertEqual((inst['inside'], inst['outside']), ([0x1, 0x1], [0x01000000, 0x01000000])); self.assertEqual(C.width(inst, 0), 2)
        self.assertEqual(K.gain(inst, [(0, 0x1), (0, 0)], (0,)), 0)                    # OUTSIDE foretold where INSIDE is proven
        self.assertEqual(K.gain(inst, [(0, 0x100), (0, 0)], (0,)), 1); self.assertEqual(K.gain(inst, [(0x100, 0), (0, 0)], (0,)), 2)      # INSIDE of the smaller set holds for both
        self.assertEqual(K.gain(inst, [(0x100, 0), (0, 0x100)], (0, 1)), 0)            # and a contradiction for neither

    def test_the_best_batch(self):
        rng = random.Random(4); differ = 0
        for _ in range(40):
            inst, out = self.random(rng); inst['sampled'][rng.randrange(4)] = True
            for size in (1, 2, 3, 4):
                b = K.best(inst, size, lambda c: K.gain(inst, out, c)); e = C.eligible(inst); self.assertTrue(set(b) <= set(e)); self.assertEqual(len(b), min(size, len(e)))
                every = {c: K.gain(inst, out, c) for c in itertools.combinations(e, len(b))}; self.assertEqual(K.gain(inst, out, b), max(every.values()))
                ties = [sorted(inst['ids'][i] for i in c) for c, v in every.items() if v == max(every.values())]; self.assertEqual(sorted(inst['ids'][i] for i in b), min(ties)); differ += len(ties) > 1
        self.assertGreater(differ, 5)

    def test_loss_is_bounded_by_the_error_of_the_forecast(self):
        """CG-F101 on every batch, for forecasts wrong in both directions, and for forecasts that only hope too much."""
        rng = random.Random(5); tight = lost = 0
        for k in range(120):
            inst, real = self.random(rng); keep = [rng.getrandbits(128) for _ in range(8)]; told = [(x & keep[i], y & keep[i + 4]) for i, (x, y) in enumerate(real)] if k % 2 else self.random(rng)[1]
            if k % 4 == 0: real, told = [(x & keep[i], y & keep[i + 4]) for i, (x, y) in enumerate(real)], real                           # hopes too much, never too little
            for size in (1, 2, 3):
                got = lambda b: C.realized(inst, real, b); hoped = lambda b: K.gain(inst, told, b); every = list(itertools.combinations(C.eligible(inst), size)); c = K.best(inst, size, hoped); b = max(every, key=got); loss = got(b) - got(c)
                self.assertLessEqual(loss, (hoped(c) - got(c)) + (got(b) - hoped(b))); lost += loss > 0; tight += loss > 0 and loss == (hoped(c) - got(c)) + (got(b) - hoped(b))
                if k % 4 == 0: self.assertTrue(all(hoped(x) >= got(x) for x in every)); self.assertLessEqual(loss, hoped(c) - got(c))
        self.assertGreater(lost, 20); self.assertGreater(tight, 0)

    def test_transfer_between_epsilons_decides(self):
        """The widest candidate is not the best one if another decides area for all."""
        s, c = S.claims('lesp', 3, 'below'); s = [(o, J.generate(o, 9)[0]) for o in s]; inst, n = K.instance(s, c); f = [K.forecast(o, 33) for o in c]; b, g = K.choose(inst, n, f, 1)
        out = [K.masks(K.decided(J.generate(o, 33)[0]), n) for o in c]; real = [C.realized(inst, out, (i,)) for i in range(5)]; self.assertEqual(real[b[0]], max(real)); self.assertGreater(real[b[0]], C.unknown(inst, b[0]).bit_count() * inst['unit'])

    def test_instance_as_the_delivered_one(self):
        """Same inclusion, transfer and grid as a17g2_coverage.from_records, also for a source with another matrix and another depth."""
        near = [[(0, 0), (F(17, 16), 0)], [(0, 0), (0, 0)]]; s = [*series(sources=('1/4', '1'))[0], *series(near, ('3/4',), depth=5)[0]]; c = [claim(NILPOTENT, e) for e in ('1/4', '1/2', '7/8', '2')]
        records = [dict(claim=o, response=dict(data=dict(cells=[dict(box=[str(v) for v in V.box_for(parse(o), x['path'])], tag=x['proof']['tag']) for x in d['leaves']]))) for o, d in s]
        want = C.from_records(records, [dict(claim=o) for o in c]); got, n = K.instance(s, c); self.assertEqual(got, want); self.assertEqual(n, 32); self.assertEqual(got['sampled'], [True, False, False, False]); self.assertNotEqual(got, K.instance(s[:2], c)[0])


class Advice(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.s, cls.c = series(); cls.a = K.advise(cls.s, cls.c, 2, 33)

    def test_replay(self):
        r = K.check(self.s, self.c, json.loads(canonical(self.a))); self.assertEqual((r['batch'], r['authorization'], r['forecast']), (self.a['batch'], 'NONE', 'NOT_PROVEN')); self.assertEqual(len(r['batch']), 2)
        with mock.patch.object(K, 'forecast', side_effect=AssertionError), mock.patch.object(L, 'Shadow', side_effect=AssertionError): K.check(self.s, self.c, self.a)         # no floating point in the replay

    def test_every_change_is_noticed(self):
        def again(a): b = {k: v for k, v in a.items() if k != 'digest'}; a['digest'] = K.sha(b'CG-A17G2K-ADVICE-V1\0' + canonical(b))
        f = lambda a: a['candidates'][0]['forecast']; other = next(x['claim_sha256'] for x in self.a['candidates'] if x['claim_sha256'] not in self.a['batch'])
        for change in (lambda a: a['batch'].__setitem__(0, other), lambda a: a.update(forecast_gain='1'), lambda a: a.update(width='1'), lambda a: a.update(release='GO'), lambda a: a.update(authorization='RUN'), lambda a: a.update(assumptions=[]), lambda a: a.update(rule='X'),
                       lambda a: a.update(size=1), lambda a: a.update(work=0), lambda a: a.update(x=1), lambda a: a['candidates'].pop(), lambda a: a['candidates'].reverse(), lambda a: a['sources'][0].update(certificate_digest='0'), lambda a: f(a)['OUTSIDE'].append('9'),
                       lambda a: f(a)['OUTSIDE'].append(7), lambda a: f(a)['OUTSIDE'].reverse(), lambda a: f(a).update(OUTSIDE=[*f(a)['OUTSIDE'], f(a)['OUTSIDE'][-1]]), lambda a: f(a).update(OUTSIDE=['00000']), lambda a: f(a).update(OUTSIDE=[], INSIDE=['', '0']), lambda a: a['candidates'][0].update(epsilon='1')):
            a = copy.deepcopy(self.a); change(a); again(a); self.assertRaises(Invalid, K.check, self.s, self.c, a)
        a = copy.deepcopy(self.a); a['digest'] = '0'; self.assertRaises(Invalid, K.check, self.s, self.c, a)

    def test_another_forecast_is_another_advice(self):
        """The replay binds the choice to the stored forecast. It does not say that the forecast is right."""
        lie = [dict(INSIDE=[], OUTSIDE=['']) if i == 2 else dict(INSIDE=[], OUTSIDE=[]) for i in range(3)]; a = K.seal(self.s, self.c, lie, 1, 33); self.assertEqual(a['batch'], [a['candidates'][2]['claim_sha256']]); K.check(self.s, self.c, a)

    def test_sources_are_verified(self):
        o, c = self.s[0]; bad = copy.deepcopy(c); x = next(x for x in bad['leaves'] if x['proof']['tag'] == 'UNKNOWN'); x['proof'].update(tag='OUTSIDE', method='AFFINE'); self.assertRaises(Invalid, K.instance, [(o, bad)], self.c)
        for verifier in (K.V, K.I):
            with mock.patch.object(verifier, 'verify', return_value=dict(interval=['0', '1'])), self.assertRaisesRegex(Invalid, 'SOURCE_INTERVALS'): K.instance(self.s, self.c)

    def test_limits(self):
        far = dict(self.c[0], domain=['-3', '3', '-3', '3'])
        for s, c in ((self.s, [far]), (self.s, [self.c[0], dict(self.c[0], depth=3)]), (self.s, []), (self.s * 13, self.c), (self.s, 'x')): self.assertRaises(Invalid, K.instance, s, c)
        self.assertEqual(len(K.instance([], [claim(NILPOTENT, str(F(i, 8))) for i in range(1, 13)])[0]['ids']), 12)
        for size, work in ((0, 9), (13, 9), (1, 0), (1, 770)): self.assertRaises(Invalid, K.seal, self.s, self.c, [K.forecast(o, 9) for o in self.c], size, work)
        a = K.advise([], self.c, 1, 9); self.assertEqual(a['sources'], []); K.check([], self.c, a)                          # no source yet
        a = K.advise(self.s, [self.s[0][0]], 1, 9); self.assertEqual((a['batch'], a['forecast_gain']), ([], '0'))          # nothing left to choose

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); names = []
            for i, o in enumerate((self.s[0][0], *self.c)): (d / f'{i}.json').write_bytes(canonical(o)); names.append(str(d / f'{i}.json'))
            (d / 'cert').write_bytes(canonical(self.s[0][1])); common = ['--source', names[0], str(d / 'cert'), '--candidate', *names[1:]]; out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(K.main([*common, '--batch', '2', '--out', str(d / 'a')]), 0); self.assertEqual(K.main([*common, '--check', str(d / 'a')]), 0); self.assertEqual(K.main([*common, '--out', str(d / 'a')]), 2); self.assertEqual(K.main([*common[:3], '--candidate', names[1], '--check', str(d / 'a')]), 2)
            self.assertEqual(json.loads((d / 'a').read_bytes()), self.a); self.assertIn('OUTPUT_EXISTS', err.getvalue()); first = out.getvalue().splitlines()
            self.assertEqual({x.split()[1] for x in first if x.startswith('next')}, {names[1 + i] for i, x in enumerate(self.a['candidates']) if x['claim_sha256'] in self.a['batch']}); self.assertIn('not proven', out.getvalue())


if __name__ == '__main__': unittest.main()
