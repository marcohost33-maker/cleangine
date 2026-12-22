"""Tests of the corrected evaluation (a17g2g_recheck): every hypothesis is forced to fail once, and
missing evidence never improves a verdict."""
import contextlib, copy, io, itertools, json, sys, tempfile, unittest
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch
import a17g2g_recheck as R
import a17g2g_study as S
import a17g2g_union as U
from cg_contract import Invalid, sha
from test_a17g2g import box, claim, diag, raises
from test_a17g2g_ceiling import norms

ROOT = Path(__file__).resolve().parent
RAW = (ROOT / 'A17g2g_HELDOUT.json').read_bytes()
ALL = {f'H{i}' for i in range(1, 8)}


def verdicts(report): return {h: v['corrected'] for h, v in report['hypotheses'].items()}


class Recheck(unittest.TestCase):
    def setUp(self): self.x = json.loads(RAW)
    def diagonal(self): return next(r for r in self.x['rows'] if r['witness'] and r['witness']['leaves'])

    def test_stored_report_is_reproduced_and_changes_no_verdict(self):
        x = json.loads((ROOT / 'A17g2g_RECHECK.json').read_text()); r = R.recheck(self.x); self.assertEqual(x['report'], json.loads(json.dumps(r)))
        self.assertEqual((r['planned'], r['read_in_full'], r['withheld'], r['changed']), (42, 42, [], [])); self.assertEqual(r['witness'], dict(offered=285, accepted=15, rejected=0, conflicts=0, leaves_equal_stored=True, runs_compared_with_stored=42))
        self.assertEqual(verdicts(r), dict.fromkeys(ALL, 'NOT_FALSIFIED')); self.assertEqual(x['heldout_sha256'], sha(RAW))
        for n, h in x['code_sha256'].items(): self.assertEqual(h, sha((ROOT / n).read_bytes()), n)
        self.assertEqual((x['deviation']['defect_class'], x['deviation']['engine_runs']), ('A', 0))

    def test_accepted_leaves_hold_in_arithmetic_that_shares_no_engine_code(self):
        n = 0
        for r in self.x['rows']:
            f, problems = R.read(r, self.x['references'][r['reference']]); self.assertEqual(problems, [])
            for w in f['leaves']:
                v = [tuple(map(F, z)) for z in w['leaf']['witness']]; b = [F(t) for t in r['cells'][w['index']]['box']]; e2 = F(r['claim']['epsilon']) ** 2
                for z in ((b[0], b[2]), (b[0], b[3]), (b[1], b[2]), (b[1], b[3])): a, m = norms(r['claim']['matrix'], v, z); self.assertLessEqual(a, e2 * m)
                n += 1
        self.assertEqual(n, 15)

    def test_a_rejected_leaf_falsifies_h5_where_the_registered_rule_loses_the_run(self):
        with patch.object(U, '_simplest_square', lambda *a: F(50)): r = R.recheck(self.x)
        self.assertGreater(r['witness']['rejected'], 0); self.assertEqual(verdicts(r)['H5'], 'FALSIFIED'); self.assertEqual(r['changed'], ['H5'])
        self.assertEqual((r['withheld'], r['witness']['leaves_equal_stored']), ([], False))

    def test_a_real_failed_analysis_of_the_registered_runner_is_recovered(self):
        """One engine run through the registered runner with a forced bad leaf, then its own output file."""
        m = S.HELDOUT[0]; i = next(i for i, r in enumerate(self.x['rows']) if r['model'] == m['label'] and (r['epochs'], r['work']) == (1, 33) and r['witness']['leaves'])
        models = (dict(m, domains=[self.x['rows'][i]['domain']]),)
        with patch.object(S, 'PROFILES', ((1, 33),)):
            with patch.object(U, '_simplest_square', lambda *a: F(50)):
                rows, refs = S.series(models, lambda s: None); self.assertEqual(rows[0]['analysis_error'], 'Invalid:FALSE_VECTOR'); self.assertNotIn('witness', rows[0])
                x = json.loads(json.dumps(dict(schema=S.SCHEMA, part='heldout', rows=rows, references=refs, hypotheses=S.evaluate(S.summary(rows, refs))))); r = R.recheck(x, models)
            self.assertEqual((x['hypotheses']['H5'], verdicts(r)['H5'], r['read_in_full'], r['witness']['rejected'] > 0, r['witness']['runs_compared_with_stored']), ('INCONCLUSIVE', 'FALSIFIED', 1, True, 0))
            r = R.recheck(x, models); self.assertEqual((verdicts(r)['H5'], verdicts(r)['H1'], r['withheld']), ('NOT_FALSIFIED', 'NOT_FALSIFIED', []))        # same file, sound leaves

    def test_any_missing_field_is_survived_and_never_helps(self):
        rank = dict(FALSIFIED=0, INCONCLUSIVE=1, NOT_FALSIFIED=2); real = U.audit; cells = [r['cells'] for r in self.x['rows']]
        i = next(i for i, c in enumerate(cells) if cells.count(c) == 1 and self.x['rows'][i]['witness']); row = self.x['rows'][i]; mine = row['cells']; needed = {'claim', 'cells', 'status'}
        def audit(c, cells): x = copy.deepcopy(real(c, cells)); x['violations'] += [0] * (cells == mine); return x
        for k in sorted(set(row) - {'model', 'domain', 'epochs', 'work'}):
            x = json.loads(RAW); del x['rows'][i][k]; r = R.recheck(x); self.assertTrue(all(rank[v['corrected']] <= rank[v['registered']] for v in r['hypotheses'].values()), k)
            self.assertEqual(bool(r['withheld']), k in needed | {'interval'}, k)
            with patch.object(U, 'audit', audit): self.assertEqual(verdicts(R.recheck(x))['H1'], 'INCONCLUSIVE' if k in needed else 'FALSIFIED', k)
        for k in S.REFERENCES:
            x = json.loads(RAW); del x['references'][row['reference']][k]; self.assertEqual(R.recheck(x)['withheld'], [], k)
            x['references'][row['reference']][k] = ['1', 'x']; r = R.recheck(x); self.assertTrue(r['withheld'][0]['reasons'][0].startswith('REFERENCE_' + k)); self.assertEqual(verdicts(r)['H2'], 'INCONCLUSIVE')

    def test_every_rejection_reason_counts_and_other_errors_do_not_pass_as_rejections(self):
        c = claim(diag('0', '7/4'), ['0', '1', '0', '1']); b = box('0', '1/4', '0', '1/4')
        for reason in R.REJECTED:
            def bad(*a, reason=reason): raise Invalid(reason)
            with patch.object(U, 'pair_witness', bad): self.assertEqual(R.attempt(c, b), ('REJECTED', reason))
        def other(*a): raise Invalid('UNION_PAIR_RADIUS')
        with patch.object(U, 'pair_witness', other):
            raises(self, 'UNION_PAIR_RADIUS', R.attempt, c, b)
            r = R.recheck(self.x); self.assertEqual(r['witness']['rejected'], 0); self.assertEqual(verdicts(r)['H5'], 'INCONCLUSIVE'); self.assertTrue(all(w['reasons'][0].endswith('Invalid:UNION_PAIR_RADIUS') for w in r['withheld']))
            self.assertEqual(verdicts(r)['H4'], 'NOT_FALSIFIED')

    def test_each_hypothesis_can_be_falsified(self):
        real = U.audit
        def forced(change):
            def audit(*a): x = copy.deepcopy(real(*a)); change(x); return x
            with patch.object(U, 'audit', audit): return {h for h, v in verdicts(R.recheck(self.x)).items() if v == 'FALSIFIED'}
        def none(*keys): return lambda x: x['unknown_by_class'].update(dict.fromkeys(keys, '0'))
        self.assertEqual(forced(lambda x: x['violations'].append(0)), {'H1'})
        self.assertEqual(forced(lambda x: x['certified']['INSIDE_JOINT'].update(cells=1)), {'H3'})
        self.assertEqual(forced(none('INSIDE_JOINT')), {'H4'}); self.assertEqual(forced(none('INSIDE_ONE', 'OUTSIDE')), {'H7'})
        for k in R.OPEN: self.assertEqual(forced(lambda x: x['unknown_by_class'].update({k: '1/8'})), {'H6'})
        self.assertEqual(forced(lambda x: x.update(classes=['OUTSIDE'] * len(x['classes']))), {'H5'})                                       # an accepted leaf on a cell outside
        for k in S.REFERENCES:
            y = json.loads(RAW)
            for v in y['references'].values():
                if v[k] is not None: v[k] = ['1000', '1001']
            self.assertEqual({h for h, v in verdicts(R.recheck(y)).items() if v == 'FALSIFIED'}, {'H2'}, k)

    def test_references_that_exclude_each_other_falsify_h2(self):
        key = self.x['rows'][0]['reference']; ref = self.x['references'][key]; lo, hi = map(F, self.x['rows'][0]['interval']); m = (lo + hi) / 2; d = (hi - lo) / 100
        for k in S.REFERENCES: ref[k] = None
        ref['strips'] = [str(lo), str(m - d)]; ref['slices'] = [str(m + d), str(hi)]
        self.assertEqual(verdicts(R.recheck(self.x))['H2'], 'FALSIFIED')

    def test_a_missing_or_broken_run_blocks_universal_claims_only(self):
        def missing(x): del x['rows'][0]
        def status(x): x['rows'][0]['status'] = 'TIMEOUT'
        def interval(x): x['rows'][0]['interval'][0] = '0'
        def cells(x): x['rows'][0]['cells'][0]['box'] = ['0', '0', '0', '0']
        def reference(x): x['references'][x['rows'][0]['reference']].update(dict.fromkeys(S.REFERENCES))
        for f in (missing, status, interval, cells, reference):
            x = json.loads(RAW); f(x); r = R.recheck(x); self.assertTrue(r['withheld'], f.__name__); self.assertLess(r['read_in_full'], 42)
            self.assertEqual(verdicts(r), {h: 'NOT_FALSIFIED' if h in ('H4', 'H7') else 'INCONCLUSIVE' for h in ALL}, f.__name__)
        x = json.loads(RAW); x['rows'] = []; self.assertEqual(verdicts(R.recheck(x)), dict.fromkeys(ALL, 'INCONCLUSIVE'))

    def test_existence_claims_are_not_falsified_by_missing_runs(self):
        with patch.object(U, 'audit', lambda *a, real=U.audit: (lambda x: (x['unknown_by_class'].update(dict.fromkeys(U.CLASSES, '0')), x)[1])(copy.deepcopy(real(*a)))):
            self.assertEqual([verdicts(R.recheck(self.x))[h] for h in ('H4', 'H7')], ['FALSIFIED'] * 2)
            del self.x['rows'][0]; self.assertEqual([verdicts(R.recheck(self.x))[h] for h in ('H4', 'H7')], ['INCONCLUSIVE'] * 2)

    def test_a_counterexample_survives_a_second_fault_in_the_same_run(self):
        real = U.audit; row = self.diagonal(); row['interval'][0] = '0'; mine = sha(json.dumps(row['cells']).encode())
        def audit(c, cells):
            x = copy.deepcopy(real(c, cells))
            if sha(json.dumps(cells).encode()) == mine: x['violations'].append(0); x['classes'][0] = 'UNDECIDED'
            return x
        with patch.object(U, 'audit', audit): r = R.recheck(self.x)
        self.assertEqual(r['withheld'][0]['reasons'], ['INTERVAL', 'UNDECIDED_CELLS']); self.assertEqual(verdicts(r)['H1'], 'FALSIFIED'); self.assertEqual(verdicts(r)['H3'], 'INCONCLUSIVE')

    def test_reported_and_recomputed_interval_are_judged_each(self):
        def cells(x): x['rows'][0]['cells'][0]['box'] = ['0', '0', '0', '0']
        for change, reasons in ((lambda x: None, 1), (cells, 1)):                               # readable cells, unreadable cells
            for bad in (['1000', '1001'], ['0', '1/1000']):
                x = json.loads(RAW); x['rows'][0]['interval'] = bad; change(x); r = R.recheck(x); self.assertEqual(len(r['withheld'][0]['reasons']), reasons)
                self.assertEqual({h for h, v in verdicts(r).items() if v == 'FALSIFIED'}, {'H2'}); self.assertEqual(verdicts(r)['H1'], 'INCONCLUSIVE')
        real = U.audit; first = self.x['rows'][0]['cells']
        def audit(c, cells): x = copy.deepcopy(real(c, cells)); x['interval'] = ['1000', '1001'] if cells == first else x['interval']; return x
        with patch.object(U, 'audit', audit): self.assertEqual(verdicts(R.recheck(self.x))['H2'], 'FALSIFIED')
        for bad in (None, ['1'], ['x', 'y'], ['2', '1']):
            x = json.loads(RAW); x['rows'][0]['interval'] = bad; r = R.recheck(x); self.assertTrue(r['withheld'][0]['reasons'][0].startswith('REPORTED_INTERVAL:')); self.assertEqual(verdicts(r)['H2'], 'INCONCLUSIVE')

    def test_runs_are_bound_to_the_design(self):
        a = self.x['rows'][0]; b = next(r for r in self.x['rows'] if r['model'] != a['model'] and (r['epochs'], r['work']) == (a['epochs'], a['work']))
        a.update(claim=b['claim'], cells=b['cells'], interval=b['interval'], reference=b['reference']); r = R.recheck(self.x)                         # a sound run under another name
        self.assertEqual(r['withheld'][0]['reasons'], ['Invalid:CLAIM_NOT_IN_DESIGN']); self.assertEqual(verdicts(r)['H1'], 'INCONCLUSIVE')
        x = json.loads(RAW); x['rows'][0]['claim']['epsilon'] = '1/2'; self.assertTrue(R.recheck(x)['withheld'])
        x = json.loads(RAW); x['rows'][0]['reference'] = b['reference']; self.assertEqual(R.recheck(x)['withheld'], [])                                  # the design names the reference, not the row

    def test_a_foreign_claim_gives_no_facts_for_or_against(self):
        for r in self.x['rows']:
            if not r['witness']: r['status'] = 'TIMEOUT'                                                                                         # no Jordan run left
        r = self.diagonal(); r['claim'] = dict(r['claim'], matrix=S.matrix((('J', '0', '0', '100'),))); r['cells'] = [dict(tag='UNKNOWN', box=r['domain'])]
        self.assertEqual(verdicts(R.recheck(self.x))['H7'], 'INCONCLUSIVE')
        r['cells'] = [dict(tag='OUTSIDE', box=r['domain'])]; r['interval'] = ['1000', '1001']; got = verdicts(R.recheck(self.x)); self.assertEqual((got['H1'], got['H2']), ('INCONCLUSIVE',) * 2)

    def test_an_undecided_class_refutes_nothing(self):
        d = F(1, 2 ** 60); b = [str(t) for t in (-d / 2, d / 2, F(1, 2 ** 30), F(5, 2 ** 32))]; a = str(d / 2 ** 32); c = claim(diag(1 - d, d - 1), domain=b)    # the cover search ends at its limit
        f, problems = R.read(dict(claim=c, cells=[dict(tag='UNKNOWN', box=b)], interval=['0', a]), dict(strips=['0', a]))
        self.assertEqual((len(f['leaves']), f['conflicts'], f['joint_unknown'], problems), (1, 0, False, ['UNDECIDED_CELLS'])); got = R.decide({0: f}, {0: problems}); self.assertEqual((got['H4'], got['H5']), ('INCONCLUSIVE',) * 2)
        self.assertEqual(set(R.NOT_INSIDE), set(U.CLASSES) - {'INSIDE_ONE', 'INSIDE_JOINT', 'UNDECIDED'})
        real = U.audit; row = self.diagonal(); w = row['witness']['leaves'][0]['index']
        for k in U.CLASSES:
            def audit(c, cells): x = copy.deepcopy(real(c, cells)); x['classes'][w] = k; return x
            with patch.object(U, 'audit', audit): f, _ = R.read(row, self.x['references'][row['reference']]); self.assertEqual(f['conflicts'], int(k in R.NOT_INSIDE), k)

    def test_an_inverted_reference_is_a_problem_and_no_counterexample(self):
        ref = self.x['references'][self.x['rows'][0]['reference']]
        for k in S.REFERENCES:
            old = ref[k]; ref[k] = ['2', '1']; r = R.recheck(self.x); ref[k] = old
            self.assertEqual(r['withheld'][0]['reasons'], [f'REFERENCE_{k}:Invalid:REFERENCE_ORDER']); self.assertEqual(verdicts(r)['H2'], 'INCONCLUSIVE')

    def test_a_verdict_is_given_only_if_no_content_of_the_withheld_runs_changes_it(self):
        """Every pattern of three runs, each sound, withheld with facts or withheld without, against an
        enumeration of all completions. A counterexample already read stays; an example from a faulty run does not count."""
        shape = dict(violations=0, joint_certified=0, joint_unknown=False, open=False, area_violated=False, rejected=[], conflicts=0, leaves=[0])
        cases = (('H1', 'violations', None, True), ('H2', 'area_violated', None, True), ('H3', 'joint_certified', None, True), ('H5', 'rejected', None, True), ('H5', 'conflicts', None, True),
                 ('H6', 'open', True, True), ('H4', 'joint_unknown', None, False), ('H7', 'open', False, False)); n = 0
        for family in ((True, True, False), (True, False, False)):
            for h, key, only, universal in cases:
                mine = [i for i in range(3) if only in (None, family[i])]
                for flags in itertools.product((False, True), repeat=3):
                    for state in itertools.product(('sound', 'faulty', 'absent'), repeat=3):
                        facts = {i: dict(shape, diagonal=family[i], **{key: flags[i]}) for i in range(3) if state[i] != 'absent'}; withheld = {i: ['x'] for i in range(3) if state[i] != 'sound'}
                        free = [(flags[i],) if state[i] == 'sound' or universal and state[i] == 'faulty' and flags[i] else (False, True) for i in mine]
                        ends = {(any(z) != universal) for z in itertools.product(*free)}; want = 'INCONCLUSIVE' if len(ends) == 2 else 'NOT_FALSIFIED' if ends.pop() else 'FALSIFIED'
                        got = R.decide(facts, withheld)[h]; n += 1
                        if got != want: self.assertEqual((got, only is not None and bool(withheld)), ('INCONCLUSIVE', True), (h, key, family, flags, state))                # stricter only: a withheld run of the other family
        self.assertEqual(n, 2 * 8 * 8 * 27)

    def test_one_family_missing_leaves_its_hypothesis_open(self):
        f = {k: R.read(r, self.x['references'][r['reference']])[0] for k, r in enumerate(self.x['rows'])}
        d = {k: v for k, v in f.items() if v['diagonal']}; j = {k: v for k, v in f.items() if not v['diagonal']}; self.assertEqual((len(d), len(j)), (24, 18))
        self.assertEqual(R.decide(d, {})['H7'], 'INCONCLUSIVE'); self.assertEqual((R.decide(j, {})['H6'], R.decide(j, {})['H5']), ('INCONCLUSIVE',) * 2)

    def test_unplanned_and_repeated_runs_and_wrong_files_are_refused(self):
        x = json.loads(RAW); x['rows'].append(x['rows'][0]); raises(self, 'RECHECK_PLAN', R.recheck, x)
        x = json.loads(RAW); x['rows'][0]['work'] = 34; raises(self, 'RECHECK_PLAN', R.recheck, x)
        for k, v in (('part', 'exploration'), ('schema', 'x')): raises(self, 'RECHECK_INPUT', R.recheck, dict(self.x, **{k: v}))
        self.assertEqual(len(set(R.planned(S.HELDOUT))), 42)

    def test_main_writes_a_new_file_only(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / 'r.json'; argv = ['x', '--heldout', str(ROOT / 'A17g2g_HELDOUT.json'), '--out', str(out)]
            with patch.object(sys, 'argv', argv), contextlib.redirect_stdout(io.StringIO()):
                R.main(); self.assertEqual(out.read_bytes(), (ROOT / 'A17g2g_RECHECK.json').read_bytes())
                with self.assertRaises(FileExistsError): R.main()


if __name__ == '__main__': unittest.main()
