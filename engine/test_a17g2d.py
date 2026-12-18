"""A17g2d tests: enclosing decimal reports and the erratum for A17g2b, held-out families,
leave-one-family-out envelope, exploration, pre-registration, held-out loop and shipped files."""
import copy, json, sys, tempfile, unittest
from fractions import Fraction as F
from math import exp, log
from pathlib import Path
from unittest.mock import patch
import a17g2_design as Dn
import a17g2b_oracle as O
import a17g2c_cost as K
import a17g2c_study as S3
import a17g2d_bounds as B
import a17g2d_cost as K2
import a17g2d_families as Fm
import a17g2d_study as S4
import a17g2d_posthoc as P
import families
from cg_contract import Invalid, canonical, parse, sha

ROOT = Path(__file__).resolve().parent
CAP = 2_000_000


def raises(test, code, f, *a, **k):
    """f must raise Invalid(code); any other exception is a failed assertion, not a test error."""
    try: f(*a, **k)
    except Invalid as e: test.assertEqual(str(e), code); return
    except Exception as e: test.fail(f'{code} expected, got {type(e).__name__}: {e}')
    test.fail(f'{code} expected, nothing raised')


def close(test, a, b, path=''):
    """Equal up to float noise of the last digits (the stored values are rounded floats)."""
    if isinstance(a, dict):
        test.assertEqual(sorted(a), sorted(b), path)
        for k in a: close(test, a[k], b[k], f'{path}/{k}')
    elif isinstance(a, list):
        test.assertEqual(len(a), len(b), path)
        for i, (x, y) in enumerate(zip(a, b)): close(test, x, y, f'{path}/{i}')
    elif isinstance(a, float): test.assertAlmostEqual(a, b, delta=1e-6 * max(1.0, abs(a)), msg=path)
    else: test.assertEqual(a, b, path)


def diag_claim(p, q, eps='1/2'):
    c = Dn._claim([[Dn._cell(p), Dn._cell(0)], [Dn._cell(0), Dn._cell(q)]]); c['epsilon'] = eps
    return c


def stored():
    return {n: (ROOT / n).read_bytes() for n in S4.SOURCES + (S4.BASELINE,)}


