"""Tests of the study with random claims: the rules on facts made by hand, the design, the commands."""
import contextlib, copy, gzip, io, json, tempfile, unittest
from pathlib import Path
from unittest import mock
import a17g4_range as R
from cg_contract import F, Invalid, canonical, parse, sha

ROOT = R.ROOT


def run(read=True, width='1', limit=True):
    return dict(read=True, width=width) if read else dict(read=False, reason='x')


def fact(name, delivered='2', planned='1', rejected=(), conflicts=0): return dict(label=name, runs={m: run(w is not None, w) for m, w in (('delivered', delivered), ('planned', planned))}, rejected=list(rejected), conflicts=conflicts)


class Rules(unittest.TestCase):
    def judge(self, *facts, planned=None): return R.judge({f['label']: f for f in facts}, planned or [f['label'] for f in facts])

    def test_nothing_lost(self):
        z = self.judge(fact('a'), fact('b', None, None), fact('c', None, '1')); self.assertEqual(z['hypotheses'], dict(R1='NOT_FALSIFIED', R2='NOT_FALSIFIED', R3='NOT_FALSIFIED')); self.assertEqual((z['neither'], z['saved'], z['both'], z['narrower']), (['b'], ['c'], 1, 1))
        z = self.judge(fact('a'), fact('b', '2', None)); self.assertEqual((z['hypotheses']['R1'], z['lost']), ('FALSIFIED', ['b']))

    def test_soundness(self):
        for f in (fact('a', rejected=['delivered']), fact('a', conflicts=1)): z = self.judge(f); self.assertEqual((z['hypotheses']['R2'], z['bad']), ('FALSIFIED', ['a']))

    def test_wider(self):
        wide = [fact(str(i), '1', '2') for i in range(R.WIDER + 1)]; self.assertEqual(self.judge(*wide[1:])['hypotheses']['R3'], 'NOT_FALSIFIED'); z = self.judge(*wide); self.assertEqual(z['hypotheses']['R3'], 'FALSIFIED'); self.assertEqual(len(z['wider']), R.WIDER + 1)
        self.assertEqual(self.judge(fact('a', '1', '1'))['wider'], [])

    def test_missing_rows(self):
        self.assertEqual(set(self.judge(fact('a'), planned=['a', 'b'])['hypotheses'].values()), {'INCONCLUSIVE'}); self.assertEqual(set(self.judge(planned=['a'])['hypotheses'].values()), {'INCONCLUSIVE'}); self.assertEqual(self.judge(fact('a', '1', None), planned=['a', 'b'])['hypotheses']['R1'], 'FALSIFIED')

    def test_power(self):
        for x in R.power().values(): self.assertLessEqual(x['pass_at_that_rate'], .05); self.assertGreaterEqual(x['pass_at_small_rate'], .8)


