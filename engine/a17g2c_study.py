"""A17g2c study: cost model per probe, pre-registered test of the capped single-epoch rule.

Phases, each written once to its own file and never overwritten:
  training   exact demand per role (a17g2c_cost.demand) for the A17g2 training families
             jordan, diagonal, companion at eps 1/2 and work 9, 17, 33, 65, 129
  register   fit on the training rows, freeze model, rule, held-out design, hypotheses and the
             analysis in A17g2c_PREREGISTRATION.json with a digest; committed and pushed before
             any held-out run
  heldout    families never used for fitting: hatano_nelson (n = 3, 4, 5, 6, 8; disclosed: one
             outcome known from A17g2) and grcar, kahan, householder (same sizes, never run):
             exact demand at work 33, 65, 129 and real engine runs at 1x33, 1x65, 1x129, 2x17,
             2x33, 2x65 through the delivered path
  analysis   pure function of the stored rows

Usage (inside engine/):
  python a17g2c_study.py training --out A17g2c_TRAINING.json
  python a17g2c_study.py register --training A17g2c_TRAINING.json --out A17g2c_PREREGISTRATION.json
  python a17g2c_study.py heldout  --prereg A17g2c_PREREGISTRATION.json --out A17g2c_HELDOUT.json
"""
from fractions import Fraction as F
from pathlib import Path
from statistics import median
import argparse, json, os, platform, random, secrets, sqlite3, tempfile, time
import a17g_adaptive as G
import a17g2_design as Dn
import a17g2_study as St
import a17g2b_study as S2
import a17g2b_measure as M
import a17g2c_cost as K
import families
from cg_contract import sha, canonical, need, load, Invalid

ROOT = Path(__file__).resolve().parent
SCHEMA = 'cg-a17g2c-v1'
SEED = 20261215
EPSILON = '1/2'
TRAINING_FAMILIES = ('jordan', 'diagonal', 'companion')
TRAINING_WORK = (9, 17, 33, 65, 129)
HELDOUT_FAMILIES = ('hatano_nelson', 'grcar', 'kahan', 'householder')
HELDOUT_SIZES = (3, 4, 5, 6, 8)
HELDOUT_WORK = (33, 65, 129)
PAIRS = (((2, 17), (1, 33)), ((2, 33), (1, 65)), ((2, 65), (1, 129)))
CODE = ('a17g2c_cost.py', 'a17g2c_study.py')


def case_claim(label, claim, eps=EPSILON, epochs=1, work=9):
    """The claim exactly as the delivered plan stores it."""
    return G.S.plan([(label, claim)], [eps], epochs, work)['cases'][0]['claim']


def heldout_models():
    out = []
    for fam in HELDOUT_FAMILIES:
        if fam == 'hatano_nelson': out += Dn.family(fam)
        else: out += [(f'{fam}-{n}', Dn._claim(families.make(fam, n)['claim']['matrix'])) for n in HELDOUT_SIZES]
    return out


def demand_row(family, label, claim, work):
    c = case_claim(label, claim, work=work)
    return dict(K.demand(c, work), family=family, model=label, n=K.dimension(c), claim_sha256=sha(canonical(c)))


def chain_row(family, label, claim, epochs, work):
    """Measured demand of every epoch of a k x w job (descriptive, used for H2 and H6)."""
    c = case_claim(label, claim, epochs=epochs, work=work)
    return dict(family=family, model=label, n=K.dimension(c), epochs=epochs, work=work, claim_sha256=sha(canonical(c)),
                rows=K.demand_chain(c, epochs, work))


# ---- phase: training ------------------------------------------------------------------------

def training(log=print):
    jobs = [(f, label, claim, w) for f in TRAINING_FAMILIES for label, claim in Dn.family(f) for w in TRAINING_WORK]
    random.Random(SEED).shuffle(jobs); rows = []
    for f, label, claim, w in jobs:
        rows.append(demand_row(f, label, claim, w)); r = rows[-1]
        log(f"{label} w={w} {[r['roles'].get(x, {}).get('calls') for x in K.ROLES]} err={r['error']}")
    return dict(schema=SCHEMA + '-training', status='EXPLORATORY_TRAINING_DATA', epsilon=EPSILON, rows=rows)


# ---- phase: register ------------------------------------------------------------------------

