import copy, io, itertools, json, random, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction as F
from pathlib import Path
from unittest import mock
import a17g2_coverage as C, a17g2j_search as J, a17g2k_advice as D, a17g2k_forecast as K, a17g2k_study as S
import test_a17g2k as B
from cg_contract import Invalid, canonical, sha

ROOT = Path(__file__).resolve().parent


class Advice(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.s, cls.c = B.series(); cls.a = D.advise(cls.s, cls.c, 2, 9)
    def sealed(self, a): a = {k: v for k, v in a.items() if k != 'digest'}; return dict(a, digest=sha(b'CG-A17G2K-ADVICE-V2\0' + canonical(a)))

    def test_replay(self):
        r = D.check(self.s, self.c, json.loads(canonical(self.a))); self.assertEqual((r['batch'], r['authorization'], r['forecast']), (self.a['batch'], 'NONE', 'POSSIBLE_NOT_PROVEN')); old = K.advise(self.s, self.c, 2, 9); self.assertEqual((old['forecast_gain'], old['width']), (self.a['forecast_gain'], self.a['width'])); self.assertLess(set(self.a['batch']), set(old['batch']))                    # the second run of the old advice adds nothing
        for k, v in (('batch', old['batch']), ('forecast_gain', '99'), ('width', '1'), ('authorization', 'RUN'), ('release', 'OK'), ('rule', 'x'), ('assumptions', []), ('sources', []), ('schema', K.SCHEMA)): self.assertRaisesRegex(Invalid, 'ADVICE_REPLAY', D.check, self.s, self.c, self.sealed(dict(self.a, **{k: v})))
        self.assertRaisesRegex(Invalid, 'ADVICE_REPLAY', D.check, self.s, self.c, dict(self.a, digest='0' * 64)); self.assertRaisesRegex(Invalid, 'FIELDS', D.check, self.s, self.c, dict(self.a, note=1)); self.assertRaisesRegex(Invalid, 'ADVICE_CANDIDATES', D.check, self.s, self.c[:2], self.a)

    def test_impossible_forecasts(self):
        """The forged advice of the review: the delivered check accepts it, this one does not."""
        o = B.claim(B.NILPOTENT, '1/2', depth=4, budget=4); many = dict(INSIDE=[], OUTSIDE=sorted(''.join(p) for p in itertools.product('01', '01', '23', '23'))); a = K.seal([], [o], [many], 1, 1); K.check([], [o], a)
        self.assertRaisesRegex(Invalid, 'ADVICE_MORE_CELLS_THAN_PROBES', D.believable, o, many, 15); self.assertRaisesRegex(Invalid, 'ADVICE_NO_SUCH_PARTITION', D.believable, o, many, 16); self.assertRaisesRegex(Invalid, 'ADVICE_MORE', D.check, [], [o], self.sealed(dict(a, schema=D.SCHEMA)))
        D.believable(dict(o, budget=16), many, 16)
        far = dict(INSIDE=['0202', '1313'], OUTSIDE=[]); need = next(b for b in range(1, 17) if self.fits(dict(o, budget=b), far)); self.assertEqual(need, 8)                       # two corners cost six open leaves: the root, then three cuts for each
        for bad in (dict(INSIDE=['0', '02'], OUTSIDE=[]), dict(INSIDE=['0'], OUTSIDE=['0'])): self.assertRaisesRegex(Invalid, 'FORECAST_OVERLAP', D.believable, o, bad, 9)
        for bad in (dict(INSIDE=['1', '0'], OUTSIDE=[]), dict(INSIDE=['0', '0'], OUTSIDE=[]), dict(INSIDE=['4'], OUTSIDE=[]), dict(INSIDE=['00000'], OUTSIDE=[]), dict(INSIDE='0', OUTSIDE=[]), dict(INSIDE=[0], OUTSIDE=[])): self.assertRaisesRegex(Invalid, 'ADVICE_FORECAST', D.believable, o, bad, 9)
        for x in (dict(INSIDE=[]), dict(INSIDE=[], OUTSIDE=[], UNKNOWN=[])): self.assertRaisesRegex(Invalid, 'FIELDS', D.believable, o, x, 9)

    def fits(self, o, cells):
        try: D.believable(o, cells, 16); return True
        except Invalid as e: self.assertEqual(str(e), 'ADVICE_NO_SUCH_PARTITION'); return False

    def test_every_real_forecast_is_believable(self):
        """All 960 stored ones."""
        n = 0
        for name in ('A17g2k_EXPLORATION.jsonl.gz', 'A17g2k_HELDOUT.jsonl.gz'):
            for r in S.load_rows([ROOT / name])[1]:
                for o, f in zip(r['candidates'], r['forecasts']): D.believable(o, f, r['work']); n += 1
        self.assertEqual(n, 960)

    def test_depth_is_that_of_the_claim(self):
        """Not that of the deepest candidate."""
        o = [B.claim(B.NILPOTENT, '1/2', depth=2, budget=4), B.claim(B.NILPOTENT, '3/4', depth=4)]; none = dict(INSIDE=[], OUTSIDE=[]); a = D.seal([], o, [none, none], 1, 9); a['candidates'][0]['forecast'] = dict(INSIDE=['020'], OUTSIDE=[]); self.assertRaisesRegex(Invalid, 'ADVICE_FORECAST', D.check, [], o, self.sealed(a))
        old = K.seal([], o, [none, none], 1, 9); old['candidates'][0]['forecast'] = dict(INSIDE=['020'], OUTSIDE=[]); self.assertRaisesRegex(Invalid, 'ADVICE_FORECAST', K.check, [], o, old)

    def test_limits(self):
        o = [B.claim(B.NILPOTENT, '1/2', depth=2, budget=4)]; none = dict(INSIDE=[], OUTSIDE=[])
        for size, work in ((0, 9), (13, 9), (1, 0), (1, 770), (True, 9), (1, 9.0)): self.assertRaisesRegex(Invalid, 'INTEGER', D.seal, [], o, [none], size, work)
        D.seal([], o, [none], 12, 769); D.seal([], o, [none], 1, 1); self.assertRaisesRegex(Invalid, 'ADVICE_CANDIDATES', D.seal, [], o, [none, none], 1, 9)
        for bad in ({}, [], [self.a['candidates'][0]] * 4): self.assertRaisesRegex(Invalid, 'ADVICE_CANDIDATES', D.check, self.s, self.c, dict(self.a, candidates=bad))

    def test_what_is_proven_wins_everywhere(self):
        """INSIDE foretold for the smaller set, where it is proven OUTSIDE, tells nothing about the larger one."""
        full = 0x01010101; inst = C.instance(['a', 'b'], [[True, True], [False, True]], [0, 0x100], [0x1, 0], full, F(1)); out = [(0x1, 0), (0, 0x100)]
        self.assertEqual((K.gain(inst, out, (0,)), K.gain(inst, out, (1,))), (1, 1)); clean = D.usable(inst, out); self.assertEqual((K.gain(inst, clean, (0,)), K.gain(inst, clean, (1,))), (0, 0)); self.assertEqual(D.usable(inst, [(0x10000, 0x1), (0x100, 0x1000000)]), [(0x10000, 0x1), (0x100, 0x1000000)])

    def test_no_useless_run(self):
        o = [B.claim(B.NILPOTENT, e, depth=0, budget=1) for e in ('1/4', '1/2')]; self.assertEqual(len(K.advise([], o, 2, 9)['batch']), 2); a = D.advise([], o, 2, 9); self.assertEqual((a['batch'], a['forecast_gain']), ([], '0')); D.check([], o, a)
        rng = random.Random(6); shorter = 0
        for _ in range(40):
            inst, out = B.Choice().random(rng); inst['sampled'][rng.randrange(4)] = True; cells = [dict(INSIDE=[0], OUTSIDE=[i]) for i in range(4)]
            if rng.random() < .5: out[0] = out[1] = (0, 0)
            with mock.patch.object(K, 'masks', lambda f, n: out[f['OUTSIDE'][0]]):
                for size in (1, 2, 3):
                    b, g = D.choose(inst, 4, cells, size); e = C.eligible(inst); use = D.usable(inst, out); every = {c: K.gain(inst, use, c) for r in range(size + 1) for c in itertools.combinations(e, r)}; self.assertEqual(g, max(every.values())); same = [c for c, v in every.items() if v == g]; self.assertEqual(len(b), min(map(len, same))); self.assertEqual(sorted(inst['ids'][i] for i in b), min(sorted(inst['ids'][i] for i in c) for c in same if len(c) == len(b))); shorter += len(b) < min(size, len(e))
        self.assertGreater(shorter, 5)

    def test_a_coarse_result_can_be_refined(self):
        coarse = B.claim(B.NILPOTENT, '1/2', depth=2, budget=4); s = [(coarse, J.generate(coarse, 3)[0])]; fine = [B.claim(B.NILPOTENT, '1/2', depth=6, budget=64), B.claim(B.NILPOTENT, '1/4', depth=6, budget=64)]
        self.assertNotIn(sha(canonical(fine[0])), K.advise(s, fine, 1, 33)['batch']); a = D.advise(s, fine, 1, 33); self.assertEqual(a['batch'], [sha(canonical(fine[0]))]); D.check(s, fine, a)
        for depth, budget, done in ((2, 4, True), (2, 3, True), (3, 4, False), (2, 5, False), (1, 2, True)): self.assertEqual(D.instance(s, [dict(coarse, depth=depth, budget=budget)])[0]['sampled'], [done], (depth, budget))
        self.assertEqual(D.instance(s, [dict(coarse, epsilon='1/3')])[0]['sampled'], [False])

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = lambda n, x: (Path(d, n).write_bytes(canonical(x)), str(Path(d, n)))[1]; base = ['--source', p('s', self.s[0][0]), p('sc', self.s[0][1]), '--candidate', *(p(f'c{i}', o) for i, o in enumerate(self.c))]; out = str(Path(d, 'z'))
            def run(*a, code=0):
                with redirect_stdout(io.StringIO()) as x, redirect_stderr(io.StringIO()) as e: self.assertEqual(D.main([*base, *a]), code)
                return x.getvalue() or e.getvalue()
            x = run('--batch', '2', '--work', '9', '--out', out); self.assertEqual(x.count('next: '), len(self.a['batch'])); self.assertEqual(x, run('--check', out)); self.assertEqual(json.loads(Path(out).read_text()), self.a); self.assertIn('OUTPUT_EXISTS', run('--out', out, code=2)); Path(out).write_bytes(canonical(dict(self.a, size=3))); self.assertIn('ADVICE_REPLAY', run('--check', out, code=2))
            z = str(Path(d, 'x')); run('--out', z); self.assertEqual({k: json.loads(Path(z).read_text())[k] for k in ('size', 'work')}, dict(size=1, work=33)); z = str(Path(d, 'y')); base[:] = ['--candidate', p('n', B.claim(B.NILPOTENT, '1/2', depth=0, budget=1))]; self.assertIn('next: none', run('--out', z))


if __name__ == '__main__': unittest.main()
