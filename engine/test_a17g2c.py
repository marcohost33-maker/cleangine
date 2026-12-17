"""A17g2c tests: exact demand measurement, cost model per probe, capped single-epoch rule,
pre-registration digest, analysis of the held-out study and the shipped files."""
import copy, json, sqlite3, subprocess, sys, tempfile, unittest
from math import exp, log
from pathlib import Path
from unittest.mock import patch
import a17g2_design as Dn
import a17g2c_cost as K
import a17g2c_study as S3
from cg_contract import Invalid, canonical, sha

ROOT = Path(__file__).resolve().parent
CAP = 2_000_000


def raises(test, code, f, *a, **k):
    """f must raise Invalid(code). Any other exception is a test failure, not a test error, so a
    removed guard is reported as a broken assertion (discrimination runs read the kind)."""
    try: f(*a, **k)
    except Invalid as e: test.assertEqual(str(e), code); return
    except Exception as e: test.fail(f'{code} expected, got {type(e).__name__}: {e}')
    test.fail(f'{code} expected, nothing raised')


def synthetic_rows(coef=(2.0, 3.0, 1.0), noise=()):
    """Exact power-law demand rows; noise is a list of (index, role, factor)."""
    rows = []
    for n in (2, 3, 4, 5):
        for p in (9, 17, 33):
            calls = round(exp(coef[0]) * n ** coef[1] * p ** coef[2])
            rows.append(dict(n=n, work=p, probes_reported=p, error=None,
                             roles={r: dict(calls=calls, peak_bits=10, native=0) for r in K.ROLES}))
    for i, role, f in noise: rows[i]['roles'][role]['calls'] = round(rows[i]['roles'][role]['calls'] * f)
    return rows


def model(gen=(0.0, 0.0, 0.0), q=0.0):
    """A model with given generate coefficients; verify and independent cost 1 call."""
    roles = {r: dict(coefficients=[repr(c) for c in (gen if r == 'generate' else (0.0, 0.0, 0.0))],
                     max_residual=repr(q), rms_residual='0.0') for r in K.ROLES}
    return dict(form='test', margin=repr(K.MARGIN), roles=roles, rows=6)


def fake_worker(z, code=0, err=b''):
    """subprocess.run replacement returning one worker answer."""
    def run(cmd, **kw): return subprocess.CompletedProcess(cmd, code, canonical(z) if z is not None else b'', err)
    return run


def worker_answer(scope='FRACTION_AND_SELECTED_INTEGER_KERNELS', extra=False):
    z = dict(result=dict(certificate=dict(leaves=[1, 2, 3]), telemetry=dict(epoch_probes_reported=9)),
             arithmetic=dict(scope=scope, method_calls=7, peak_conservative_bits=5), backend=dict(native_pd_calls=1))
    if extra: z['extra'] = 1
    return z


