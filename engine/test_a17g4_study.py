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
        p = Y.plan('heldout'); used = {f for m in (Y.O, Y.T) for x in ('EXPLORATION', 'ROUND1', 'ROUND2', 'HELDOUT') for f in getattr(m, x, {}).get('families', ())} | {f for x in (Y.ROUND1, Y.ROUND2, Y.ROUND3, Y.ROUND4, Y.SCALED) for f in x['families']}
        import a17g2k_study as K
        self.assertEqual(len({Y.label(x) for x in p}), 160); self.assertFalse(set(Y.HELDOUT['families']) & (used | set(K.HELDOUT['families']))); [parse(x['claim']) for x in p]; self.assertEqual(len({canonical(x['claim']['matrix']) for x in p}), 32)

    def test_scaled_and_as_written(self):
        """Every study before had matrices with a Gershgorin radius of at most 2 around 0. Since round 3 half of the families are used as they are."""
        size = lambda x: max(sum(abs(F(v)) for z in r for v in z) for r in x['claim']['matrix']); big = {}; one = lambda part, k: next(x['claim'] for x in Y.plan(part) if Y.label(x) == k)
        for part in ('round1', 'round2', 'round3', 'round4', 'scaled', 'heldout'):
            for x in Y.plan(part): big[x['family']] = max(size(x), big.get(x['family'], 0))
        self.assertEqual({f for f, v in big.items() if v >= 1000 or v < F(1, 10 ** 20)}, set(Y.UNSCALED)); self.assertLess(max(v for f, v in big.items() if f not in Y.UNSCALED), 5); self.assertEqual([len(set(Y.UNSCALED) & set(p['families'])) for p in (Y.ROUND3, Y.ROUND4, Y.HELDOUT)], [4, 4, 4])
        x = one('round3', 'rates-3-shifted'); self.assertEqual(x['matrix'][2], [['0', '0'], ['10', '0'], ['-5', '0']]); self.assertEqual(x['domain'], ['-13/10', '17/10', '-23/14', '19/14'])
        x = one('round4', 'far-2-few'); self.assertEqual(x['domain'], ['1111111084/9', '1111111120/9', '-10864197552/11', '-10864197508/11']); self.assertLess(max(abs(F(x['matrix'][i][i][k]) - c) for i in (0, 1) for k, c in enumerate(Y.PLACE['far'])), 2)
        x = one('round4', 'dwarf-3-narrow'); self.assertEqual((x['epsilon'], x['domain'][1]), ('1/2' + '0' * 30, '1/1' + '0' * 30))
        x = one('heldout', 'remote-2-narrow'); self.assertEqual([F(v) for v in x['domain']], [-10 ** 9 - F(1, 10 ** 12), -10 ** 9 + F(1, 10 ** 12), 271828182 - F(1, 10 ** 12), 271828182 + F(1, 10 ** 12)])
        self.assertEqual({f: sum(Y.boundary(x) for x in Y.plan('heldout') if x['family'] == f) for f in Y.UNSCALED[-4:]}, dict.fromkeys(Y.UNSCALED[-4:], 20))
        self.assertEqual([Y.boundary(next(x for x in Y.plan('round3') if Y.label(x) == k)) for k in ('spawners-2-wide', 'spawners-3-wide')], [True, False])

    def test_registration_refuses(self):
        with mock.patch.object(Y, 'known_claims', return_value={sha(canonical(Y.plan('heldout')[7]['claim']))}): self.assertRaisesRegex(Invalid, 'STUDY_CLAIM_KNOWN', Y.registration, [])
        twice = Y.plan('heldout')[:2] * 2
        with mock.patch.object(Y, 'known_claims', return_value=set()), mock.patch.object(Y, 'plan', return_value=twice): self.assertRaisesRegex(Invalid, 'STUDY_CLAIM_TWICE', Y.registration, [])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'r'; d0 = Y.plain(Y.design('heldout')); r = dict(schema=Y.REGISTRATION, design=d0, design_sha256=sha(canonical(d0)), code_sha256=Y.code()); p.write_text(json.dumps(r)); self.assertEqual(Y.registered(p), sha(p.read_bytes()))
            for change, code in ((dict(code_sha256={}), 'CODE'), (dict(design={}), 'DESIGN'), (dict(schema='x'), 'DESIGN'), (dict(design_sha256='x'), 'DESIGN')): p.write_text(json.dumps({**r, **change})); self.assertRaisesRegex(Invalid, 'STUDY_REGISTRATION_' + code, Y.registered, p)


