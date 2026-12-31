"""Tests of the A17g4 study: rules on facts made by hand, one real claim, and the stored files."""
import copy, gzip, json, tempfile, unittest
from pathlib import Path
from unittest import mock
import a17g4_study as Y
from cg_contract import F, Invalid, canonical, parse, sha

ROOT = Y.ROOT; ALL = ('H1', 'H2', 'H3', 'H4', 'H5')
NAMES = [f'f{i}-{n}' for i in range(8) for n in (2, 3)]; FAMILY = {k: k[:2] for k in NAMES}


def fact(k, planned=3, delivered=10, long=5, **kw):
    r = {m: dict(read=w not in (None, 'LIMIT'), width=str(w), limit=w == 'LIMIT') for m, w in (('planned', planned), ('delivered', delivered), ('delivered_long', long))}
    return dict(dict(label=k, area='16', rejected=[], conflicts=0, runs=r), **kw)
def judge(change=None, drop=()): f = {k: fact(k) for k in NAMES if k not in drop}; f.update(change or {}); return Y.judge(f, NAMES, FAMILY)
def verdict(z): return {k: v for k, v in z.items() if v != 'NOT_FALSIFIED'}


class Rules(unittest.TestCase):
    def test_nothing_wrong(self): self.assertEqual(judge(), dict.fromkeys(ALL, 'NOT_FALSIFIED')); self.assertEqual(Y.judge({}, [], {}), dict.fromkeys(ALL, 'INCONCLUSIVE'))

    def test_one_counterexample_decides(self):
        k = NAMES[0]; self.assertEqual(verdict(judge({k: fact(k, rejected=['delivered'])})), dict(H2='FALSIFIED')); self.assertEqual(verdict(judge({k: fact(k, conflicts=1)})), dict(H2='FALSIFIED'))
        self.assertEqual(verdict(judge({k: fact(k, planned=17, delivered=10, long=30)})), dict(H3='FALSIFIED', H4='FALSIFIED')); self.assertEqual(verdict(judge({k: fact(k, planned=10)})), {})     # equal is not wider; one family of eight may fail H5
        self.assertEqual(verdict(judge({k: fact(k, rejected=['planned'])}, drop=NAMES[-1:])), dict(H1='INCONCLUSIVE', H2='FALSIFIED', H3='INCONCLUSIVE', H4='INCONCLUSIVE', H5='INCONCLUSIVE'))

    def test_missing_evidence_never_helps(self):
        """A row that is not there leaves everything open; a planned run that failed counts as the whole domain, a delivered one as width 0."""
        self.assertEqual(judge(drop=NAMES[:1]), dict.fromkeys(ALL, 'INCONCLUSIVE'))
        k = NAMES[0]; self.assertEqual(verdict(judge({k: fact(k, planned=None)})), dict(H1='FALSIFIED', H2='INCONCLUSIVE', H3='INCONCLUSIVE', H4='FALSIFIED'))
        self.assertEqual(verdict(judge({k: fact(k, delivered=None)})), dict(H2='INCONCLUSIVE', H3='INCONCLUSIVE')); both = {k: fact(k, delivered=None) for k in NAMES[:2]}; self.assertEqual(verdict(judge(both)), dict(H2='INCONCLUSIVE', H3='INCONCLUSIVE', H4='FALSIFIED'))
        self.assertEqual(verdict(judge({k: fact(k, long=None) for k in NAMES[:4]}))['H5'], 'FALSIFIED')
        limits = {k: fact(k, delivered='LIMIT', long='LIMIT') for k in NAMES[::2]}; self.assertEqual(verdict(judge(limits)), {})        # a limit of the job: left out of both sums
        self.assertEqual(verdict(judge({k: fact(k, planned=11, delivered='LIMIT', long=20) for k in NAMES[::2]})), {}); self.assertEqual(verdict(judge({**limits, NAMES[1]: fact(NAMES[1], planned=11, long=20)})), dict(H3='FALSIFIED', H4='FALSIFIED'))
        self.assertEqual(verdict(judge({k: fact(k, planned='LIMIT')})), dict(H1='FALSIFIED', H3='INCONCLUSIVE', H4='FALSIFIED')); self.assertEqual(verdict(judge({k: fact(k, delivered='LIMIT') for k in NAMES[:2]}))['H4'], 'FALSIFIED')      # a family without a comparison
        self.assertEqual([Y.width(fact(k, None, None), m) for m in ('planned', 'delivered')], [F(16), F(0)])

    def test_thresholds(self):
        two = lambda i, **kw: {k: fact(k, **kw) for k in NAMES[2 * i:2 * i + 2]}
        self.assertEqual(verdict(judge(two(0, planned=9, long=20))), {}); self.assertEqual(verdict(judge(two(0, planned='91/10', long=20))), dict(H4='FALSIFIED'))
        self.assertEqual(verdict(judge(two(0, planned=5))), {}); self.assertEqual(verdict(judge({**two(0, planned=5), **two(1, planned=5)})), dict(H5='FALSIFIED'))      # equal is not below

    def test_power(self):
        """The registered numbers: at most 5 % without an effect, at least 80 % for the smallest one that matters."""
        p = Y.power(); self.assertEqual(p['known_families'], 24); u = p['universal']; self.assertLessEqual(u['pass_at_that_rate'], .05); self.assertGreaterEqual(u['pass_at_small_rate'], .8)
        for h in ('H4', 'H5'): self.assertLessEqual(p[h]['no_effect'], .05); self.assertGreaterEqual(p[h]['pass_at_smallest_effect'], .8)
        self.assertLessEqual(p['H4']['at_the_threshold'], .05); self.assertAlmostEqual(p['H5']['no_effect'], 9 / 256, delta=.02)