class Cost(unittest.TestCase):
    def test_caps_are_the_delivered_reservation(self):
        self.assertEqual(K.caps(), dict(calls=CAP, bits=8192, cpu_s=4, wall_s=15))

    def test_demand_reproduces_a_training_row(self):
        t = json.loads((ROOT / 'A17g2c_TRAINING.json').read_text())
        row = next(r for r in t['rows'] if r['model'] == 'jordan-b1' and r['work'] == 9)
        fam = dict(Dn.family('jordan'))
        again = S3.demand_row('jordan', 'jordan-b1', fam['jordan-b1'], 9)
        for k in ('roles', 'probes_reported', 'leaves', 'error', 'claim_sha256', 'n'): self.assertEqual(again[k], row[k], k)

    def test_demand_equals_the_engine_meter(self):
        """H6 in small: a real job's metered calls per role equal the lifted measurement, one and two epochs."""
        label, c = Dn.family('diagonal')[1]
        for epochs, work in ((1, 9), (2, 9)):
            run = S3.engine_run(label, c, epochs, work)
            self.assertEqual(run['status'], 'COMPLETE')
            rows = K.demand_chain(S3.case_claim(label, c, epochs=epochs, work=work), epochs, work)
            self.assertEqual(run['demand'], [{x: r['roles'][x]['calls'] for x in K.ROLES} for r in rows])

    def test_demand_guards(self):
        c = S3.case_claim(*Dn.family('jordan')[0], work=9)
        for w in (0, 130, 9.0, True): raises(self, 'DEMAND_WORK', K.demand, c, w)
        for e in (0, 4): raises(self, 'DEMAND_WORK', K.demand_chain, c, e, 9)
        with patch.object(K.subprocess, 'run', fake_worker(worker_answer(extra=True))):
            raises(self, 'DEMAND_WORKER_OUTPUT', K.demand, c, 9)
        with patch.object(K.subprocess, 'run', fake_worker(worker_answer(scope='OTHER'))):
            raises(self, 'DEMAND_SCOPE', K.demand, c, 9)
        with patch.object(K.subprocess, 'run', fake_worker(worker_answer())):
            d = K.demand(c, 9)
        self.assertEqual(d['roles']['generate'], dict(calls=7, peak_bits=5, native=1))
        self.assertEqual((d['leaves'], d['probes_reported'], d['error']), (3, 9, None))

    def test_worker_failure_is_reported_and_stops_the_chain(self):
        c = S3.case_claim(*Dn.family('jordan')[0], work=9)
        with patch.object(K.subprocess, 'run', fake_worker(None, 1, b'boom')):
            rows = K.demand_chain(c, 2, 9)
        self.assertEqual(len(rows), 1); self.assertEqual(rows[0]['error'], 'generate: boom'); self.assertEqual(rows[0]['roles'], {})

    def test_fit_recovers_a_power_law(self):
        m = K.fit(synthetic_rows())
        for r in K.ROLES:
            a, b, c = (float(v) for v in m['roles'][r]['coefficients'])
            self.assertAlmostEqual(a, 2.0, places=3); self.assertAlmostEqual(b, 3.0, places=3); self.assertAlmostEqual(c, 1.0, places=3)
            self.assertLess(abs(float(m['roles'][r]['max_residual'])), 1e-3)

    def test_envelope_covers_every_training_row(self):
        rows = synthetic_rows(noise=[(0, 'generate', 3.0), (5, 'verify', 0.5), (7, 'independent', 2.0)])
        m = K.fit(rows)
        for row in rows:
            p = K.predict(m, row['n'], row['probes_reported'])
            for r in K.ROLES: self.assertLessEqual(row['roles'][r]['calls'], p[r]['upper'])
        self.assertGreater(float(m['roles']['generate']['max_residual']), 0.5)

    def test_fit_guards(self):
        rows = synthetic_rows()
        raises(self, 'FIT_DESIGN', K.fit, rows[:5])
        raises(self, 'FIT_DESIGN', K.fit, [r for r in rows if r['n'] in (2, 3)])
        bad = copy.deepcopy(rows); bad[0]['probes_reported'] = 0
        raises(self, 'FIT_DESIGN', K.fit, bad)
        self.assertEqual(K.fit(rows + [dict(rows[0], error='x', roles={})])['rows'], len(rows))   # incomplete rows are excluded
        collinear = [dict(r, probes_reported=r['n'] ** 2) for r in rows]                         # log p = 2 log n
        raises(self, 'FIT_SINGULAR', K.fit, collinear)

    def test_fit_design_needs_three_probe_counts(self):
        rows = synthetic_rows(); two = [r for r in rows if r['probes_reported'] in (9, 17)]       # 8 rows, 4 n, 2 probe counts
        self.assertEqual(K.fit(two + [rows[-1]])['rows'], 9)                                     # control: a third probe count fits
        raises(self, 'FIT_DESIGN', K.fit, two)

    def test_fit_design_needs_integer_probe_counts(self):
        for p in (9.0, True):                                     # not an int; value, row count and distinct counts stay valid
            bad = copy.deepcopy(synthetic_rows()); bad[0]['probes_reported'] = p
            raises(self, 'FIT_DESIGN', K.fit, bad)

    def test_predict_guards_and_values(self):
        for n, w in ((0, 9), (9, 9), (2, 0), (2, 130), (2.0, 9), (2, 9.0)):
            raises(self, 'PREDICT_ARGUMENT', K.predict, model(), n, w)
        p = K.predict(model((log(10.0), 1.0, 1.0), q=0.5), 2, 9)['generate']
        self.assertAlmostEqual(p['central'], 180.0); self.assertAlmostEqual(p['upper'], 180.0 * exp(0.5) * K.MARGIN)
        self.assertAlmostEqual(K.predict(model(q=-1.0), 2, 9)['verify']['upper'], K.MARGIN)    # a negative envelope is not used

    def test_predict_rejects_a_margin_below_one_or_not_finite(self):
        for bad in ('-1.25', '0', '0.0', '0.99', 'nan', 'inf', '-inf'):
            raises(self, 'PREDICT_MARGIN', K.predict, dict(model(), margin=bad), 2, 9)
        try: one = K.predict(dict(model(), margin='1.0'), 2, 9)                                   # 1 is allowed: no extra factor
        except Invalid as e: self.fail(f'margin 1.0 must be accepted, got {e}')
        self.assertEqual(one['verify']['upper'], 1.0)
        # The fail-open case: a negative margin made a model 100x over the cap look feasible.
        heavy = dict(model((log(100 * CAP / 33), 0.0, 1.0)), margin='-1.25')
        raises(self, 'PREDICT_MARGIN', K.feasible, heavy, 3, 33)
        raises(self, 'PREDICT_MARGIN', K.rule, heavy, 3, 2, 17)

    def test_predict_rejects_a_model_value_that_is_not_finite(self):
        # The fail-open case: generate intercept -inf made the upper prediction 0, so a model that
        # says nothing about the demand admitted every single epoch.
        for role in K.ROLES:
            for slot in range(4):
                for bad in ('-inf', 'inf', 'nan'):
                    m = model(); r = m['roles'][role]
                    if slot < 3: r['coefficients'][slot] = bad
                    else: r['max_residual'] = bad
                    raises(self, 'PREDICT_MODEL', K.predict, m, 3, 33)
        m = model(); m['roles']['generate']['coefficients'][0] = '-inf'
        raises(self, 'PREDICT_MODEL', K.feasible, m, 3, 33)
        raises(self, 'PREDICT_MODEL', K.rule, m, 3, 2, 17)
        # Control: the same model with a finite intercept is admitted, so the refusal above is the guard.
        self.assertTrue(K.feasible(model(), 3, 33)[0])

    def test_predict_overflow_is_infeasible_not_an_error(self):
        # A finite exponent beyond the float range used to raise OverflowError out of math.exp; it
        # is a demand far over any cap and must keep the requested profile.
        for over in (model((800.0, 0.0, 0.0)), model(q=800.0)):
            try: ok, p = K.feasible(over, 3, 33)
            except OverflowError as e: self.fail(f'overflow must mean infeasible, got OverflowError: {e}')
            self.assertFalse(ok); self.assertEqual(p['generate']['upper'], float('inf'))
            self.assertEqual(K.rule(over, 3, 2, 17)['reason'], 'PREDICTED_OVER_CAP')

    def test_fit_design_needs_positive_integer_dimension_and_calls(self):
        for key, bad in (('n', 0), ('n', 2.0), ('calls', 0), ('calls', -5), ('calls', 7.0)):
            rows = copy.deepcopy(synthetic_rows())
            if key == 'n': rows[0]['n'] = bad
            else: rows[0]['roles']['verify']['calls'] = bad
            raises(self, 'FIT_DESIGN', K.fit, rows)
        self.assertEqual(K.fit(synthetic_rows())['rows'], 12)                                    # control: the valid rows fit

    def test_rule(self):
        cheap = model()
        for (a, b) in S3.PAIRS:
            self.assertEqual(K.rule(cheap, 3, *a), dict(epochs=1, work=b[1], replaced=True, reason='PREDICTED_FEASIBLE'))
        self.assertEqual(K.rule(cheap, 3, 1, 33)['reason'], 'NOT_APPLICABLE')
        self.assertEqual(K.rule(cheap, 3, 3, 65)['reason'], 'NOT_APPLICABLE')                  # 1 + 4 splits = 193 > 129
        heavy = model((log(0.99 * CAP / K.MARGIN / 33), 0.0, 1.0))                              # upper = 0.99 CAP w / 33
        self.assertTrue(K.feasible(heavy, 3, 33)[0]); self.assertFalse(K.feasible(heavy, 3, 34)[0])
        self.assertEqual(K.rule(heavy, 3, 2, 17)['reason'], 'PREDICTED_FEASIBLE')
        self.assertEqual(K.rule(heavy, 3, 2, 33), dict(epochs=2, work=33, replaced=False, reason='PREDICTED_OVER_CAP', binding='generate'))
        for e in (0, 4, 2.0): raises(self, 'RULE_EPOCHS', K.rule, cheap, 3, e, 17)

    def test_model_digest_and_load(self):
        m = K.fit(synthetic_rows()); d = K.model_digest(m)
        self.assertEqual(d, K.model_digest(json.loads(json.dumps(m))))
        m2 = copy.deepcopy(m); m2['roles']['generate']['max_residual'] = '0.5'
        self.assertNotEqual(d, K.model_digest(m2))
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'pre.json'; p.write_text(json.dumps(dict(model=m))); self.assertEqual(K.load_model(p), m)