class Design(unittest.TestCase):
    def test_claims(self):
        a, b = R.plan('explore'), R.plan('heldout'); self.assertEqual((len(a), len(b)), (80, 400)); names = {sha(canonical(x['claim'])) for x in a + b}; self.assertEqual(len(names), 480); self.assertEqual({x['kind'] for x in b}, set(R.KINDS)); self.assertEqual({x['n'] for x in b}, {2, 3, 4, 5, 6, 8})
        for x in b: parse(x['claim'])
        size = [abs(F(v)) for x in b for r in x['claim']['matrix'] for z in r for v in z if F(v)]; self.assertGreater(max(size), F(10) ** 40); self.assertLess(min(size), F(1, 10 ** 40)); self.assertGreater(sum(F(x['claim']['epsilon']) == 0 for x in b), 20)
        self.assertEqual(sha(canonical(R.plain(R.design('explore')))), '11e12a3751c056720e7ca87acefa1c6446b72c585dd1744613eb35664c5a6b7f')        # the same claims with every version of Python

    def test_registration(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'r'; good = R.registration(); p.write_text(json.dumps(good)); self.assertEqual(R.registered(p), sha(p.read_bytes()))
            for change, error in ((lambda r: r['design']['plan'].pop(), 'DESIGN'), (lambda r: r.update(design_sha256='0' * 64), 'DESIGN'), (lambda r: r['code_sha256'].update({'a17g4_range.py': '0' * 64}), 'CODE')):
                r = copy.deepcopy(good); change(r); p.write_text(json.dumps(r)); self.assertRaisesRegex(Invalid, 'STUDY_REGISTRATION_' + error, R.registered, p)
            with mock.patch.object(R, 'measure', side_effect=AssertionError('ran')), mock.patch.object(R, 'plan', side_effect=AssertionError('ran')):       # should the refusal ever fail, no registered claim is run by a test
                self.assertRaisesRegex(Invalid, 'STUDY_REGISTRATION', R.main, ['--part', 'heldout', '--out', str(Path(d) / 'x')]); self.assertFalse((Path(d) / 'x').exists())
        with mock.patch.object(R.Y, 'known_claims', lambda: {good['design']['plan'][7]['claim_sha256']}): self.assertRaisesRegex(Invalid, 'STUDY_CLAIM_KNOWN', R.registration)


class Rows(unittest.TestCase):
    def test_a_claim_through_the_commands(self):
        x = next(x for x in R.plan('explore') if x['n'] == 2); quiet = io.StringIO()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(R, 'plan', lambda part: [x]):
            d = Path(d)
            with contextlib.redirect_stdout(quiet): R.main(['--part', 'explore', '--out', str(d / 'rows')])
            R.main(['--part', 'evaluate', '--of', 'explore', '--rows', str(d / 'rows'), '--out', str(d / 'eval')]); z = json.loads((d / 'eval').read_text()); self.assertEqual((z['counted'], z['missing'], z['outside'], z['both']), (1, [], [], 1)); self.assertEqual(set(z['hypotheses'].values()), {'NOT_FALSIFIED'})
            row = json.loads((d / 'rows').read_text().splitlines()[1])
            self.assertEqual(R.evaluate([row, row], 'explore')['counted'], 0); self.assertEqual(R.evaluate([{**row, 'claim': {**row['claim'], 'budget': 63}}], 'explore')['counted'], 0)          # twice, or another claim
            bad = copy.deepcopy(row); bad['runs']['planned']['certificate']['interval'][0] = '-1'; self.assertEqual(R.evaluate([bad], 'explore')['hypotheses']['R2'], 'FALSIFIED')
            for why, verdict in (('EPOCH_1:Invalid:WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT', 'NOT_FALSIFIED'), ('NOT_REPRODUCED', 'FALSIFIED')):
                lost = copy.deepcopy(row); lost['runs']['planned'] = dict(status='FAILED', reason='FAILED:Invalid', diagnosis=why); z = R.evaluate([lost], 'explore')['hypotheses']; self.assertEqual((z['R1'], z['R2']), ('FALSIFIED', verdict))
            head = json.loads((d / 'rows').read_text().splitlines()[0]); head['code_sha256']['a17g4_range.py'] = '0' * 64; (d / 'old').write_text(json.dumps(head) + '\n' + json.dumps(row) + '\n'); self.assertRaisesRegex(Invalid, 'STUDY_HEADER', R.main, ['--part', 'evaluate', '--of', 'explore', '--rows', str(d / 'old'), '--out', str(d / 'e2')])


def rows(s): return [json.loads(x) for x in gzip.decompress((ROOT / f'A17g4_RANGE{s}.jsonl.gz').read_bytes()).splitlines()]
def evaluation(s): return json.loads((ROOT / f'A17g4_RANGE_EVALUATION{s}.json').read_text())


SAMPLES = (('', 'first', dict(R1='NOT_FALSIFIED', R2='NOT_FALSIFIED', R3='NOT_FALSIFIED')), ('_2', 'heldout', dict(R1='FALSIFIED', R2='NOT_FALSIFIED', R3='NOT_FALSIFIED')))


class Stored(unittest.TestCase):
    """Both samples. A17g4_RANGE*.* belongs to the program of round 4, *_2 to the one that is delivered."""
    def test_belong_together(self):
        for s, _, _ in SAMPLES:
            name = ROOT / f'A17g4_RANGE_PREREGISTRATION{s}.json'; reg = json.loads(name.read_text()); z = evaluation(s); x = rows(s); heads = [v for v in x if v['schema'] == R.HEADER]; data = [v for v in x if v['schema'] == R.ROW]
            with self.subTest(name.name):
                self.assertEqual(len(heads) + len(data), len(x)); self.assertEqual({v['registration_sha256'] for v in heads}, {sha(name.read_bytes())}); self.assertTrue(all(v['code_sha256'] == reg['code_sha256'] and v['started_utc'] >= reg['written_utc'] for v in heads)); self.assertEqual((z['headers'], z['code_sha256']), (heads, reg['code_sha256']))
                self.assertEqual({v['label']: sha(canonical(v['claim'])) for v in data}, {v['label']: v['claim_sha256'] for v in reg['design']['plan']}); self.assertEqual((len(data), z['counted'], z['missing'], z['outside']), (400, 400, [], [])); f = ROOT / f'A17g4_RANGE{s}.jsonl.gz'; self.assertEqual(z['files'], [dict(file=f.name, sha256=sha(f.read_bytes()))])

    def test_verdicts_follow_from_the_facts(self):
        for s, part, verdict in SAMPLES: z = evaluation(s); v = R.judge({x['label']: x for x in z['facts']}, [x['label'] for x in R.plan(part)]); self.assertEqual({k: z[k] for k in v}, R.plain(v)); self.assertEqual(z['hypotheses'], verdict)

    def test_the_lost_claim(self):
        """R1 fell by one claim: the search took 2 s, but the numbers are so long that the second verifier needs 2.6 times as long for a call as the forecast assumes."""
        self.assertEqual(evaluation('_2')['lost'], ['second-043-shifted8-44']); x = next(v for v in rows('_2') if v.get('label') == 'second-043-shifted8-44')['runs']; why = x['planned']['diagnosis']; self.assertEqual(why, 'NOT_REPRODUCED:CPU_US:3959952:OF:4000000'); self.assertTrue(R.Y.limit(why)); self.assertEqual(x['delivered']['status'], 'COMPLETE')

    def test_facts_follow_from_the_rows(self):
        """Every tenth row and each one with a run that did not complete is verified again, with both verifiers."""
        for s, _, _ in SAMPLES:
            facts = {x['label']: x for x in evaluation(s)['facts']}; x = [v for v in rows(s) if v['schema'] == R.ROW]
            for v in [*x[::10], *(v for v in x if any(r['status'] != 'COMPLETE' for r in v['runs'].values()))]:
                with self.subTest(v['label']): self.assertEqual(R.plain(R.inspect(v)), facts[v['label']])

    def test_registration_2(self):
        p = ROOT / 'A17g4_RANGE_PREREGISTRATION_2.json'; r = json.loads(p.read_text()); self.assertEqual(R.registered(p), sha(p.read_bytes())); self.assertEqual((r['hypotheses'], r['power']), (R.plain(R.HYPOTHESES), R.plain(R.power()))); self.assertEqual(len(r['design']['plan']), 400)


if __name__ == '__main__': unittest.main()