def family_rows(shift=None, fams='abcd'):
    """Power-law demand rows, calls = e^2 n^3 p for every role; shift = {family: factor}."""
    rows = []
    for f in fams:
        for n in (2, 3, 4, 5):
            for p in (9, 17, 33):
                calls = round(exp(2.0) * n ** 3 * p * (shift or {}).get(f, 1.0))
                rows.append(dict(family=f, n=n, work=p, probes_reported=p, leaves=1 + 3 * ((p - 1) // 4), error=None,
                                 roles={r: dict(calls=calls, peak_bits=10, native=0) for r in K.ROLES}))
    return rows


class Bounds(unittest.TestCase):
    def test_directed_decimals(self):
        self.assertEqual((B.dec_down(F(1, 3), 3), B.dec_up(F(1, 3), 3)), ('0.333', '0.334'))
        self.assertEqual((B.dec_down(F(-1, 3), 3), B.dec_up(F(-1, 3), 3)), ('-0.334', '-0.333'))   # floor, not truncation
        self.assertEqual((B.dec_down(F(1, 2), 3), B.dec_up(F(1, 2), 3)), ('0.500', '0.500'))       # exact decimals are kept
        self.assertEqual((B.dec_down(F(0), 2), B.dec_up(F(-7), 1), B.dec_up(F(1, 1000), 2)), ('0.00', '-7.0', '0.01'))
        for x in (F(22, 7), F(-22, 7), F(10 ** 40 + 1, 10 ** 35), F(-5, 10 ** 31)):
            lo, hi = F(B.dec_down(x)), F(B.dec_up(x))
            self.assertTrue(lo <= x <= hi and hi - lo <= F(1, 10 ** B.DIGITS))

    def test_guards(self):
        raises(self, 'BOUNDS_ARGUMENT', B.dec_down, 0.5); raises(self, 'BOUNDS_ARGUMENT', B.dec_up, 1)
        for d in (0, 201, 3.0, True): raises(self, 'BOUNDS_DIGITS', B.dec_down, F(1), d)
        raises(self, 'BOUNDS_ARGUMENT', B.report, F(2), F(1)); raises(self, 'BOUNDS_ARGUMENT', B.report, 1, F(2))
        self.assertEqual(B.report(F(1, 3), F(2, 3), 2), ['0.33', '0.67'])

    def test_report_rejects_a_pair_that_does_not_enclose(self):
        with patch.object(B, 'dec_up', O._dec): raises(self, 'BOUNDS_NOT_ENCLOSING', B.report, F(1, 3), F(2, 3))
        with patch.object(B, 'dec_down', lambda x, d: B.dec_up(x, d)): raises(self, 'BOUNDS_NOT_ENCLOSING', B.report, F(1, 3), F(2, 3))

    def test_frozen_oracle_prints_a_pair_that_does_not_enclose(self):
        """The review finding, reproduced: diagonal-1 at eps 1/2 has area pi/4."""
        c = diag_claim(-1, -1); alo, ahi = O.area_bounds(c)
        plo, phi = O.pi_bounds(); self.assertTrue(plo / 4 <= alo <= ahi <= phi / 4 and ahi - alo < F(1, 10 ** 50))
        old = O.containment(c, F(0), F(36)); new = B.containment(c, F(0), F(36))
        self.assertEqual(old['bounds'], ['0.785398163397448309615660845819'] * 2)
        self.assertLess(F(old['bounds'][1]), alo)                                  # printed upper end is below the area
        self.assertEqual(new['bounds'], ['0.785398163397448309615660845819', '0.785398163397448309615660845820'])
        self.assertTrue(F(new['bounds'][0]) <= alo and ahi <= F(new['bounds'][1]))
        self.assertEqual((new['verdict'], new['rounding']), (old['verdict'], 'OUTWARD_DECIMAL'))

    def test_containment_keeps_the_exact_verdict(self):
        c = diag_claim(-1, -1); lo, hi = O.area_bounds(c)
        for a, b, v in ((F(0), F(36), 'CONTAINED'), (F(1), F(36), 'VIOLATED'), (F(0), F(1, 2), 'VIOLATED'),
                        (lo, hi, 'CONTAINED'), ((lo + hi) / 2, F(36), 'UNDECIDED')):
            self.assertEqual(B.containment(c, a, b)['verdict'], v)
        far = diag_claim((-1, 1), (-1, -1))                                        # two disjoint disks
        self.assertEqual(B.containment(far, F(0), F(36))['verdict'], 'CONTAINED')
        near = diag_claim(0, F(1, 2))                                              # overlapping disks: not covered
        self.assertEqual(B.containment(near, F(0), F(36)), dict(verdict='NOT_SUPPORTED', bounds=None, rounding=None))


class Erratum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / B.TARGET).read_bytes(); cls.m = json.loads(cls.raw); cls.e = B.erratum(cls.m, sha(cls.raw))

    def test_every_stored_row_is_reproduced_and_corrected(self):
        s = self.e['summary']
        self.assertEqual(s, dict(rows=126, with_bounds=122, not_supported=4, reproduced=126, verdict_unchanged=126,
                                 stored_encloses=0, stored_not_enclosing=122, proven_not_enclosing=122, corrected_enclose=122))
        self.assertEqual(sum(p.startswith('/audit/') for p in (r['path'] for r in self.e['rows'])), len(self.m['audit']))
        for r in self.e['rows']:
            if r['bounds'] is None: self.assertEqual((r['stored_verdict'], r['stored_bounds']), ('NOT_SUPPORTED', None)); continue
            lo, hi = (F(v) for v in r['bounds']); slo, shi = (F(v) for v in r['stored_bounds'])
            self.assertTrue(lo == slo and shi < hi and hi - lo == F(1, 10 ** B.DIGITS), r['path'])

    def test_shipped_erratum_is_the_function_of_the_stored_file(self):
        self.assertEqual(json.loads((ROOT / 'A17g2d_ERRATUM_A17g2b.json').read_text()), json.loads(json.dumps(self.e)))

    def test_guards(self):
        m = copy.deepcopy(self.m); m['code_sha256']['a17g2b_oracle.py'] = '0' * 64
        raises(self, 'ERRATUM_ORACLE_HASH', B.erratum, m, 'x')
        raises(self, 'ERRATUM_NO_ROWS', B.erratum, dict(code_sha256=self.m['code_sha256'], audit=[]), 'x')
        m = copy.deepcopy(self.m); m['audit'][0]['oracle']['area']['bounds'] = ['1']
        raises(self, 'ERRATUM_STORED_BOUNDS', B.erratum, m, 'x')

    def test_a_changed_stored_value_is_reported(self):
        m = copy.deepcopy(self.m); row = m['audit'][0]; row['oracle']['area']['verdict'] = 'VIOLATED'
        row['oracle']['area']['bounds'][0] = '0.1'
        r = next(x for x in B.erratum(m, 'x')['rows'] if x['path'] == '/audit/0')
        self.assertEqual((r['verdict_unchanged'], r['reproduced']), (False, False))