def held(statuses, demand_calls, chain_calls, seen=None, feasible=None):
    """A synthetic held-out record for one model 'm-3': singles at 33, 65, 129, pairs at 17, 33, 65."""
    def roles(v): return {r: dict(calls=v, peak_bits=1, native=0) for r in K.ROLES}
    demand = [dict(model='m-3', n=3, work=w, error=None, roles=roles(v), probes_reported=w, leaves=1,
                   prediction={r: dict(central=v, upper=2 * v) for r in K.ROLES}) for w, v in zip((33, 65, 129), demand_calls)]
    chains = [dict(model='m-3', n=3, epochs=2, work=w, rows=[dict(error=None, roles=roles(v)) for v in vs])
              for w, vs in zip((17, 33, 65), chain_calls)]
    runs = []
    for (e, w), st in zip(((1, 33), (1, 65), (1, 129), (2, 17), (2, 33), (2, 65)), statuses):
        r = dict(model='m-3', n=3, epochs=e, work=w, status=st, cells_sha256='x' if st == 'COMPLETE' else None)
        prof = [next(d for d in demand if d['work'] == w)] if e == 1 else next(c for c in chains if c['work'] == w)['rows']
        r['demand'] = [{x: p['roles'][x]['calls'] for x in K.ROLES} for p in prof] if seen is None else seen
        if e == 1: r['predicted_feasible'] = (feasible or {}).get(w, True)
        else:
            single = 1 + 4 * Dn.splits(2, w); ok = (feasible or {}).get(single, True)
            r['rule'] = dict(replaced=ok, reason='PREDICTED_FEASIBLE' if ok else 'PREDICTED_OVER_CAP')
        runs.append(r)
    return dict(demand=demand, chains=chains, runs=runs)