def preregistration(training_bytes):
    t = json.loads(training_bytes); model = K.fit([dict(r) for r in t['rows']])
    body = dict(
        schema=SCHEMA + '-preregistration', release='HOLD', status='FROZEN_BEFORE_HELDOUT_RUNS',
        question='Can a single epoch be admitted before the run by predicting the metered arithmetic per worker role?',
        caps=K.caps(), margin=repr(K.MARGIN),
        training=dict(file='A17g2c_TRAINING.json', sha256=sha(training_bytes), families=list(TRAINING_FAMILIES),
                      work=list(TRAINING_WORK), epsilon=EPSILON, rows=len(t['rows'])),
        model=model, model_digest=K.model_digest(model),
        rule='replace k x w by 1 x (1 + 4 splits(k, w)) iff every role upper prediction at probes = 1 + 4 splits is <= caps.calls and 1 + 4 splits <= 129; else keep k x w',
        model_choice=('The regressor is the reported probe count, chosen after looking at the training rows and before any held-out run: '
                      'several training epochs stop before their work limit (diagonal, jordan, companion-5..7 at work 129), so a fit on work '
                      'would mix cost per probe with early stopping. Prediction at probes = work is an upper bound on the probe count. '
                      'Margin 1.25 and the max-residual envelope were fixed in code before training.'),
        heldout=dict(families=list(HELDOUT_FAMILIES), sizes=list(HELDOUT_SIZES), demand_work=list(HELDOUT_WORK),
                     chains=[list(a) for a, _ in PAIRS], pairs=[[list(a), list(b)] for a, b in PAIRS], epsilon=EPSILON, seed=SEED,
                     n_range='training n = 2..7; held-out n = 8 is an extrapolation and stays in every table',
                     disclosure=('hatano_nelson is the A17g2 held-out family; its A17g2 outcomes up to 2x33 and 1x66 were known (hatano_nelson-8 HOLD_FAILED at 1x65 and 1x66, every other run COMPLETE, hatano_nelson-8 at 1x33 included; 2x65 and 1x129 never run) '
                                 'and the generate demand of hatano_nelson-8 at work 33 (1 440 574) and 65 (2 645 496) were known before this plan. '
                                 'grcar, kahan and householder were never run before. companion-7 at 2x65 (training family) was observed to fail in '
                                 'its second epoch with independent demand 2 082 033 during code testing.')),
        hypotheses=dict(
            H1='Safety: every held-out single-epoch engine run that the rule predicts feasible completes (0 failures allowed).',
            H2='Mechanism: an engine run (single or two epochs) completes iff, in every epoch and role, the measured calls are <= caps.calls and the peak bit bound is <= caps.bits (exact agreement expected; a time, CPU or memory failure counts against it).',
            H3='Usefulness: of the held-out single-epoch cases whose measured demand is within the caps in every role, the feasibility test admits at least 75 %.',
            H4='Calibration: for every role, measured demand <= upper prediction in at least 95 % of the held-out demand rows.',
            H5='Descriptive: median ratio measured/central per role, and the partition of every admitted single epoch equals that of its multi-epoch pair (A17g2 H1).',
            H6='Measurement identity: for every committed engine epoch the metered calls per role equal the demand measured with lifted limits (0 differences allowed).'),
        failed_runs='A run that does not complete stays in the tables with its status and stored reason; no run is repeated or replaced.',
        code_sha256={c: sha((ROOT / c).read_bytes()) for c in CODE})
    return dict(body, digest=sha(b'CG-A17G2C-PREREGISTRATION-V1\0' + canonical(body)))


def check_preregistration(pre):
    body = {k: v for k, v in pre.items() if k != 'digest'}
    need(pre['digest'] == sha(b'CG-A17G2C-PREREGISTRATION-V1\0' + canonical(body)), 'PREREG_DIGEST')
    need(K.model_digest(pre['model']) == pre['model_digest'], 'PREREG_MODEL')
    return pre


# ---- phase: held-out ------------------------------------------------------------------------

def failure_reasons(root):
    """Result strings of FAILED or ABANDONED operations in the authority metadata, read-only.
    Diagnostic only: read without the HMAC check, never used for a decision."""
    out = []
    for p in sorted(Path(root).rglob('authority.sqlite')):
        con = sqlite3.connect(p.resolve().as_uri() + '?mode=ro', uri=True)
        try: raw = con.execute('SELECT meta FROM authority WHERE id=1').fetchone()
        finally: con.close()
        if raw is None: continue
        for e in load(raw[0], 1 << 20).get('events', []):
            if e.get('status') in ('FAILED', 'ABANDONED'): out.append(dict(kind=e.get('kind'), status=e['status'], result=str(e.get('result'))[:200]))
    return out