class Families(unittest.TestCase):
    def test_definitions(self):
        self.assertEqual([[int(x) for x, _ in r] for r in Fm.frank(4)], [[4, 3, 2, 1], [3, 3, 2, 1], [0, 2, 2, 1], [0, 0, 1, 1]])
        self.assertEqual([[x for x, _ in r] for r in Fm.lesp(3)], [[-5, 2, 0], [F(1, 2), -7, 3], [0, F(1, 3), -9]])
        self.assertEqual(Fm.dense(3)[0], [(F(-2), F(1)), (F(1), F(-1)), (F(-4), F(1))])     # frozen generator output
        self.assertTrue(all(-4 <= v <= 4 and v.denominator == 1 for n in Fm.SIZES for r in Fm.dense(n) for c in r for v in c))
        self.assertNotEqual(Fm.dense(3), Fm.dense(3, seed=1))

    def test_frank_has_determinant_one(self):
        def det(a):
            a = [r[:] for r in a]; d = F(1)
            for i in range(len(a)):
                k = next(r for r in range(i, len(a)) if a[r][i] != 0)
                if k != i: a[i], a[k] = a[k], a[i]; d = -d
                d *= a[i][i]
                for r in range(i + 1, len(a)):
                    f = a[r][i] / a[i][i]; a[r] = [x - f * y for x, y in zip(a[r], a[i])]
            return d
        for n in range(2, 9): self.assertEqual(det([[x for x, _ in r] for r in Fm.frank(n)]), 1)

    def test_normalised_spectrum_lies_in_the_domain(self):
        for f in ('frank', 'lesp', 'dense'):
            for n in Fm.SIZES:
                raw = getattr(Fm, f)(n); a = Fm.normalise(raw)
                self.assertLessEqual(Fm.gershgorin_radius(a), 2, (f, n))
                s = next(x / y for (x, _), (y, _) in zip(raw[0][1:], a[0][1:]) if y != 0)      # off-diagonal scale
                self.assertTrue(s >= 1 and s.denominator == 1 and s.numerator & (s.numerator - 1) == 0, (f, n, s))
                self.assertTrue(s == 1 or Fm.gershgorin_radius(a) > 1, (f, n))                 # smallest such power of two
        self.assertEqual(Fm.normalise([[(F(5), F(-3))]]), [[(F(0), F(0))]])

    def test_guards(self):
        raises(self, 'FAMILY_MATRIX', Fm.normalise, [[(1, 0)]]); raises(self, 'FAMILY_MATRIX', Fm.normalise, [[(F(1), F(0))] * 2])
        raises(self, 'FAMILY_MATRIX', Fm.normalise, [])
        for f, n in (('grcar', 3), ('frank', 1), ('frank', 9), ('frank', 3.0)): raises(self, 'FAMILY', Fm.matrix, f, n)
        values = iter([F(100), F(3)])
        with patch.object(Fm, 'gershgorin_radius', lambda a: next(values)):
            raises(self, 'FAMILY_NOT_NORMALISED', Fm.normalise, Fm.frank(3))

    def test_models_are_valid_and_new(self):
        ms = Fm.models(); self.assertEqual(len(ms), 20); self.assertEqual(len({l for l, _ in ms}), 20)
        for label, claim in ms:
            q = parse(claim); self.assertEqual((str(q.eps), claim['depth'], claim['budget']), ('1/2', 6, 64))
            self.assertEqual(q.n, int(label.rsplit('-', 1)[1]))
        self.assertEqual(dict(ms)['perturbed_jordan-4']['matrix'], families.make('perturbed_jordan', 4)['claim']['matrix'])
        s = stored(); t = json.loads(s[S4.SOURCES[0]]); h = json.loads(s[S4.SOURCES[1]])
        seen = {r['claim_sha256'] for r in t['rows'] + h['demand']} | {r['model'] for r in t['rows'] + h['demand']}
        for label, claim in ms:                                                    # no stored A17g2c row is one of these models
            self.assertNotIn(label, seen); self.assertNotIn(sha(canonical(S3.case_claim(label, claim, work=33))), seen)