class Design(unittest.TestCase):
    def test_new_matrices(self):
        p = Y.plan('heldout'); used = {f for m in (Y.O, Y.T) for x in ('EXPLORATION', 'ROUND1', 'ROUND2', 'HELDOUT') for f in getattr(m, x, {}).get('families', ())} | set(Y.ROUND1['families'])
        import a17g2k_study as K
        self.assertEqual(len({Y.label(x) for x in p}), 160); self.assertFalse(set(Y.HELDOUT['families']) & (used | set(K.HELDOUT['families']))); [parse(x['claim']) for x in p]; self.assertEqual(len({canonical(x['claim']['matrix']) for x in p}), 32)

    def test_registration_refuses(self):
        with mock.patch.object(Y, 'known_claims', return_value={sha(canonical(Y.plan('heldout')[7]['claim']))}): self.assertRaisesRegex(Invalid, 'STUDY_CLAIM_KNOWN', Y.registration, [])
        twice = Y.plan('heldout')[:2] * 2
        with mock.patch.object(Y, 'known_claims', return_value=set()), mock.patch.object(Y, 'plan', return_value=twice): self.assertRaisesRegex(Invalid, 'STUDY_CLAIM_TWICE', Y.registration, [])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'r'; d0 = Y.plain(Y.design('heldout')); r = dict(schema=Y.REGISTRATION, design=d0, design_sha256=sha(canonical(d0)), code_sha256=Y.code()); p.write_text(json.dumps(r)); self.assertEqual(Y.registered(p), sha(p.read_bytes()))
            for change, code in ((dict(code_sha256={}), 'CODE'), (dict(design={}), 'DESIGN'), (dict(schema='x'), 'DESIGN'), (dict(design_sha256='x'), 'DESIGN')): p.write_text(json.dumps({**r, **change})); self.assertRaisesRegex(Invalid, 'STUDY_REGISTRATION_' + code, Y.registered, p)