def engine_run(label, claim, epochs, work):
    """Real run through A17d/A17f/strict_records. For a run that does not complete, the stored
    reason and observations of its failed epoch are read from the job snapshot."""
    row = dict(model=label, epsilon=EPSILON, epochs=epochs, work=work)
    with tempfile.TemporaryDirectory(prefix='cg-a17g2c-') as d:
        root = Path(d).resolve() / 'w'; key = secrets.token_bytes(32)
        plan = G.S.plan([(label, claim)], [EPSILON], epochs, work); head = G.W.init(root, key, plan)['head']
        t = time.perf_counter_ns()
        try: head, status = St.execute(root, key, head)
        except Invalid as e: status = 'INVALID:' + str(e)[:60]
        row.update(status=status, runner_wall_us=(time.perf_counter_ns() - t) // 1000)
        jobs = [load(b, M.MAX_SNAPSHOT) for b in M.snapshots(root).values()]
        events = [e for j in jobs for e in j['events']]
        row['epoch_status'] = [e['status'] for e in events]
        row['demand'] = [{x: (e['observations'].get(x) or {}).get('arithmetic', {}).get('method_calls') for x in K.ROLES} for e in events]
        row['failure_reason'] = failure_reasons(root)
        if status == 'COMPLETE':
            records, _ = G.strict_records(root, key, head); r = records[0]['response']; cells = S2.cells_of(r)
            row.update(interval=r['data']['area']['interval'], leaves=len(cells), cells_sha256=St.signature(cells))
    return row


def heldout(pre, log=print):
    check_preregistration(pre); model = pre['model']; models = heldout_models()
    demand = []; chains = []; runs = []
    jobs = [('demand', label, claim, w) for label, claim in models for w in HELDOUT_WORK]
    jobs += [('chain', label, claim, a) for label, claim in models for a, _ in PAIRS]
    jobs += [('run', label, claim, p) for label, claim in models for pair in PAIRS for p in pair]
    random.Random(SEED).shuffle(jobs)
    for kind, label, claim, x in jobs:
        fam = label.rsplit('-', 1)[0]
        if kind == 'demand':
            demand.append(demand_row(fam, label, claim, x)); r = demand[-1]
            log(f"demand {label} w={x} {[r['roles'].get(k, {}).get('calls') for k in K.ROLES]} err={r['error']}")
        elif kind == 'chain':
            chains.append(chain_row(fam, label, claim, *x)); r = chains[-1]
            log(f"chain {label} {x[0]}x{x[1]} {[[e['roles'].get(k, {}).get('calls') for k in K.ROLES] for e in r['rows']]}")
        else:
            row = engine_run(label, claim, *x); row['family'] = fam; runs.append(row)
            log(f"run {label} {x[0]}x{x[1]} {row['status']}")
    for row in runs:
        n = K.dimension(case_claim(row['model'], dict(models)[row['model']]))
        row['n'] = n
        if row['epochs'] == 1: ok, p = K.feasible(model, n, row['work']); row['predicted_feasible'] = ok
        else: row['rule'] = K.rule(model, n, row['epochs'], row['work'])
    for r in demand:
        r['prediction'] = K.predict(model, r['n'], r['work'])
    return dict(schema=SCHEMA + '-heldout', preregistration_digest=pre['digest'], demand=demand, chains=chains, runs=runs)


# ---- analysis -------------------------------------------------------------------------------

def _within(roles, caps):
    """The meter admits a role iff its calls stay <= the limit (a10 Meter.charge raises on call
    limit + 1; native kernels get the remaining budget) and its peak bit bound <= the bit limit."""
    return set(roles) == set(K.ROLES) and all(roles[x]['calls'] <= caps['calls'] and roles[x]['peak_bits'] <= caps['bits'] for x in K.ROLES)


def measured_profile(held, model, epochs, work):
    """Measured per-epoch demand rows of one engine profile: the single-epoch demand row for
    1 x w, the chained rows for k x w."""
    if epochs == 1: return [next(r for r in held['demand'] if r['model'] == model and r['work'] == work)]
    return next(c for c in held['chains'] if c['model'] == model and c['epochs'] == epochs and c['work'] == work)['rows']


def analyze(pre, held):
    def need_ok(rows): return all(r['error'] is None and _within(r['roles'], pre['caps']) for r in rows)
    runs = held['runs']; singles = [r for r in runs if r['epochs'] == 1]
    prof = {id(r): measured_profile(held, r['model'], r['epochs'], r['work']) for r in runs}
    h1 = [r for r in singles if r['predicted_feasible'] and r['status'] != 'COMPLETE']
    h2 = [dict(model=r['model'], profile=f"{r['epochs']}x{r['work']}", status=r['status'], demand_within_cap=need_ok(prof[id(r)]))
          for r in runs if (r['status'] == 'COMPLETE') != need_ok(prof[id(r)])]
    feasible_cases = [r for r in singles if need_ok(prof[id(r)])]
    admitted = [r for r in feasible_cases if r['predicted_feasible']]
    calib = {}
    for x in K.ROLES:
        rows = [r for r in held['demand'] if r['error'] is None and x in r['roles']]
        ratio = [r['roles'][x]['calls'] / r['prediction'][x]['central'] for r in rows]
        calib[x] = dict(rows=len(rows), within_upper=sum(r['roles'][x]['calls'] <= r['prediction'][x]['upper'] for r in rows),
                        median_ratio=median(ratio) if ratio else None, max_ratio=max(ratio) if ratio else None)
    identity = []
    for r in runs:
        for k, (seen, ms) in enumerate(zip(r['demand'], prof[id(r)])):
            if all(v is not None for v in seen.values()):
                identity.append(seen == {x: ms['roles'].get(x, {}).get('calls') for x in K.ROLES})
    pairs = []
    for r in runs:
        if r['epochs'] != 2: continue
        single = next(s for s in singles if s['model'] == r['model'] and s['work'] == 1 + 4 * Dn.splits(2, r['work']))
        both = r['status'] == single['status'] == 'COMPLETE'
        pairs.append(dict(model=r['model'], requested=f"2x{r['work']}", replaced=r['rule']['replaced'], reason=r['rule']['reason'],
                          multi=r['status'], single=single['status'], multi_demand_within_cap=need_ok(prof[id(r)]),
                          same_partition=(r['cells_sha256'] == single['cells_sha256']) if both else None,
                          chosen_completes=(single if r['rule']['replaced'] else r)['status'] == 'COMPLETE'))
    errors = [dict(model=r['model'], work=r['work'], error=r['error']) for r in held['demand'] if r['error']]
    return dict(
        H1=dict(supported=not h1 and bool(singles), predicted_feasible=sum(r['predicted_feasible'] for r in singles),
                failures=[dict(model=r['model'], work=r['work'], status=r['status']) for r in h1]),
        H2=dict(supported=not h2 and bool(runs), runs=len(runs), disagreements=h2),
        H3=dict(supported=bool(feasible_cases) and F(len(admitted), len(feasible_cases)) >= F(3, 4),
                feasible_cases=len(feasible_cases), admitted=len(admitted)),
        H4=dict(supported=all(c['rows'] and F(c['within_upper'], c['rows']) >= F(95, 100) for c in calib.values()), roles=calib),
        H5=dict(pairs=pairs, admitted_same_partition=all(p['same_partition'] is not False for p in pairs if p['replaced'])),
        H6=dict(supported=bool(identity) and all(identity), committed_epochs=len(identity), equal=sum(identity)),
        demand_errors=errors,
        decisions=dict(replaced=sum(p['replaced'] for p in pairs), kept=sum(not p['replaced'] for p in pairs),
                       replaced_and_single_failed=sum(p['replaced'] and p['single'] != 'COMPLETE' for p in pairs),
                       kept_but_single_completed=sum((not p['replaced']) and p['single'] == 'COMPLETE' for p in pairs),
                       chosen_completes=sum(p['chosen_completes'] for p in pairs),
                       requested_completes=sum(p['multi'] == 'COMPLETE' for p in pairs)))


def write_new(path, obj):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, 'w') as f: f.write(json.dumps(obj, indent=1, sort_keys=True) + '\n')


def host():
    return dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(), cpus=os.cpu_count())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=('training', 'register', 'heldout'))
    p.add_argument('--out', required=True, type=Path); p.add_argument('--training', type=Path); p.add_argument('--prereg', type=Path)
    a = p.parse_args(); log = lambda s: print(s, flush=True)
    need(not a.out.exists(), 'OUTPUT_EXISTS'); started = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    if a.phase == 'training':
        obj = training(log)
    elif a.phase == 'register':
        obj = preregistration(a.training.read_bytes())
    else:
        pre = check_preregistration(json.loads(a.prereg.read_text())); obj = heldout(pre, log)
        obj['analysis'] = analyze(pre, obj)
    if a.phase != 'register':
        obj.update(started_utc=started, finished_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), host=host(),
                   code_sha256={c: sha((ROOT / c).read_bytes()) for c in CODE})
    write_new(a.out, obj)


if __name__ == '__main__':
    main()
