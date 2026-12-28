import copy, json, tempfile, unittest
from fractions import Fraction as F
from pathlib import Path
from unittest import mock
import a17g2j_run as R, a17g2j_search as J, a17g2j_study as T
from cg_contract import Invalid, canonical, sha

ROOT = Path(__file__).resolve().parent
STORED = [json.loads(x) for x in (ROOT / 'A17g2j_HELDOUT_2.jsonl').read_text().splitlines()]
ROWS = {r['label']: r for r in STORED if r['schema'] == T.ROW}
FIRST = [json.loads(x) for n in ('EXPLORATION', 'HELDOUT') for x in (ROOT / f'A17g2j_{n}_1.jsonl').read_text().splitlines()]
ALL = [f'H{i}' for i in range(1, 8)]


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = [x for x in T.plan('heldout') if x['n'] == 2 and x['family'] in ('hanowa', 'arrow', 'bidiag', 'dense4')]; cls.rows = [ROWS[T.label(x)] for x in cls.plan]
        with mock.patch.object(T, 'plan', lambda part: cls.plan): cls.base = T.evaluate(copy.deepcopy(cls.rows), 'heldout')

    def facts(self): return {x['label']: copy.deepcopy(x) for x in self.base['facts']}
    def judge(self, f): return T.judge(f, [T.label(x) for x in self.plan], {T.label(x): x['family'] for x in self.plan})

    def test_stored_evaluation(self):
        e = json.loads((ROOT / 'A17g2j_EVALUATION_2.json').read_text()); self.assertEqual(sorted(ROWS), sorted(T.label(x) for x in T.plan('heldout'))); self.assertEqual((e['planned'], e['counted'], e['missing'], e['outside']), (160, 160, [], [])); self.assertEqual([h['id'] for h in T.HYPOTHESES], ALL)
        stored = {x['label']: x for x in e['facts']}
        for x in self.base['facts']: self.assertEqual(T.plain(x), stored[x['label']])
        self.assertEqual(T.judge(stored, list(stored), {k: ROWS[k]['family'] for k in stored}), e['hypotheses']); self.assertEqual(T.plain(T.totals(e['facts'])), e['total'])
        r = json.loads((ROOT / 'A17g2j_PREREGISTRATION_2.json').read_text()); self.assertEqual({v['registration_sha256'] for v in STORED if v['schema'] == T.HEADER}, {T.registered(ROOT / 'A17g2j_PREREGISTRATION_2.json')}); self.assertEqual(r['known'], [dict(file=x['file'], sha256=sha((ROOT / x['file']).read_bytes())) for x in r['known']])

    def test_round_1_falsified_h2(self):
        """The counterexample stays on record, and the present code answers it."""
        e = json.loads((ROOT / 'A17g2j_EVALUATION_1.json').read_text()); self.assertEqual(e['hypotheses'], dict.fromkeys(ALL, 'NOT_FALSIFIED') | dict(H2='FALSIFIED')); wide = [x for x in e['facts'] if F(x['runs']['plan_small']['width']) > F(x['runs']['greedy_small']['width'])]; self.assertEqual([x['label'] for x in wide], ['sparse-2-coarse'])
        r = next(x for x in FIRST if x.get('label') == 'sparse-2-coarse'); c, t = J.generate(r['claim'], 33); self.assertEqual((c['interval'], t['plan']['status']), (['0', '9/2'], 'CONFIRMED'))
        self.assertEqual({x['label']: canonical(x['claim']) for x in FIRST if 'runs' in x}, {T.label(x): canonical(x['claim']) for p in ('exploration', 'round1') for x in T.plan(p)})

    def test_revisit(self):
        v = json.loads((ROOT / 'A17g2j_REVISIT.json').read_text()); self.assertEqual((v['claims'], v['code_sha256']), (240, T.code())); self.assertEqual([v['total'][m]['wider'] for m in ('full', 'small', 'tiny')], [[], [], []])
        with tempfile.TemporaryDirectory() as d: f = Path(d) / 'x'; f.write_bytes(b'\n'.join(canonical(x) for x in FIRST if x.get('label') in ('frank-2-few', 'dense-3-coarse')) + b'\n'); x = T.revisit([f])
        self.assertEqual(x['rows'], [y for y in v['rows'] if y['label'] in ('frank-2-few', 'dense-3-coarse')])

    def test_certificates_are_reproduced(self):
        for k in ('kms_tri-2-few', 'dense4-3-coarse', 'hilbert-3-narrow'):
            for m, w in (('plan', ROWS[k]['work']), ('plan_small', 33), ('plan_tiny', 17)): self.assertEqual(J.generate(ROWS[k]['claim'], w)[0], ROWS[k]['runs'][m]['certificate'])

    def test_missing_evidence_never_helps(self):
        self.assertEqual(set(self.judge({}).values()), {'INCONCLUSIVE'}); self.assertEqual(set(T.judge({}, [], {}).values()), {'INCONCLUSIVE'}); f = self.facts(); del f['dense4-2-few']; self.assertEqual(set(self.judge(f).values()), {'INCONCLUSIVE'})
        for m, untouched in (('greedy', {'H6'}), ('plan', {'H5'}), ('greedy_small', {'H3', 'H4', 'H5', 'H6', 'H7'}), ('plan_small', {'H3', 'H4', 'H6', 'H7'}), ('plan_tiny', set(ALL) - {'H1', 'H2'})):
            f = self.facts(); f['dense4-2-wide']['runs'][m] = dict(read=False, reason='GENERATE:X'); self.assertEqual(self.judge(f), {h: 'NOT_FALSIFIED' if h in untouched else 'INCONCLUSIVE' for h in ALL})
        f = self.facts(); f['dense4-2-wide']['bound'] = dict(read=False); self.assertEqual({h for h, v in self.judge(f).items() if v == 'INCONCLUSIVE'}, {'H1', 'H6'})

    def test_one_counterexample_decides(self):
        for h, change in (('H1', lambda x: x.update(rejected=['plan'])), ('H1', lambda x: x.update(conflicts=1)), ('H1', lambda x: x.update(below_bound=['plan'])), ('H2', lambda x: x['runs']['plan'].update(width='1000')), ('H2', lambda x: x['runs']['plan_small'].update(width='1000'))):
            f = self.facts(); del f['hanowa-2-wide']; change(f['dense4-2-wide']); self.assertEqual(self.judge(f)[h], 'FALSIFIED')
        f = self.facts(); del f['hanowa-2-wide']
        for k, x in f.items():
            if k.startswith('arrow'): x['runs']['plan']['width'] = x['runs']['greedy']['width']
        v = self.judge(f); self.assertEqual((v['H7'], v['H3'], v['H2']), ('FALSIFIED', 'INCONCLUSIVE', 'INCONCLUSIVE'))

    def test_totals_at_the_threshold(self):
        f = self.facts()
        for x in f.values():
            r = x['runs']; r['greedy'].update(width='20'); r['plan'].update(width='18'); r['plan_small'].update(width='20'); r['greedy_small'].update(width='20'); r['greedy']['calls']['generate'] = 100; r['plan']['calls']['generate'] = 50; x['bound']['lower'] = '27/2'
        self.assertEqual(self.judge(f), dict.fromkeys(ALL, 'NOT_FALSIFIED')); x = f['dense4-2-wide']; x['runs']['plan']['width'] = '1801/100'; x['runs']['plan']['calls']['generate'] = 51; x['runs']['plan_small']['width'] = '2001/100'; v = self.judge(f)
        self.assertEqual(v, dict(H1='NOT_FALSIFIED', H2='FALSIFIED', H3='FALSIFIED', H4='FALSIFIED', H5='FALSIFIED', H6='FALSIFIED', H7='NOT_FALSIFIED'))

    def one(self, change, label='dense4-2-narrow'): r = copy.deepcopy(ROWS[label]); change(r); return T.inspect(r)

    def test_rows_are_read_from_certificates_and_bounds(self):
        def bad(r): r['runs']['plan']['certificate']['interval'][0] = '3'
        x = self.one(bad); self.assertEqual((x['rejected'], x['runs']['plan']['read'], x['bound']['read']), (['plan'], False, False))
        x = self.one(lambda r: r['bound']['bound'].update(lower='0')); self.assertEqual((x['rejected'], x['bound']['read']), (['bound'], False))
        x = self.one(lambda r: r['bound'].update(status='FAILED', reason='X')); self.assertEqual((x['rejected'], x['bound']), ([], dict(read=False, reason='X')))
        x = self.one(lambda r: r['runs'].update(greedy=dict(status='FAILED', reason='VERIFY:FALSE_PROOF'))); self.assertEqual(x['rejected'], ['greedy']); x = self.one(lambda r: r['runs'].update(greedy=dict(status='FAILED', reason='VERIFY:WORKER_TIMEOUT'))); self.assertEqual(x['rejected'], [])
        with mock.patch.object(T.B, 'check', lambda *a: dict(lower='1000', points=1, optimal=False)): x = self.one(lambda r: None); self.assertEqual(x['below_bound'], list(T.MODES))

    def test_rows_outside_the_design_do_not_count(self):
        a, b = copy.deepcopy(self.rows[:2]); c = copy.deepcopy(self.rows[2]); c['work'] += 1; d = copy.deepcopy(self.rows[3]); d['claim']['epsilon'] = '2'
        with mock.patch.object(T, 'plan', lambda part: self.plan): x = T.evaluate([a, b, b, c, d], 'heldout')
        self.assertEqual((x['counted'], sorted(x['outside'])), (1, sorted([b['label']] * 2 + [c['label'], d['label']]))); self.assertEqual(set(x['hypotheses'].values()), {'INCONCLUSIVE'})

    def test_design(self):
        p = T.plan('heldout'); self.assertEqual((len(p), len({sha(canonical(x['claim'])) for x in p}), len({str(x['claim']['matrix']) for x in p})), (160, 160, 32)); q = T.plan('exploration') + T.plan('round1'); self.assertFalse({str(x['claim']['matrix']) for x in p} & {str(x['claim']['matrix']) for x in q})
        self.assertFalse(set(T.HELDOUT['families']) & (set(T.EXPLORATION['families']) | set(T.ROUND1['families']) | set(T.T.HELDOUT['families']) | {'redheffer', 'riemann', 'lotkin', 'gear', 'toeppen', 'random_upper'}))
        for x in p: T.parse(x['claim'])
        with self.assertRaises(Invalid): T.raw('unknown', 3)

    def test_registration_and_files(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); e = d / 'e'; e.write_text(''); r = T.registration([e]); p = d / 'r.json'; p.write_text(json.dumps(r)); self.assertEqual(T.registered(p), sha(p.read_bytes()))
            for change in (lambda x: x['design'].update(seed=1), lambda x: x['code_sha256'].update({'a17g2j_plan.py': '0'}), lambda x: x.update(design_sha256='0'), lambda x: x.update(schema='x')):
                x = copy.deepcopy(r); change(x); p.write_text(json.dumps(x))
                with self.assertRaises(Invalid): T.registered(p)
            f = d / 'f'; head = dict(schema=T.HEADER, code_sha256=T.code()); good = canonical(head) + b'\n' + canonical(dict(schema=T.ROW)) + b'\n'; f.write_bytes(good); self.assertEqual(T.load_rows([f]), ([T.plain(head)], [dict(schema=T.ROW)]))
            for raw in (good[:-1], good.split(b'\n', 1)[1], canonical(dict(head, code_sha256={})) + b'\n'):
                f.write_bytes(raw)
                with self.assertRaises(Invalid): T.load_rows([f])

    def test_one_claim_end_to_end(self):
        x = self.plan[3]; row = T.plain(T.measure(x)); old = ROWS[T.label(x)]
        for m in T.MODES: self.assertEqual(row['runs'][m]['certificate'], old['runs'][m]['certificate'])
        self.assertEqual(row['bound']['bound'], old['bound']['bound'])
        def fail(*a, **k): raise Invalid('GENERATE:X')
        with mock.patch.object(R, 'run', fail): row = T.measure(x)
        self.assertEqual((row['runs']['plan'], row['bound']), (dict(status='FAILED', reason='GENERATE:X', wall_us=row['runs']['plan']['wall_us']), dict(status='FAILED', reason='NO_CERTIFICATE')))


if __name__ == '__main__': unittest.main()