class Commands(unittest.TestCase):
    def test_no_heldout_run_without_a_registration(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(Y, 'measure', side_effect=AssertionError('ran')):
            out = Path(d) / 'x'; (Path(d) / 'r').write_text('{}')
            self.assertRaisesRegex(Invalid, 'STUDY_REGISTRATION$', Y.main, ['--part', 'heldout', '--out', str(out)]); self.assertRaisesRegex(Invalid, 'STUDY_REGISTRATION_DESIGN', Y.main, ['--part', 'heldout', '--out', str(out), '--registration', str(Path(d) / 'r')]); self.assertFalse(out.exists())
            for x in ('0/4', '5/4'): self.assertRaisesRegex(Invalid, 'STUDY_SHARD', Y.main, ['--part', 'explore', '--out', str(out), '--shard', x])
            self.assertRaisesRegex(Invalid, 'STUDY_ROWS', Y.main, ['--part', 'evaluate', '--out', str(out)])

    def test_rows_are_complete_lines_below_their_header(self):
        head = dict(schema=Y.HEADER, code_sha256=Y.code()); row = dict(schema=Y.ROW, label='x'); line = lambda *x: b''.join(canonical(v) + b'\n' for v in x)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'a'; z = Path(d) / 'b.gz'; p.write_bytes(line(head, row)); z.write_bytes(gzip.compress(line(head, row, head, row))); self.assertEqual(Y.load_rows([p, z]), ([head] * 3, [row] * 3))
            for data, code in ((line(head, row)[:-1], 'TORN'), (line(head) + canonical(row)[:9], 'TORN'), (line(row, head), 'HEADER'), (line({**head, 'code_sha256': {}}, row), 'HEADER'), (line(head, row, {**head, 'code_sha256': {}}), 'HEADER')): p.write_bytes(data); self.assertRaisesRegex(Invalid, 'STUDY_' + code, Y.load_rows, [p])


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

    def test_cells_that_contradict(self):
        """Certificates of two plans that both verifiers accept and that disagree on a cell. This needs broken verifiers: here they accept everything."""
        r = copy.deepcopy(self.row); x = r['runs']['planned']; c = x['certificate']; ask = lambda o, c: dict(interval=c['interval'])
        with mock.patch.object(Y.V, 'verify', ask), mock.patch.object(Y.I, 'verify', ask):
            self.assertEqual(Y.inspect(r)['conflicts'], 0); cell = next(v for v in c['leaves'] if v['proof']['tag'] == 'INSIDE'); cell['proof'] = dict(tag='OUTSIDE', method='AFFINE'); c['digest'] = Y.V.identity(c); x['answer'] = dict(digest=c['digest'], tags=Y.tags([v['path'], v['proof']['tag']] for v in c['leaves'])); f = Y.inspect(r)
        self.assertEqual(f['rejected'], []); self.assertGreater(f['conflicts'], 0); self.assertEqual(Y.judge({f['label']: f}, [f['label']], {f['label']: 'x'})['H2'], 'FALSIFIED')

    def test_an_exit_status_is_enough_to_fail(self):
        real = Y.subprocess.run
        def run(*a, **k): p = real(*a, **k); p.returncode = p.returncode or 2 * (str(a[0][-2]).endswith('plan')); return p
        with mock.patch.object(Y.subprocess, 'run', run), mock.patch.object(Y, 'diagnose', return_value='NO_ANSWER'): r = Y.attempt(self.x['claim'], 'delivered'); self.assertEqual((r['exit'], r['status'], r['epochs'], 'certificate' in r), (2, 'FAILED', ['COMMITTED'], False))

    def test_a_plan_that_fails_is_a_row(self):
        """A limit of the job stops the run; the row says so, names the reason and holds no certificate."""
        x = next(x for x in Y.plan('explore') if Y.label(x) == 'dense-8-narrow'); r = Y.attempt(x['claim'], 'delivered'); self.assertEqual((r['status'], 'certificate' in r, r['epochs']), ('FAILED', False, [])); self.assertEqual(r['diagnosis'], 'EPOCH_1:Invalid:WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT'); self.assertTrue(Y.limit(r['diagnosis']))
        why = Y.diagnose(self.x['claim'], 'planned'); self.assertRegex(why, r'^NOT_REPRODUCED:CPU_US:[0-9]+:OF:4000000$'); self.assertFalse(Y.limit(why))

    def test_time_that_was_close_to_the_limit(self):
        """Round 4 lost a delivered plan by its CPU time and could not name the reason, because the repeated job completed. 1.7 times its time is what the first one may have needed."""
        self.assertEqual([Y.limit(f'NOT_REPRODUCED:CPU_US:{t}:OF:4000000') for t in (100000, 2352941, 2352942, 3900000)], [False, False, True, True]); self.assertFalse(Y.limit('NOT_REPRODUCED')); self.assertTrue(Y.limit('EPOCH_2:Invalid:WORKER_ERROR:-9:'))
        old = {x['label']: x for x in rows('A17g4_HELDOUT_4.jsonl.gz') if x['schema'] == Y.ROW}; x = old['hatano-5-wide']; cpu = x['runs']['delivered']['cpu_us']; self.assertGreater(cpu['generate'], 9 * cpu['verify']); self.assertGreater(int(Y.diagnose(x['claim'], 'delivered').split(':')[2]), 3 * cpu['verify'])        # the slowest worker counts
        old = old['giant-8-few']; self.assertEqual(Y.inspect(old)['rejected'], ['delivered_long'])        # the verdict of round 4 stays

    def test_the_diagnosis_reaches_the_audits(self):
        """In round 1 a third epoch was stopped by the audit that follows it, and the diagnosis of that time did not run the audits."""
        x = next(x for x in Y.plan('round1') if Y.label(x) == 'tournament-8-coarse'); why = Y.diagnose(x['claim'], 'delivered_long'); self.assertEqual(why, 'EPOCH_3:Invalid:AUDIT_WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT'); self.assertTrue(Y.limit(why))


def rows(name): return [json.loads(x) for x in gzip.decompress((ROOT / name).read_bytes()).splitlines()]
def file(name): return json.loads((ROOT / name).read_text())
ROUNDS = ((1, 'round1', 'A17g4_PREREGISTRATION.json'), (2, 'round2', 'A17g4_PREREGISTRATION_2.json'), (3, 'round3', 'A17g4_PREREGISTRATION_3.json'), (4, 'round4', 'A17g4_PREREGISTRATION_4.json'), (5, 'heldout', 'A17g4_PREREGISTRATION_5.json'))
VERDICTS = {1: dict(H1='FALSIFIED', H2='FALSIFIED', H3='INCONCLUSIVE', H4='NOT_FALSIFIED', H5='NOT_FALSIFIED'), 2: dict.fromkeys(ALL, 'NOT_FALSIFIED'), 3: dict.fromkeys(ALL, 'NOT_FALSIFIED'), 4: {**dict.fromkeys(ALL, 'NOT_FALSIFIED'), 'H2': 'FALSIFIED'}, 5: dict.fromkeys(ALL, 'NOT_FALSIFIED')}


class Stored(unittest.TestCase):
    """The files of the rounds. Each was evaluated by the code of its own commit, which its digests name; the rules are the present ones."""
    def test_belong_together(self):
        for i, part, name in ROUNDS:
            with self.subTest(round=i):
                reg = file(name); z = file(f'A17g4_EVALUATION_{i}.json'); x = rows(f'A17g4_HELDOUT_{i}.jsonl.gz'); heads = [v for v in x if v['schema'] == Y.HEADER]; data = [v for v in x if v['schema'] == Y.ROW]; self.assertEqual(len(heads) + len(data), len(x))
                self.assertEqual({v['registration_sha256'] for v in heads}, {sha((ROOT / name).read_bytes())}); self.assertEqual(z['headers'], heads); self.assertTrue(all(v['code_sha256'] == reg['code_sha256'] and v['started_utc'] >= reg['written_utc'] for v in [*heads])); self.assertEqual(z['code_sha256'], reg['code_sha256'])
                self.assertEqual(z['files'], [dict(file=f'A17g4_HELDOUT_{i}.jsonl.gz', sha256=sha((ROOT / f'A17g4_HELDOUT_{i}.jsonl.gz').read_bytes()))]); self.assertEqual(reg['design'], Y.plain(Y.design(part))); self.assertEqual(reg['design_sha256'], sha(canonical(reg['design'])))
                self.assertEqual({v['label']: sha(canonical(v['claim'])) for v in data}, {v['label']: v['claim_sha256'] for v in reg['design']['plan']}); self.assertEqual((len(data), z['counted'], z['missing'], z['outside']), (160, 160, [], []))
                for k in reg['known']: self.assertEqual(k['sha256'], sha((ROOT / k['file']).read_bytes()))

    def test_registration_5(self):
        name = 'A17g4_PREREGISTRATION_5.json'; reg = file(name); self.assertEqual(Y.registered(ROOT / name), sha((ROOT / name).read_bytes())); self.assertEqual(reg['hypotheses'], list(Y.HYPOTHESES)); self.assertEqual(reg['power'], Y.power())
        self.assertEqual([file(n)['hypotheses'] for _, _, n in ROUNDS[:4]], [reg['hypotheses']] * 4); self.assertEqual(reg['known'], Y.files([k['file'] for k in reg['known']])); self.assertEqual({k['file'] for k in reg['known']}, set(Y.BEFORE)); self.assertEqual(sum(reg['boundary'].values()), 160)

    def test_verdicts_follow_from_the_facts(self):
        for i, part, _ in ROUNDS:
            z = file(f'A17g4_EVALUATION_{i}.json'); family = {Y.label(x): x['family'] for x in Y.plan(part)}; facts = {x['label']: x for x in z['facts']}; self.assertEqual(z['hypotheses'], VERDICTS[i]); self.assertEqual(Y.judge(facts, list(family), family), VERDICTS[i]); self.assertEqual(z['total'], Y.plain(Y.totals(z['facts'])))
            if i == 5: self.assertEqual(z['shares'], Y.plain(Y.shares(z['facts'])))                                 # new in round 5

    def test_facts_follow_from_the_rows(self):
        """Every tenth row and each row with a run that did not complete is verified again, with both verifiers."""
        for i, _, _ in ROUNDS:
            facts = {x['label']: x for x in file(f'A17g4_EVALUATION_{i}.json')['facts']}; x = [v for v in rows(f'A17g4_HELDOUT_{i}.jsonl.gz') if v['schema'] == Y.ROW]; bad = [v for v in x if any(r['status'] != 'COMPLETE' for r in v['runs'].values())]
            for v in [*x[::10], *bad[:4], *(v for v in bad if v['runs']['planned']['status'] != 'COMPLETE' or v['label'] == 'tournament-8-coarse')]:
                with self.subTest(v['label'], round=i): self.assertEqual(Y.plain(Y.inspect(v)), facts[v['label']])

    def test_a_certificate_comes_out_again(self):
        """The same certificate from the same probes. The count of calls may differ by a few: see 'The count of calls' in A17g4_AUDIT.md."""
        x = {v['label']: v for v in rows('A17g4_HELDOUT_5.jsonl.gz') if v['schema'] == Y.ROW}
        for k in ('remote-3-wide', 'columns-5-coarse', 'webgraph-2-few'):
            r = Y.attempt(x[k]['claim'], 'planned'); old = x[k]['runs']['planned']; self.assertEqual((r['certificate'], r['probes']), (old['certificate'], old['probes'])); self.assertTrue(all(abs(r['calls'][v] - old['calls'][v]) <= 100 for v in Y.ROLES))

    def test_revisit(self):
        """What each correction did to the claims known at that time: what was lost is there, and no claim is wider than before but one.
        That one is helmholtz-8-narrow. The search stops where its forecast says that a verifier may run out of time, and the forecast is lower on a loaded host. Alone, the same program gives the old width."""
        wide = lambda c: F(c['interval'][1]) - F(c['interval'][0]); old = {(r['label'], sha(canonical(r['claim']))): r for f in Y.STORED for r in rows(f) if 'runs' in r}
        wider = []
        for name, claims, other, files in (('A17g4_REVISIT.json', 240, 1, Y.STORED[:2]), ('A17g4_REVISIT_2.json', 480, 8, Y.STORED[:4]), ('A17g4_REVISIT_3.json', 640, 15, Y.STORED[:5]), ('A17g4_REVISIT_4.json', 1200, 40, Y.STORED)):
            z = file(name); failed = [x for x in z['other'] if x['now']['status'] != 'COMPLETE']; self.assertEqual((z['claims'], z['complete'], z['same'], len(z['other']), len(failed)), (claims, claims - len(failed), claims - other, other, 5 if claims == 1200 else 0)); self.assertEqual(z['files'], Y.files(files)); lost = []
            for x in z['other']:
                with self.subTest(name, label=x['label']):
                    before = old[x['label'], sha(canonical(x['claim']))]['runs']['planned']; self.assertEqual({k: before[k] for k in x['before']}, x['before'])
                    if x in failed: self.assertTrue(x['before']['diagnosis'].endswith('ARITHMETIC_BIT_BOUND') and x['now']['diagnosis'].endswith('ARITHMETIC_BIT_BOUND')); continue        # numbers too long for either profile
                    c = x['now']['certificate']; self.assertEqual(Y.V.verify(x['claim'], c)['interval'], Y.I.verify(x['claim'], c)['interval'])
                    if 'certificate' in x['before']: wider += [x['label']] * (wide(c) > wide(x['before']['certificate']))
                    else: lost.append(x['label']); self.assertLessEqual(x['now']['calls']['generate'], 2000000 - 15000)
            self.assertEqual(lost, ['tournament-8-narrow'])
        self.assertEqual(wider, ['helmholtz-8-narrow'])
        for a, b in (('', 2), ('_2', 3), ('_3', 4), ('_4', 5)):
            x, y = file(f'A17g4_REVISIT{a}.json')['code_sha256'], file(f'A17g4_PREREGISTRATION_{b}.json')['code_sha256']
            if b == 5: self.assertNotEqual(x.pop('a17g4_study.py'), y.pop('a17g4_study.py'))        # the list BEFORE was written after this run; the search is the same
            self.assertEqual(x, y)


if __name__ == '__main__': unittest.main()