class Cost(unittest.TestCase):
    def test_lofo_sees_a_family_shift_that_the_pooled_fit_absorbs(self):
        rows = family_rows(dict(d=3.0)); by = K2.lofo(rows); m = K2.fit(rows)
        for x in K.ROLES:
            self.assertAlmostEqual(by[x]['d'], log(3.0), places=2)                 # against a fit that has not seen d
            self.assertLess(by[x]['a'], 0.0)                                       # the others pull the fit up, a lies below
            r = m['roles'][x]
            self.assertLess(float(r['in_sample_max_residual']), log(3.0) - 0.2)    # pooled fit has absorbed part of it
            self.assertEqual(float(r['max_residual']), by[x]['d'])
        self.assertEqual((m['families'], m['rows'], m['margin']), (['a', 'b', 'c', 'd'], 48, repr(K.MARGIN)))

    def test_envelope_is_never_below_the_in_sample_envelope_or_zero(self):
        m = K2.fit(family_rows())                                                  # identical families: residuals ~ rounding
        for x in K.ROLES:
            r = m['roles'][x]; q = float(r['max_residual'])
            self.assertGreaterEqual(q, 0.0); self.assertGreaterEqual(q, float(r['in_sample_max_residual']))
            self.assertLess(q, 1e-3)
        with patch.object(K2, 'lofo', lambda rows: {x: dict(a=-5.0) for x in K.ROLES}):
            m = K2.fit(family_rows(dict(d=3.0)))
        for x in K.ROLES: self.assertEqual(m['roles'][x]['max_residual'], m['roles'][x]['in_sample_max_residual'])

    def test_model_is_read_by_the_frozen_rule(self):
        m = K2.fit(family_rows(dict(d=3.0))); p = K.predict(m, 4, 33)
        central = exp(float(m['roles']['generate']['coefficients'][0])) * 4 ** float(m['roles']['generate']['coefficients'][1]) \
            * 33 ** float(m['roles']['generate']['coefficients'][2])
        self.assertAlmostEqual(p['generate']['central'] / central, 1.0, places=9)
        self.assertAlmostEqual(p['generate']['upper'] / central, exp(float(m['roles']['generate']['max_residual'])) * K.MARGIN, places=9)
        self.assertTrue(K.feasible(m, 4, 33, CAP)[0]); self.assertFalse(K.feasible(m, 4, 33, 1000)[0])
        self.assertEqual(K.rule(m, 4, 2, 17)['work'], 33)

    def test_guards(self):
        raises(self, 'LOFO_FAMILIES', K2.lofo, family_rows(fams='abc'))
        rows = family_rows(); del rows[0]['family']; raises(self, 'LOFO_FAMILIES', K2.lofo, rows)
        rows = family_rows(); rows[0]['family'] = ''; raises(self, 'LOFO_FAMILIES', K2.fit, rows)
        rows = family_rows() + [dict(family='e', n=2, work=9, probes_reported=9, error='x', roles={})]
        self.assertEqual(K2.fit(rows)['families'], ['a', 'b', 'c', 'd'])           # incomplete rows are excluded
        thin = [r for r in family_rows() if r['family'] != 'a' or r['n'] == 2]     # control: a thin family is fine
        self.assertEqual(len(K2.lofo(thin)['generate']), 4)
        raises(self, 'FIT_DESIGN', K2.lofo, [r for r in family_rows() if r['family'] == 'a' or r['n'] in (2, 3)])

    def test_digest_and_binding(self):
        m = K2.fit(family_rows()); self.assertNotEqual(K2.model_digest(m), K.model_digest(m))
        m2 = copy.deepcopy(m); m2['roles']['verify']['max_residual'] = '9.0'
        self.assertNotEqual(K2.model_digest(m), K2.model_digest(m2))
        row = family_rows()[0]; self.assertEqual(K2.binding(row), 'generate')      # a tie counts for generate
        row['roles']['independent']['calls'] += 1; self.assertEqual(K2.binding(row), 'independent')


