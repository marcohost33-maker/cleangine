"""A17g2d study: erratum for the A17g2b area bounds, calibrated cost model, second
pre-registered test of the capped single-epoch rule on families never run before.

Phases, each written once to its own file and never overwritten:
  erratum   pure function of A17g2b_MEASUREMENTS.json and the frozen oracle (a17g2d_bounds)
  explore   post hoc, on the stored A17g2c demand rows only (no new run): leave-one-family-out
            residuals and a nested simulation of the candidate designs, the rejected ones included
  register  pooled fit with the leave-one-family-out envelope (a17g2d_cost.fit); model, rule,
            held-out design, hypotheses and analysis frozen in A17g2d_PREREGISTRATION.json with a
            digest; committed and pushed before any held-out run
  heldout   perturbed_jordan, frank, lesp, dense (a17g2d_families; n = 3, 4, 5, 6, 8): exact
            demand at work 33, 65, 129 and real engine runs at 1x33, 1x65, 1x129, 2x17, 2x33,
            2x65 through the delivered path, in the same frame as A17g2c
  analysis  pure function of the stored rows: H1 to H6 by a17g2c_study.analyze (same code, same
            thresholds), H7 and H8 here

Usage (inside engine/):
  python a17g2d_study.py erratum  --out A17g2d_ERRATUM_A17g2b.json
  python a17g2d_study.py explore  --out A17g2d_EXPLORATION.json
  python a17g2d_study.py register --out A17g2d_PREREGISTRATION.json
  python a17g2d_study.py heldout  --prereg A17g2d_PREREGISTRATION.json --out A17g2d_HELDOUT.json
"""
from fractions import Fraction as F
from pathlib import Path
import argparse, json, random, time
import a17g2c_cost as K
import a17g2c_study as S3
import a17g2d_bounds as B
import a17g2d_cost as K2
import a17g2d_families as Fm
from cg_contract import sha, canonical, need

ROOT = Path(__file__).resolve().parent
SCHEMA = 'cg-a17g2d-v1'
SEED = 20261217
SOURCES = ('A17g2c_TRAINING.json', 'A17g2c_HELDOUT.json')
BASELINE = 'A17g2c_PREREGISTRATION.json'
CODE = ('a17g2d_cost.py', 'a17g2d_study.py', 'a17g2d_families.py', 'a17g2c_cost.py', 'a17g2c_study.py')
PREREG_TAG = b'CG-A17G2D-PREREGISTRATION-V1\0'


def pooled_rows(training, heldout):
    """Every stored A17g2c demand row, without the prediction A17g2c attached to its held-out rows."""
    return [{k: v for k, v in r.items() if k != 'prediction'} for r in training['rows'] + heldout['demand']]


# ---- phase: explore (stored rows only) ------------------------------------------------------