PRE = dict(caps=dict(calls=CAP, bits=8192))


class Analysis(unittest.TestCase):
    def test_all_supported(self):
        h = held(['COMPLETE'] * 6, (10, 20, 30), ((5, 6), (7, 8), (9, 10)))
        a = S3.analyze(PRE, h)
        for k in ('H1', 'H2', 'H3', 'H4', 'H6'): self.assertTrue(a[k]['supported'], k)
        self.assertEqual(a['H6']['committed_epochs'], 9)
        self.assertEqual(a['decisions']['replaced'], 3); self.assertTrue(a['H5']['admitted_same_partition'])
        self.assertEqual(a['H4']['roles']['generate']['median_ratio'], 1.0)

    def test_over_cap_mechanism(self):
        # 1x129 over cap and failed, second epoch of 2x65 over cap and failed: mechanism holds
        h = held(['COMPLETE', 'COMPLETE', 'HOLD_FAILED', 'COMPLETE', 'COMPLETE', 'HOLD_FAILED'],
                 (10, 20, CAP + 1), ((5, 6), (7, 8), (9, CAP + 1)), feasible={129: False})
        h['runs'][2]['demand'] = []; h['runs'][5]['demand'] = h['runs'][5]['demand'][:1]
        a = S3.analyze(PRE, h)
        self.assertTrue(a['H1']['supported']); self.assertTrue(a['H2']['supported']); self.assertTrue(a['H6']['supported'])
        self.assertEqual((a['H3']['feasible_cases'], a['H3']['admitted']), (2, 2))
        self.assertEqual(a['decisions'], dict(replaced=2, kept=1, replaced_and_single_failed=0, kept_but_single_completed=0,
                                              chosen_completes=2, requested_completes=2))

    def test_mutations_are_found(self):
        base = lambda: held(['COMPLETE'] * 6, (10, 20, 30), ((5, 6), (7, 8), (9, 10)))
        h = base(); h['runs'][0]['status'] = 'HOLD_FAILED'; h['runs'][0]['demand'] = []
        a = S3.analyze(PRE, h); self.assertFalse(a['H1']['supported']); self.assertFalse(a['H2']['supported'])
        h = base(); h['demand'][0]['roles']['verify']['calls'] = CAP + 1                      # complete despite demand over cap
        self.assertFalse(S3.analyze(PRE, h)['H2']['supported'])
        h = base(); h['chains'][0]['rows'][1]['roles']['generate']['peak_bits'] = 8193         # complete despite bits over cap
        self.assertFalse(S3.analyze(PRE, h)['H2']['supported'])
        h = base(); h['demand'][2]['roles']['generate']['peak_bits'] = 8192                    # the bit limit itself is admitted
        self.assertTrue(S3.analyze(PRE, h)['H2']['supported'])
        h = base(); h['runs'][3]['demand'][1]['independent'] += 1                            # meter differs from measurement
        self.assertFalse(S3.analyze(PRE, h)['H6']['supported'])
        h = base(); h['demand'][1]['prediction']['generate']['upper'] = 1                     # 1 of 3 rows above upper
        self.assertFalse(S3.analyze(PRE, h)['H4']['supported'])
        h = held(['COMPLETE'] * 6, (10, 20, 30), ((5, 6), (7, 8), (9, 10)), feasible={33: False, 65: False})
        self.assertFalse(S3.analyze(PRE, h)['H3']['supported'])                               # 1 of 3 admitted
        h = base(); h['runs'][4]['cells_sha256'] = 'y'                                         # 2x33 differs from 1x65
        self.assertFalse(S3.analyze(PRE, h)['H5']['admitted_same_partition'])