def held(verify=None, baseline_upper=None, status='COMPLETE'):
    """Synthetic held-out record for 'f-3' and 'g-3': one single at work 33 each."""
    demand = []; runs = []
    for fam in ('f', 'g'):
        roles = {r: dict(calls=100, peak_bits=1, native=0) for r in K.ROLES}
        if verify and fam == 'g': roles['verify']['calls'] = verify
        demand.append(dict(family=fam, model=f'{fam}-3', n=3, work=33, error=None, roles=roles, probes_reported=33, leaves=1,
                           prediction={r: dict(central=100.0, upper=200.0) for r in K.ROLES},
                           baseline_prediction={r: dict(central=100.0, upper=baseline_upper or 200.0) for r in K.ROLES}))
        runs.append(dict(family=fam, model=f'{fam}-3', n=3, epochs=1, work=33, status=status, cells_sha256='x',
                         demand=[{x: roles[x]['calls'] for x in K.ROLES}], predicted_feasible=True, baseline_feasible=fam == 'f'))
    return dict(demand=demand, chains=[], runs=runs)


PRE = dict(caps=dict(calls=CAP, bits=8192))


class Analysis(unittest.TestCase):
    def test_h7_and_h8(self):
        a = S4.analyze(PRE, held())
        for k in ('H1', 'H2', 'H3', 'H4', 'H6', 'H7'): self.assertTrue(a[k]['supported'], k)
        self.assertEqual(a['H7']['binding_role'], dict(generate=2, verify=0, independent=0))
        self.assertEqual(a['H8']['admitted'], dict(calibrated=2, baseline=1)); self.assertEqual(a['H8']['feasible_cases'], 2)
        self.assertEqual(a['H8']['families_fully_within_upper'], dict(generate=2, verify=2, independent=2))
        a = S4.analyze(PRE, held(verify=150))                                      # verify above generate in one row
        self.assertFalse(a['H7']['supported']); self.assertEqual(a['H7']['binding_role']['verify'], 1)
        a = S4.analyze(PRE, held(verify=250))                                      # and above its upper prediction
        self.assertFalse(a['H4']['supported']); self.assertEqual(a['H8']['families_fully_within_upper']['verify'], 1)
        self.assertEqual(a['H8']['within_upper']['verify'], dict(calibrated=1, baseline=1, rows=2))
        a = S4.analyze(PRE, held(baseline_upper=50.0)); self.assertEqual(a['H8']['within_upper']['generate']['baseline'], 0)
        h = held(status='HOLD_FAILED'); a = S4.analyze(PRE, h)
        self.assertFalse(a['H1']['supported']); self.assertEqual(a['H8']['admitted_and_failed'], dict(calibrated=2, baseline=1))
        self.assertFalse(S4.analyze(PRE, dict(demand=[], chains=[], runs=[]))['H7']['supported'])     # no rows, no support