def leaves_at(work):
    """Largest leaf count a fresh single epoch can reach: 1 + 3 per split (CG-F55)."""
    return 1 + 3 * ((work - 1) // 4)


def _as_leaves(rows):
    return [dict(r, probes_reported=r['leaves']) for r in rows]


def simulate(rows, caps, envelope, margin, domain='all', regressor='probes'):
    """Nested check of one design: for each family, build the model from the other families only
    and score that family's rows (all sizes). Nothing here was run for A17g2d."""
    rows = K2.complete(rows); fams = sorted({r['family'] for r in rows})
    cover = {x: [0, 0] for x in K.ROLES}; worst = {x: 0.0 for x in K.ROLES}; admitted = feasible = unsafe = 0; per = {}
    big = [0, 0]                                    # admitted and feasible among n >= 3 (n = 2 is always admitted)
    for f in fams:
        train = [r for r in rows if r['family'] != f and (domain == 'all' or r['n'] >= 3)]
        if regressor == 'leaves': train = _as_leaves(train)
        model = K2.fit(train) if envelope == 'lofo' else K.fit(train)
        model['margin'] = repr(margin); a = n_ok = 0
        for r in (x for x in rows if x['family'] == f):
            p = K.predict(model, r['n'], r['work'] if regressor == 'probes' else leaves_at(r['work']))
            ok = S3._within(r['roles'], caps); pf = all(p[x]['upper'] <= caps['calls'] for x in K.ROLES)
            n_ok += ok; a += ok and pf; unsafe += pf and not ok
            if r['n'] >= 3: big[0] += ok and pf; big[1] += ok
            for x in K.ROLES:
                cover[x][1] += 1; cover[x][0] += r['roles'][x]['calls'] <= p[x]['upper']
                worst[x] = max(worst[x], r['roles'][x]['calls'] / p[x]['upper'])
        per[f] = [a, n_ok]; admitted += a; feasible += n_ok
    return dict(envelope=envelope, margin=repr(margin), domain=domain, regressor=regressor, within_upper=cover,
                admitted=admitted, feasible=feasible, admitted_but_over_cap=unsafe, by_family=per,
                admitted_n_ge_3=big[0], feasible_n_ge_3=big[1],
                worst_measured_over_upper={x: round(v, 6) for x, v in worst.items()})


VARIANTS = (('lofo', 1.25, 'all', 'probes'), ('lofo', 1.0, 'all', 'probes'), ('in_sample', 1.25, 'all', 'probes'),
            ('in_sample', 1.0, 'all', 'probes'), ('lofo', 1.25, 'n>=3', 'probes'), ('in_sample', 1.25, 'n>=3', 'probes'),
            ('lofo', 1.25, 'all', 'leaves'), ('in_sample', 1.25, 'all', 'leaves'))
CHOSEN = VARIANTS[0]


def explore(rows, caps):
    rows = K2.complete(rows); by = K2.lofo(rows); n = len(rows)
    ratio = {x: max(r['roles'][x]['calls'] / r['roles']['generate']['calls'] for r in rows) for x in ('verify', 'independent')}
    counts = {x: sum(K2.binding(r) == x for r in rows) for x in K.ROLES}
    return dict(schema=SCHEMA + '-exploration', status='EXPLORATORY_POST_HOC_ON_STORED_ROWS_NO_NEW_RUN', rows=n,
                families={f: sum(r['family'] == f for r in rows) for f in sorted({r['family'] for r in rows})},
                binding_role=counts, max_ratio_to_generate={x: round(v, 6) for x, v in ratio.items()},
                lofo_max_residual={x: {f: round(v, 6) for f, v in by[x].items()} for x in K.ROLES},
                variants=[simulate(rows, caps, *v) for v in VARIANTS],
                chosen=dict(envelope=CHOSEN[0], margin=repr(CHOSEN[1]), domain=CHOSEN[2], regressor=CHOSEN[3]),
                reading=('Chosen before any A17g2d held-out run. Pooling the measured families is what restores coverage in the '
                         'nested check: at margin 1.25 both envelopes keep every row of every left-out family within its upper '
                         'prediction, at margin 1.0 both miss one generate row. The leave-one-family-out envelope is chosen '
                         'because it measures what the rule needs, the deviation of a family the fit has not seen; it costs '
                         'admissions. Usefulness is at risk: for n >= 3 the chosen design admits exactly 60 of 80 feasible '
                         'stored cases. The leaf count as regressor (proposed after A17g2c) admits far fewer cases and is not '
                         'used; restricting the fit to n >= 3 changes little (62 instead of 60). generate has the largest call count in every '
                         'stored row, but a generate-only test would admit one more stored case only, so the rule is unchanged.'))


# ---- phase: register ------------------------------------------------------------------------

def preregistration(training_bytes, heldout_bytes, baseline_bytes):
    t = json.loads(training_bytes); h = json.loads(heldout_bytes); base = S3.check_preregistration(json.loads(baseline_bytes))
    rows = pooled_rows(t, h); model = K2.fit(rows)
    body = dict(
        schema=SCHEMA + '-preregistration', release='HOLD', status='FROZEN_BEFORE_HELDOUT_RUNS',
        question=('Does a pooled fit with a leave-one-family-out envelope predict the metered arithmetic per worker role of '
                  'families it has never seen well enough to admit single epochs safely and usefully?'),
        caps=K.caps(), margin=repr(K2.MARGIN),
        training=dict(files={n: sha(b) for n, b in zip(SOURCES, (training_bytes, heldout_bytes))}, rows=model['rows'],
                      families=model['families'], n_range='2..8'),
        model=model, model_digest=K2.model_digest(model),
        baseline=dict(file=BASELINE, digest=base['digest'], model_digest=base['model_digest'],
                      role='the frozen A17g2c model, evaluated on the same rows for comparison only'),
        rule=base['rule'],
        model_choice=('Form, regressor (reported probe count, predicted at probes = work), margin 1.25 and the rule are those of '
                      'A17g2c. Changed after A17g2c rejected its H4 and after the exploration in A17g2d_EXPLORATION.json (stored '
                      'rows only): the fit pools all seven measured families, and the envelope is the largest residual a family '
                      'shows against a fit that has not seen it, never below the in-sample envelope. The leaf-count regressor '
                      'and a fit restricted to n >= 3 were examined and not adopted.'),
        heldout=dict(families=list(Fm.FAMILIES), sizes=list(Fm.SIZES), demand_work=list(S3.HELDOUT_WORK),
                     chains=[list(a) for a, _ in S3.PAIRS], pairs=[[list(a), list(b)] for a, b in S3.PAIRS],
                     epsilon=S3.EPSILON, seed=SEED, models_sha256=sha(canonical([[l, c] for l, c in Fm.models()])),
                     normalisation='frank, lesp, dense: A -> (A - cI)/s as in a17g2d_families (fixed before any run); perturbed_jordan: delivered fixture unchanged',
                     disclosure=('No result of a demand measurement or engine run of any held-out model was seen before this digest. '
                                 'One incident: during a guard-removal check of this code on 2026-12-17 a mutant without the '
                                 'HELDOUT_CODE_CHANGED guard started the registered loop in a child process. It was stopped after '
                                 'about three minutes at most; its output went to a pipe that was never read or shown, and nothing '
                                 'was written. The check now replaces the job functions by a stop. '
                                 'perturbed_jordan-3, -4, -6, -8 are fixtures of the base delivery (families.suite, depth 2, budget 4) '
                                 'and are exercised by base tests in that small frame; no study has run them in the A17g2 frame '
                                 '(depth 6, budget 64). frank, lesp and dense were written for this study. Code paths were tested on '
                                 'stored A17g2c rows and on one 3x3 pilot matrix that is not a held-out model. The normalisation '
                                 'differs from the Gershgorin shift of the earlier families: it is a deliberate distribution shift.')),
        hypotheses=dict(
            H1='Safety: every held-out single-epoch engine run that the rule predicts feasible completes (0 failures allowed).',
            H2='Mechanism: an engine run (single or two epochs) completes iff, in every epoch and role, the measured calls are <= caps.calls and the peak bit bound is <= caps.bits (exact agreement expected; a time, CPU or memory failure counts against it).',
            H3='Usefulness: of the held-out single-epoch cases whose measured demand is within the caps in every role, the feasibility test admits at least 75 %.',
            H4='Calibration: for every role, measured demand <= upper prediction in at least 95 % of the held-out demand rows.',
            H5='Descriptive: median ratio measured/central per role, and the partition of every admitted single epoch equals that of its multi-epoch pair (A17g2 H1).',
            H6='Measurement identity: for every committed engine epoch the metered calls per role equal the demand measured with lifted limits (0 differences allowed).',
            H7='Dominance: in every complete held-out demand row the generate role has the largest call count (135 of 135 stored rows).',
            H8='Descriptive comparison: coverage and admissions of this model against the frozen A17g2c model on the same rows; no threshold.'),
        analysis=('H1 to H6: a17g2c_study.analyze, unchanged code and thresholds. H7, H8: a17g2d_study.analyze. A demand row with '
                  'an error stays in the file, counts as not feasible and is outside the H4 denominator, as in A17g2c. H1 and H4 '
                  'are primary. A rejected hypothesis is reported as rejected; no third model is fitted and tested on these families.'),
        deviations=('This file is not edited after its digest. Any deviation is listed in A17g2d_AUDIT.md with type, reason, '
                    'timing (before or after the held-out data were seen) and effect on each hypothesis.'),
        failed_runs='A run that does not complete stays in the tables with its status and stored reason; no run is repeated or replaced.',
        code_sha256={c: sha((ROOT / c).read_bytes()) for c in CODE})
    return dict(body, digest=sha(PREREG_TAG + canonical(body)))


def check_preregistration(pre):
    body = {k: v for k, v in pre.items() if k != 'digest'}
    need(pre['digest'] == sha(PREREG_TAG + canonical(body)), 'PREREG_DIGEST')
    need(K2.model_digest(pre['model']) == pre['model_digest'], 'PREREG_MODEL')
    return pre


# ---- phase: held-out ------------------------------------------------------------------------

def heldout(pre, baseline, models=None, demand_work=S3.HELDOUT_WORK, pairs=S3.PAIRS, log=print):
    """Same job mix and order rule as a17g2c_study.heldout, on the given models. `models`,
    `demand_work` and `pairs` are parameters only so that the tests can drive the loop with a
    pilot matrix; the study runs the registered design, and main() passes no override."""
    check_preregistration(pre); model = pre['model']; registered = models is None
    models = Fm.models() if registered else models
    if registered: need(sha(canonical([[l, c] for l, c in models])) == pre['heldout']['models_sha256'], 'HELDOUT_MODELS')
    demand = []; chains = []; runs = []
    jobs = [('demand', label, claim, w) for label, claim in models for w in demand_work]
    jobs += [('chain', label, claim, a) for label, claim in models for a, _ in pairs]
    jobs += [('run', label, claim, p) for label, claim in models for pair in pairs for p in pair]
    random.Random(SEED).shuffle(jobs)
    for kind, label, claim, x in jobs:
        fam = label.rsplit('-', 1)[0]
        if kind == 'demand':
            demand.append(S3.demand_row(fam, label, claim, x)); r = demand[-1]
            log(f"demand {label} w={x} {[r['roles'].get(k, {}).get('calls') for k in K.ROLES]} err={r['error']}")
        elif kind == 'chain':
            chains.append(S3.chain_row(fam, label, claim, *x)); r = chains[-1]
            log(f"chain {label} {x[0]}x{x[1]} {[[e['roles'].get(k, {}).get('calls') for k in K.ROLES] for e in r['rows']]}")
        else:
            row = S3.engine_run(label, claim, *x); row['family'] = fam; runs.append(row)
            log(f"run {label} {x[0]}x{x[1]} {row['status']}")
    for row in runs:
        n = K.dimension(S3.case_claim(row['model'], dict(models)[row['model']])); row['n'] = n
        if row['epochs'] == 1:
            row['predicted_feasible'] = K.feasible(model, n, row['work'], pre['caps']['calls'])[0]
            row['baseline_feasible'] = K.feasible(baseline['model'], n, row['work'], pre['caps']['calls'])[0]
        else: row['rule'] = K.rule(model, n, row['epochs'], row['work'])
    for r in demand:
        r['prediction'] = K.predict(model, r['n'], r['work']); r['baseline_prediction'] = K.predict(baseline['model'], r['n'], r['work'])
    return dict(schema=SCHEMA + '-heldout', preregistration_digest=pre['digest'], baseline_digest=baseline['digest'],
                registered_design=registered, demand=demand, chains=chains, runs=runs)


def analyze(pre, held):
    """H1 to H6 by the A17g2c analysis; H7 (dominance) and H8 (comparison) added."""
    out = S3.analyze(pre, held); rows = K2.complete(held['demand'])
    counts = {x: sum(K2.binding(r) == x for r in rows) for x in K.ROLES}
    out['H7'] = dict(supported=bool(rows) and counts['generate'] == len(rows), rows=len(rows), binding_role=counts)
    singles = [r for r in held['runs'] if r['epochs'] == 1]
    ok = [r for r in singles if all(e['error'] is None and S3._within(e['roles'], pre['caps'])
                                    for e in S3.measured_profile(held, r['model'], 1, r['work']))]
    fams = sorted({r['family'] for r in rows})
    cover = {x: dict(calibrated=sum(r['roles'][x]['calls'] <= r['prediction'][x]['upper'] for r in rows),
                     baseline=sum(r['roles'][x]['calls'] <= r['baseline_prediction'][x]['upper'] for r in rows), rows=len(rows))
             for x in K.ROLES}
    out['H8'] = dict(within_upper=cover, feasible_cases=len(ok),
                     admitted=dict(calibrated=sum(r['predicted_feasible'] for r in ok), baseline=sum(r['baseline_feasible'] for r in ok)),
                     admitted_and_failed=dict(calibrated=sum(r['predicted_feasible'] and r['status'] != 'COMPLETE' for r in singles),
                                              baseline=sum(r['baseline_feasible'] and r['status'] != 'COMPLETE' for r in singles)),
                     families_fully_within_upper={x: sum(all(r['roles'][x]['calls'] <= r['prediction'][x]['upper']
                                                             for r in rows if r['family'] == f) for f in fams) for x in K.ROLES},
                     families=len(fams))
    return out


# ---- files ----------------------------------------------------------------------------------

def write_new(path, obj):
    """Create only; an existing file is an error. Mode from the process umask: the outputs are
    public study data, and no explicit permission mask is set here."""
    with open(path, 'x') as f: f.write(json.dumps(obj, indent=1, sort_keys=True) + '\n')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=('erratum', 'explore', 'register', 'heldout'))
    p.add_argument('--out', required=True, type=Path); p.add_argument('--prereg', type=Path)
    a = p.parse_args(); log = lambda s: print(s, flush=True)
    need(not a.out.exists(), 'OUTPUT_EXISTS'); started = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    tb, hb = ((ROOT / n).read_bytes() for n in SOURCES); bb = (ROOT / BASELINE).read_bytes()
    if a.phase == 'erratum':
        raw = (ROOT / B.TARGET).read_bytes(); obj = B.erratum(json.loads(raw), sha(raw))
    elif a.phase == 'explore':
        obj = explore(pooled_rows(json.loads(tb), json.loads(hb)), K.caps())
        obj['sources'] = {n: sha(b) for n, b in zip(SOURCES, (tb, hb))}
    elif a.phase == 'register':
        obj = preregistration(tb, hb, bb)
    else:
        pre = check_preregistration(json.loads(a.prereg.read_text()))
        need(pre['code_sha256'] == {c: sha((ROOT / c).read_bytes()) for c in CODE}, 'HELDOUT_CODE_CHANGED')
        obj = heldout(pre, S3.check_preregistration(json.loads(bb)), log=log); obj['analysis'] = analyze(pre, obj)
        obj.update(started_utc=started, finished_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), host=S3.host(),
                   code_sha256={c: sha((ROOT / c).read_bytes()) for c in CODE})
    write_new(a.out, obj)


if __name__ == '__main__':
    main()