class Registration(unittest.TestCase):
    def test_digest_and_model_binding(self):
        pre = S3.preregistration((ROOT / 'A17g2c_TRAINING.json').read_bytes())
        self.assertIs(S3.check_preregistration(pre), pre)
        bad = dict(pre, margin='1.0'); raises(self, 'PREREG_DIGEST', S3.check_preregistration, bad)
        m = copy.deepcopy(pre['model']); m['roles']['generate']['max_residual'] = '0.0'
        body = {k: v for k, v in pre.items() if k != 'digest'}; body['model'] = m
        forged = dict(body, digest=sha(b'CG-A17G2C-PREREGISTRATION-V1\0' + canonical(body)))
        raises(self, 'PREREG_MODEL', S3.check_preregistration, forged)

    def test_failure_reasons_read_the_authority_metadata(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'a' / 'authority.sqlite'; p.parent.mkdir()
            con = sqlite3.connect(p); con.execute('CREATE TABLE authority (id INTEGER PRIMARY KEY, meta BLOB)')
            events = [dict(kind='compute', status='COMMITTED'), dict(kind='compute', status='FAILED', result='Invalid')]
            con.execute('INSERT INTO authority VALUES (1, ?)', (canonical(dict(events=events)),)); con.commit(); con.close()
            self.assertEqual(S3.failure_reasons(t), [dict(kind='compute', status='FAILED', result='Invalid')])

    def test_refuses_to_overwrite(self):
        with tempfile.NamedTemporaryFile() as f, patch.object(sys, 'argv', ['x', 'training', '--out', f.name]):
            raises(self, 'OUTPUT_EXISTS', S3.main)


class Shipped(unittest.TestCase):
    def test_training_and_preregistration(self):
        tb = (ROOT / 'A17g2c_TRAINING.json').read_bytes(); t = json.loads(tb)
        self.assertEqual(len(t['rows']), len(S3.TRAINING_FAMILIES) * 5 * len(S3.TRAINING_WORK))
        self.assertTrue(all(r['error'] is None for r in t['rows']))
        pre = S3.check_preregistration(json.loads((ROOT / 'A17g2c_PREREGISTRATION.json').read_text()))
        self.assertEqual(pre['training']['sha256'], sha(tb)); self.assertEqual(pre['model'], K.fit(t['rows']))
        self.assertEqual(pre, S3.preregistration(tb) | dict(code_sha256=pre['code_sha256'], digest=pre['digest']))
        for row in t['rows']:                                                      # the envelope covers the training rows
            p = K.predict(pre['model'], row['n'], row['work'])
            for r in K.ROLES: self.assertLessEqual(row['roles'][r]['calls'], p[r]['upper'])

    def test_heldout(self):
        path = ROOT / 'A17g2c_HELDOUT.json'
        if not path.exists(): self.skipTest('held-out phase not run yet')
        pre = json.loads((ROOT / 'A17g2c_PREREGISTRATION.json').read_text()); h = json.loads(path.read_text())
        self.assertEqual(h['preregistration_digest'], pre['digest'])
        self.assertEqual(h['analysis'], json.loads(json.dumps(S3.analyze(pre, h))))
        models = S3.heldout_models(); self.assertEqual(len(models), 20)
        self.assertEqual(len(h['demand']), 20 * 3); self.assertEqual(len(h['chains']), 20 * 3); self.assertEqual(len(h['runs']), 20 * 6)
        for r in h['demand']:
            self.assertEqual(json.loads(json.dumps(K.predict(pre['model'], r['n'], r['work']))), r['prediction'])


if __name__ == '__main__':
    unittest.main()