class Exploration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = stored(); cls.rows = S4.pooled_rows(json.loads(s[S4.SOURCES[0]]), json.loads(s[S4.SOURCES[1]]))

    def test_pooled_rows(self):
        self.assertEqual(len(self.rows), 135); self.assertTrue(all('prediction' not in r for r in self.rows))
        self.assertEqual(len({r['family'] for r in self.rows}), 7)

    def test_simulation_is_nested(self):
        """A family's own rows must not reach the model that scores it."""
        rows = family_rows(fams='abcde'); base = S4.simulate(rows, PRE['caps'], 'lofo', 1.25)
        self.assertEqual(base['within_upper']['generate'], [60, 60]); self.assertEqual(base['admitted_but_over_cap'], 0)
        shifted = S4.simulate(family_rows(dict(d=100.0), fams='abcde'), PRE['caps'], 'lofo', 1.25)
        self.assertEqual(shifted['within_upper']['generate'], [48, 60])           # all 12 rows of d are above their upper
        self.assertEqual(shifted['by_family']['d'], [11, 11])                      # admitted, because the fit has not seen d
        self.assertEqual(shifted['admitted_but_over_cap'], 1)                      # d-5 at 33 probes is over the cap and admitted
        self.assertEqual((S4.leaves_at(33), P.leaves_bound(33)), (25, 9))           # registered bound is wrong (CG-F70)

    def test_shipped_exploration(self):
        e = json.loads((ROOT / 'A17g2d_EXPLORATION.json').read_text()); s = stored()
        self.assertEqual(e['sources'], {n: sha(s[n]) for n in S4.SOURCES})
        close(self, {k: v for k, v in e.items() if k != 'sources'}, json.loads(json.dumps(S4.explore(self.rows, K.caps()))))
        chosen = e['variants'][0]
        self.assertEqual({k: chosen[k] for k in ('envelope', 'margin', 'domain', 'regressor')}, e['chosen'])
        self.assertTrue(all(v == [135, 135] for v in chosen['within_upper'].values())); self.assertEqual(chosen['admitted_but_over_cap'], 0)
        self.assertEqual((chosen['admitted_n_ge_3'], chosen['feasible_n_ge_3']), (60, 80))
        leaves = next(v for v in e['variants'] if v['regressor'] == 'leaves' and v['envelope'] == 'lofo')
        self.assertEqual(leaves['admitted'], 89)                                   # artefact of the wrong bound, corrected below
        self.assertEqual(e['binding_role'], dict(generate=135, verify=0, independent=0))