class OneClaim(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.x = next(x for x in Y.plan('explore') if Y.label(x) == 'perturbed_jordan-2-few'); cls.row = json.loads(canonical(Y.measure(cls.x)))

    def test_row(self):
        r = self.row['runs']; self.assertEqual({v['status'] for v in r.values()}, {'COMPLETE'}); self.assertEqual(r['planned']['reserved'], r['delivered']['reserved']); self.assertEqual([len(r[m]['epochs']) for m in Y.MODES], [1, 1, 3])
        z = Y.evaluate([self.row], 'explore'); self.assertEqual((z['counted'], len(z['missing']), z['outside']), (1, 79, [])); f = z['facts'][0]; self.assertEqual((f['rejected'], f['conflicts']), ([], 0)); self.assertTrue(all(v['read'] for v in f['runs'].values())); self.assertLess(F(f['runs']['planned']['width']), F(f['runs']['delivered_long']['width']))
        import a17g2j_run as R
        self.assertEqual(r['planned']['certificate'], R.run(self.x['claim'], 33)['certificate'])

    def test_changed_rows(self):
        def tag(r): next(x for x in r['runs']['planned']['certificate']['leaves'] if x['proof']['tag'] == 'UNKNOWN')['proof']['tag'] = 'INSIDE'
        def interval(r): r['runs']['delivered']['certificate']['interval'][0] = '1/16'
        def answer(r): r['runs']['planned']['answer']['tags'] = sha(b'')
        def other(r): r['runs']['planned']['answer']['digest'] = r['runs']['delivered']['answer']['digest']
        def swapped(r): r['runs']['delivered_long']['certificate'] = r['runs']['planned']['certificate']
        for change, mode in ((tag, 'planned'), (interval, 'delivered'), (answer, 'planned'), (other, 'planned'), (swapped, 'delivered_long')):
            with self.subTest(change.__name__): r = copy.deepcopy(self.row); change(r); f = Y.inspect(r); self.assertEqual(f['rejected'], [mode]); self.assertFalse(f['runs'][mode]['read'])
        r = copy.deepcopy(self.row); r['claim']['epsilon'] = '1/3'; self.assertEqual(Y.evaluate([r], 'explore')['outside'], [r['label']]); self.assertEqual(Y.evaluate([self.row] * 2, 'explore')['counted'], 0)
        r = copy.deepcopy(self.row); r['runs']['planned'] = dict(status='FAILED', reason='FAILED:Invalid', diagnosis='EPOCH_1:WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT', reserved=r['runs']['planned']['reserved']); f = Y.inspect(r); self.assertEqual((f['rejected'], f['runs']['planned']['limit']), ([], True)); self.assertEqual(Y.width(f, 'planned'), F(f['area']))
        for why in ('NOT_REPRODUCED', 'EPOCH_1:WORKER_ERROR:2:Invalid: LEAF_PROOF', 'NO_ANSWER'): r['runs']['planned']['diagnosis'] = why; self.assertEqual(Y.inspect(r)['rejected'], ['planned'])

    def test_a_plan_that_fails_is_a_row(self):
        """A limit of the job stops the run; the row says so, names the reason and holds no certificate."""
        x = next(x for x in Y.plan('explore') if Y.label(x) == 'dense-8-narrow'); r = Y.attempt(x['claim'], 'delivered'); self.assertEqual((r['status'], 'certificate' in r, r['epochs']), ('FAILED', False, [])); self.assertEqual(r['diagnosis'], 'EPOCH_1:Invalid:WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT'); self.assertTrue(Y.limit(r['diagnosis']))
        self.assertEqual(Y.diagnose(self.x['claim'], 'planned'), 'NOT_REPRODUCED')

    def test_the_diagnosis_reaches_the_audits(self):
        """In round 1 a third epoch was stopped by the audit that follows it, and the diagnosis of that time did not run the audits."""
        x = next(x for x in Y.plan('round1') if Y.label(x) == 'tournament-8-coarse'); why = Y.diagnose(x['claim'], 'delivered_long'); self.assertEqual(why, 'EPOCH_3:Invalid:AUDIT_WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT'); self.assertTrue(Y.limit(why))


if __name__ == '__main__': unittest.main()