class Registration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = stored(); cls.pre = S4.preregistration(*(s[n] for n in S4.SOURCES + (S4.BASELINE,)))
        cls.baseline = json.loads(s[S4.BASELINE])

    def test_digest_and_model_binding(self):
        pre = self.pre; self.assertIs(S4.check_preregistration(pre), pre)
        raises(self, 'PREREG_DIGEST', S4.check_preregistration, dict(pre, margin='1.0'))
        m = copy.deepcopy(pre['model']); m['roles']['generate']['max_residual'] = '0.0'
        body = {k: v for k, v in pre.items() if k != 'digest'}; body['model'] = m
        raises(self, 'PREREG_MODEL', S4.check_preregistration, dict(body, digest=sha(S4.PREREG_TAG + canonical(body))))
        raises(self, 'PREREG_DIGEST', S3.check_preregistration, pre)               # not an A17g2c registration

    def test_content(self):
        pre = self.pre; self.assertEqual(pre['model'], K2.fit(S4.pooled_rows(*(json.loads(stored()[n]) for n in S4.SOURCES))))
        self.assertEqual((pre['margin'], pre['model']['rows'], len(pre['model']['families'])), ('1.25', 135, 7))
        self.assertEqual(pre['rule'], self.baseline['rule']); self.assertEqual(pre['baseline']['digest'], self.baseline['digest'])
        self.assertEqual(pre['heldout']['families'], list(Fm.FAMILIES)); self.assertEqual(sorted(pre['hypotheses']), [f'H{i}' for i in range(1, 9)])
        for k in ('H1', 'H2', 'H3', 'H4', 'H5', 'H6'): self.assertEqual(pre['hypotheses'][k], self.baseline['hypotheses'][k])
        self.assertEqual(sorted(pre['code_sha256']), sorted(S4.CODE))
        for row in S4.pooled_rows(*(json.loads(stored()[n]) for n in S4.SOURCES)):     # the envelope covers the pooled rows
            p = K.predict(pre['model'], row['n'], row['work'])
            for r in K.ROLES: self.assertLessEqual(row['roles'][r]['calls'], p[r]['upper'])

    def test_heldout_refuses_other_models_and_changed_code(self):
        """Both refusals must come before the first job. The job functions are replaced by a stop,
        so that a removed guard fails this test at once instead of starting the registered study."""
        def stop(*a, **k): raise RuntimeError('held-out loop reached')
        with patch.object(S3, 'demand_row', stop), patch.object(S3, 'chain_row', stop), patch.object(S3, 'engine_run', stop):
            with patch.object(Fm, 'models', lambda: [('x-3', diag_claim(-1, -1))]):
                raises(self, 'HELDOUT_MODELS', S4.heldout, self.pre, self.baseline, log=lambda s: None)
            body = {k: v for k, v in self.pre.items() if k != 'digest'}
            body['code_sha256'] = dict(body['code_sha256'], **{'a17g2d_cost.py': '0' * 64})
            forged = dict(body, digest=sha(S4.PREREG_TAG + canonical(body)))
            with tempfile.TemporaryDirectory() as t:
                p = Path(t) / 'pre.json'; p.write_text(json.dumps(forged))
                with patch.object(sys, 'argv', ['x', 'heldout', '--prereg', str(p), '--out', str(Path(t) / 'out.json')]):
                    raises(self, 'HELDOUT_CODE_CHANGED', S4.main)
                self.assertFalse((Path(t) / 'out.json').exists())

    def test_refuses_to_overwrite(self):
        with tempfile.NamedTemporaryFile() as f, patch.object(sys, 'argv', ['x', 'explore', '--out', f.name]):
            raises(self, 'OUTPUT_EXISTS', S4.main)
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'a.json'; S4.write_new(p, dict(a=1)); self.assertEqual(json.loads(p.read_text()), dict(a=1))
            with self.assertRaises(FileExistsError): S4.write_new(p, dict(a=2))
            self.assertEqual(json.loads(p.read_text()), dict(a=1))

    def test_loop_on_a_pilot_matrix(self):
        """The held-out loop end to end (real workers, real engine runs) on a 3x3 matrix that is
        not a held-out model: 1x9 against 2x5."""
        a = Fm.normalise([[(F(0), F(0)), (F(1), F(0)), (F(0), F(0))], [(F(0), F(0)), (F(0), F(0)), (F(1), F(0))],
                          [(F(-1, 2), F(0)), (F(0), F(0)), (F(-1, 4), F(0))]])
        claim = Dn._claim([[[str(x), str(y)] for x, y in row] for row in a])
        h = S4.heldout(self.pre, self.baseline, models=[('pilot-3', claim)], demand_work=(9,), pairs=(((2, 5), (1, 9)),), log=lambda s: None)
        self.assertEqual((len(h['demand']), len(h['chains']), len(h['runs']), h['registered_design']), (1, 1, 2, False))
        self.assertEqual({r['status'] for r in h['runs']}, {'COMPLETE'}); self.assertEqual(h['demand'][0]['family'], 'pilot')
        an = S4.analyze(self.pre, h)
        for k in ('H1', 'H2', 'H3', 'H4', 'H6', 'H7'): self.assertTrue(an[k]['supported'], k)
        self.assertEqual(an['H6']['committed_epochs'], 3); self.assertTrue(an['H5']['admitted_same_partition'])
        self.assertEqual(an['H5']['pairs'][0]['same_partition'], True)


class Correction(unittest.TestCase):
    """Class A correction of the exploration: the leaf bound (a17g2d_posthoc)."""
    @classmethod
    def setUpClass(cls):
        s = stored(); cls.rows = S4.pooled_rows(json.loads(s[S4.SOURCES[0]]), json.loads(s[S4.SOURCES[1]]))
        cls.held = json.loads((ROOT / 'A17g2d_HELDOUT.json').read_text())

    def test_leaf_bound_matches_the_generator(self):
        self.assertEqual([P.leaves_bound(w) for w in (1, 4, 5, 9, 33, 129)], [1, 1, 2, 3, 9, 33])
        c = P.bound_check(self.rows + self.held['demand'])
        self.assertEqual(c, dict(rows=195, above_corrected=0, at_corrected=142, at_old=0))
        for w in (0, 130, 9.0, True): raises(self, 'LEAVES_WORK', P.leaves_bound, w)

    def test_real_generator_adds_one_leaf_per_split(self):
        import a9_search
        claim = S3.case_claim('frank-3', dict(Fm.models())['frank-3'], work=33)
        cert, tel = a9_search.generate(claim, 33)
        splits = (tel['epoch_probes_reported'] - 1) // 4
        self.assertEqual(len(cert['leaves']), 1 + splits); self.assertLessEqual(len(cert['leaves']), P.leaves_bound(33))

    def test_bound_is_restored(self):
        old = S4.leaves_at
        self.assertEqual(P.with_bound(lambda: S4.leaves_at(33)), 9); self.assertIs(S4.leaves_at, old)
        def boom(): raise RuntimeError('x')
        with self.assertRaises(RuntimeError): P.with_bound(boom)
        self.assertIs(S4.leaves_at, old)

    def test_shipped_correction(self):
        c = json.loads((ROOT / 'A17g2d_EXPLORATION_CORRECTION.json').read_text()); s = stored()
        s['A17g2d_HELDOUT.json'] = (ROOT / 'A17g2d_HELDOUT.json').read_bytes()
        self.assertEqual(c['sources'], {n: sha(s[n]) for n in S4.SOURCES + ('A17g2d_HELDOUT.json',)})
        close(self, {k: v for k, v in c.items() if k != 'sources'}, json.loads(json.dumps(P.correction(self.rows, self.held, K.caps()))))
        lofo = next(v for v in c['corrected_leaf_variants'] if v['envelope'] == 'lofo')
        self.assertEqual((lofo['admitted'], lofo['feasible']), (112, 130))
        self.assertTrue(all(v == [135, 135] for v in lofo['within_upper'].values()))
        h = c['heldout_post_hoc']
        self.assertEqual((h['admitted'], h['feasible'], h['admitted_and_failed']), (40, 53, 0))
        self.assertEqual(h['within_upper'], dict(generate=60, verify=60, independent=60))
        self.assertEqual(h['status'], 'POST_HOC_AFTER_HELDOUT_DESCRIPTIVE_ONLY')

    def test_refuses_to_overwrite(self):
        with tempfile.NamedTemporaryFile() as f, patch.object(sys, 'argv', ['x', '--out', f.name]):
            raises(self, 'OUTPUT_EXISTS', P.main)


class Shipped(unittest.TestCase):
    def test_preregistration(self):
        pre = S4.check_preregistration(json.loads((ROOT / 'A17g2d_PREREGISTRATION.json').read_text())); s = stored()
        new = S4.preregistration(*(s[n] for n in S4.SOURCES + (S4.BASELINE,)))
        self.assertEqual(pre, new | dict(code_sha256=pre['code_sha256'], digest=pre['digest']))
        self.assertEqual(pre['heldout']['models_sha256'], sha(canonical([[l, c] for l, c in Fm.models()])))

    def test_heldout(self):
        path = ROOT / 'A17g2d_HELDOUT.json'
        if not path.exists(): self.skipTest('held-out phase not run yet')
        pre = json.loads((ROOT / 'A17g2d_PREREGISTRATION.json').read_text()); h = json.loads(path.read_text())
        self.assertEqual(h['preregistration_digest'], pre['digest']); self.assertTrue(h['registered_design'])
        self.assertEqual(h['code_sha256'], pre['code_sha256'])                     # run with the registered code
        self.assertEqual(h['analysis'], json.loads(json.dumps(S4.analyze(pre, h))))
        self.assertEqual((len(h['demand']), len(h['chains']), len(h['runs'])), (60, 60, 120))
        self.assertEqual({r['model'] for r in h['runs']}, {l for l, _ in Fm.models()})
        base = json.loads((ROOT / S4.BASELINE).read_text())
        for r in h['demand']:
            self.assertEqual(json.loads(json.dumps(K.predict(pre['model'], r['n'], r['work']))), r['prediction'])
            self.assertEqual(json.loads(json.dumps(K.predict(base['model'], r['n'], r['work']))), r['baseline_prediction'])


if __name__ == '__main__':
    unittest.main()
