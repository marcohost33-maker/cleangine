"""A17g2k study: which epsilon next? Four rules against the best and the average batch, on matrices never run before.

A series is one matrix with one or two computed sources and five candidates that differ in epsilon only. Every rule names the
candidates to run next, for batches of 1, 2 and 3; a decision counts if more candidates are open than the batch takes. Then ALL candidates are run (a17g2j_run, both delivered verifiers), so that the gain of every possible
batch is known: the open area it removes over all five candidates, inclusion between them used (a17g2_coverage.realized).

  width      A17g: the widest intervals first, ties by the digest of the claim
  uniform    A17g2: coverage with a uniform prior and an ideal classifier, greedy
  rates      the proposal of the roadmap: the same prior with separate rates for INSIDE and OUTSIDE, estimated from the sources
  forecast   a17g2k_forecast: the cells a run will decide, foretold by the planner
  best, mean over all batches of the same size, known only afterwards

  --part exploration   families of earlier stages. For building the rules and choosing thresholds. Not evidence.
  --part preregister   design, hypotheses, decision rules and code digests. Pushed before the first held-out run.
  --part heldout       refuses to start unless design and code equal the registration.
  --part evaluate      reads rows, verifies every certificate again, repeats every choice and applies the decision rules.

Rows, shards, files and decision rules as in a17g2j_study: one synced line per series, forecasts are made before the runs, a failed run is a
row with its reason and is not repeated, missing evidence never helps a hypothesis (CG-M70).
"""
from multiprocessing import Pool
from pathlib import Path
import argparse, gzip, itertools, json, os, platform, time
import a14_checker as I
import a17g2_coverage as C
import a17g2h_study as T
import a17g2j_run as R
import a17g2j_study as J
import a17g2k_forecast as K
import a9_partition as V
from cg_contract import F, Invalid, canonical, need, parse, sha

ROOT = Path(__file__).resolve().parent
HEADER = 'cg-a17g2k-header-v1'; ROW = 'cg-a17g2k-row-v1'; REGISTRATION = 'cg-a17g2k-preregistration-v1'; EVALUATION = 'cg-a17g2k-evaluation-v1'
MODULES = ('a17g2k_forecast.py', 'a17g2k_study.py', 'a17g2_coverage.py', *J.MODULES)
RULES = ('width', 'uniform', 'rates', 'forecast'); SIZES = (1, 2, 3); LIMITS = T.LIMITS
KINDS = dict(between=dict(sources=('1/4', '3/4'), candidates=('5/16', '3/8', '1/2', '5/8', '11/16'), source_work=17, work=33, offset=('0', '0')),
             spread=dict(sources=('1/2', '1'), candidates=('1/4', '3/8', '3/4', '5/4', '3/2'), source_work=9, work=33, offset=('1/9', '1/11')),
             below=dict(sources=('1',), candidates=('1/4', '3/8', '1/2', '5/8', '3/4'), source_work=17, work=17, offset=('0', '0')),
             above=dict(sources=('1/2',), candidates=('1/4', '3/4', '1', '5/4', '3/2'), source_work=9, work=65, offset=('1/5', '-1/7')))
RADIUS = 2; DEPTH = 6; BUDGET = 64
EXPLORATION = dict(families=('perturbed_jordan', 'frank', 'lesp', 'dense'), n=(2, 3, 5, 8))
HELDOUT = dict(families=('forsythe', 'staircase', 'cyclic_w', 'absdist', 'triones', 'lauchli', 'hess6', 'dense6'), n=(2, 3, 5, 8))
SEED = 20261229
MIN_SHARE = F(98, 100); MAX_ERROR = F(3, 100); MAX_CPU = F(1, 5)
HYPOTHESES = (
    dict(id='H1', name='soundness', kind='universal', statement='No verifier rejects a certificate, and no certificates of a series contradict each other when their cells are transferred between the epsilons.',
         falsified_if='one rejected certificate or one contradiction'),
    dict(id='H2', name='never below the average', kind='universal', statement='In every series and for every batch size the batch of the forecast gains at least as much as the average batch of that size. The objective of A17g2 failed this in 22 of 60 cases. Not a theorem.',
         falsified_if='one decision with a smaller gain than the mean over all batches of that size'),
    dict(id='H3', name='close to the best batch', kind='total', statement='Summed over all planned decisions the forecast reaches at least 98 % of the gain of the best batches, which are known only afterwards.',
         falsified_if='total gain of forecast < 98/100 of the total gain of the best batches'),
    dict(id='H4', name='accuracy', kind='total', statement='Summed over all planned decisions the foretold and the real gain of the chosen batch differ by at most 3 % of the real gain.',
         falsified_if='sum of the absolute differences > 3/100 of the total gain of forecast'),
    dict(id='H5', name='better in every family', kind='universal', statement='The family is the independent unit: in each of the eight families the summed gain of the forecast is larger than that of the width rule and than that of the uniform prior. For one of the two rules all eight would agree by chance with probability 1/256.',
         falsified_if='one family in which the summed gain is not larger than that of one of the two rules'),
    dict(id='H6', name='proposal of the roadmap', kind='total', statement='Summed over all planned decisions separate rates for INSIDE and OUTSIDE gain more than the uniform prior of A17g2.',
         falsified_if='total gain of rates <= total gain of uniform'),
    dict(id='H7', name='cost', kind='total', statement='Summed over all planned series the forecasts for all candidates take at most a fifth of the CPU time that the runs of these candidates take in their three roles.',
         falsified_if='total CPU time of the forecasts > 1/5 of the total CPU time of the candidate runs'),
)
DESCRIPTIVE = ('gains per kind, family, dimension and batch size', 'decisions below the average and equal to the best batch per rule', 'tiles foretold, decided and both', 'forecasts that change when they are made again', 'estimated rates')


# ---- design ---------------------------------------------------------------------------------

def raw(family, n):
    """Exact entries (re, im) of a held-out family; i, j from 0."""
    def fill(f): return [[tuple(map(F, f(i, j))) for j in range(n)] for i in range(n)]
    if family == 'forsythe': return fill(lambda i, j: (1 if j == i + 1 else F(1, 16) if (i, j) == (n - 1, 0) else 0, 0))                    # Jordan block with a small corner
    if family == 'staircase': return fill(lambda i, j: (F(1, i + 1), 0) if j <= i else (0, F(1, 2)) if j == i + 1 else (0, 0))             # lower Hessenberg, complex superdiagonal
    if family == 'cyclic_w': return fill(lambda i, j: (F(i + 1, 2), F(-i, 3)) if j == (i + 1) % n else (0, 0))                              # weighted cyclic shift
    if family == 'absdist': return fill(lambda i, j: (abs(i - j), F(i, 2) if i == j else 0))                                                # complex symmetric
    if family == 'triones': return fill(lambda i, j: (1 if j > i else 0, F(i, 2) if i == j else 0))
    if family == 'lauchli': return fill(lambda i, j: (1 if i == 0 else F(i, 2) if i == j else 0, 0))
    g = T.lcg(SEED + n)
    if family == 'hess6': return [[(F(next(g) % 13 - 6, 4), F(next(g) % 13 - 6, 4)) if j >= i - 1 else (F(0), F(0)) for j in range(n)] for i in range(n)]
    need(family == 'dense6', 'STUDY_FAMILY'); return [[(F(next(g) % 11 - 5, 2), F(next(g) % 11 - 5, 2)) for _ in range(n)] for _ in range(n)]


def matrix(family, n):
    if family in EXPLORATION['families']: return J.matrix(family, n)
    return [[[str(x), str(y)] for x, y in r] for r in T.D.normalise(raw(family, n))]


def claims(family, n, kind):
    """(sources, candidates): claims that differ in epsilon only."""
    k = KINDS[kind]; a = matrix(family, n); c = [F(round(4 * sum(F(a[i][i][z]) for i in range(n)) / n), 4) + F(k['offset'][z]) for z in (0, 1)]
    make = lambda e: dict(schema='cg-a3-claim-v1', matrix=a, epsilon=e, domain=[str(v) for v in (c[0] - RADIUS, c[0] + RADIUS, c[1] - RADIUS, c[1] + RADIUS)], depth=DEPTH, budget=BUDGET, target_unknown='1/3')
    return [make(e) for e in k['sources']], [make(e) for e in k['candidates']]


def label(x): return f"{x['family']}-{x['n']}-{x['kind']}"
def plan(part):
    """Planned series in a fixed order that spreads the sizes over the shards."""
    p = dict(exploration=EXPLORATION, heldout=HELDOUT)[part]; out = []
    for n in p['n']:
        for kind in KINDS:
            for f in p['families']: s, c = claims(f, n, kind); out.append(dict(family=f, n=n, kind=kind, source_work=KINDS[kind]['source_work'], work=KINDS[kind]['work'], sources=s, candidates=c))
    return out


plain = T.plain
def design(part): return dict(kinds=KINDS, sizes=SIZES, rules=RULES, limits=LIMITS, seed=SEED, plan=[dict(label=label(x), claims_sha256=sha(canonical([x['sources'], x['candidates']]))) for x in plan(part)])
def code(): return {m: sha((ROOT / m).read_bytes()) for m in MODULES}


# ---- running --------------------------------------------------------------------------------

def attempt(o, work):
    t = time.monotonic_ns()
    try: z = R.run(o, work, None, **LIMITS)
    except Invalid as e: return dict(status='FAILED', reason=str(e)[:300], wall_us=(time.monotonic_ns() - t) // 1000)
    return dict(status='VERIFIED', certificate=z['certificate'], probes=z['telemetry']['epoch_probes_reported'], wall_us=(time.monotonic_ns() - t) // 1000, calls={k: v['arithmetic']['method_calls'] for k, v in z['roles'].items()}, cpu_us={k: v['child_cpu_us'] for k, v in z['roles'].items()})


def measure(x):
    """The forecasts are made before any candidate is run."""
    t = time.process_time_ns(); f = [K.forecast(o, x['work']) for o in x['candidates']]; t = (time.process_time_ns() - t) // 1000
    return dict(schema=ROW, label=label(x), **{k: x[k] for k in ('family', 'n', 'kind', 'source_work', 'work', 'sources', 'candidates')}, forecasts=f, forecast_cpu_us=t,
                source_runs=[attempt(o, x['source_work']) for o in x['sources']], candidate_runs=[attempt(o, x['work']) for o in x['candidates']])


# ---- rules ----------------------------------------------------------------------------------

def rates(sources):
    """Shares of INSIDE and OUTSIDE area that a run resolves, from the sources; open area is given half to each side."""
    a = {t: F(0) for t in ('INSIDE', 'OUTSIDE', 'UNKNOWN')}
    for o, c in sources:
        for x in c['leaves']: a[x['proof']['tag']] += F(1, 1 << len(x['path']))
    return [a[t] / (a[t] + a['UNKNOWN'] / 2) if a[t] else F(0) for t in K.TAGS]


def expected(inst, batch, rin, rout):
    """a17g2_coverage.expected with one rate per side: a tile that is INSIDE for t is resolved by a batch member s <= t with rate rin, an OUTSIDE one by s >= t with rate rout."""
    rel = inst['rel']; total = F(0)
    for members, cells in C.classes(inst).items():
        picks = [s for s in batch if s in members]; labs = C.labelings(inst, members); acc = F(0)
        for ins in labs:
            for t in members: inside = t in ins; hit = sum(1 for s in picks if (s in ins) == inside and (rel[s][t] if inside else rel[t][s])); acc += 1 - (1 - (rin if inside else rout)) ** hit
        total += cells * acc / len(labs)
    return total * inst['unit']


def pick(rule, inst, n, size, sources, forecasts):
    """The batch of a rule. No rule sees an outcome."""
    if rule == 'width': return C.prefix(inst, size)
    if rule == 'uniform': return C.greedy(inst, size)[0]
    if rule == 'rates': r = rates(sources); return list(K.best(inst, size, lambda b: expected(inst, b, *r)))
    return list(K.choose(inst, n, forecasts, size)[0])


# ---- evaluation -----------------------------------------------------------------------------

def inspect(row):
    """Facts of one planned row, from certificates verified here."""
    runs = [*row['source_runs'], *row['candidate_runs']]; claims_ = [*row['sources'], *row['candidates']]; out = dict(label=row['label'], read=False, rejected=[i for i, r in enumerate(runs) if T.rejected(r)], contradiction=False, reasons=[r['reason'] for r in runs if r['status'] != 'VERIFIED'])
    for i, (o, r) in enumerate(zip(claims_, runs)):
        if r['status'] != 'VERIFIED': continue
        try: need(V.verify(o, r['certificate'])['interval'] == I.verify(o, r['certificate'])['interval'], 'STUDY_INTERVALS')
        except (Invalid, KeyError, TypeError) as e: out['rejected'].append(i); out['reasons'].append('EVALUATION:' + str(e)[:200])
    if out['reasons'] or out['rejected']: return out
    s = [(o, r['certificate']) for o, r in zip(row['sources'], row['source_runs'])]
    try:
        inst, n = K.instance(s, row['candidates']); real = [K.masks(K.decided(r['certificate']), n) for r in row['candidate_runs']]; told = [K.masks(f, n) for f in row['forecasts']]; everything = C.realized(inst, real, range(len(real)))
    except Invalid as e: out['contradiction'] = str(e) == 'TRANSFER_CONTRADICTION'; out['reasons'].append(str(e)[:200]); return out
    tiles = lambda x: x[0].bit_count() + x[1].bit_count()
    out.update(read=True, width=str(sum((C.width(inst, i) for i in range(len(real))), F(0))), all=str(everything), rates=[str(v) for v in rates(s)], same=[f == K.forecast(o, row['work']) for f, o in zip(row['forecasts'], row['candidates'])],
               tiles=dict(told=sum(map(tiles, told)), real=sum(map(tiles, real)), both=sum((a & c).bit_count() + (b & d).bit_count() for (a, b), (c, d) in zip(told, real))), forecast_cpu_us=row['forecast_cpu_us'],
               run_cpu_us=sum(sum(r['cpu_us'].values()) for r in row['candidate_runs']), probes=sum(r['probes'] for r in row['candidate_runs']), sizes={})
    for size in SIZES:
        if len(C.eligible(inst)) <= size: continue                                       # nothing to choose
        subsets = list(itertools.combinations(C.eligible(inst), size)); value = {b: C.realized(inst, real, b) for b in subsets}
        out['sizes'][str(size)] = dict(best=str(max(value.values())), mean=str(sum(value.values(), F(0)) / len(value)), worst=str(min(value.values())), foretold=str(K.choose(inst, n, row['forecasts'], size)[1]),
                                       rules={r: dict(batch=sorted(b := pick(r, inst, n, size, s, row['forecasts'])), gain=str(C.realized(inst, real, b))) for r in RULES})
    return out


def decisions(facts): return [(x, x['sizes'][str(k)]) for x in facts if x['read'] for k in x['sizes']]


def judge(facts, planned, family):
    """Verdicts from the facts of the rows that belong to the design, by CG-M70."""
    rows = [facts.get(k) for k in planned]; out = {}; read = lambda x: x is not None and x['read']; gain = lambda x, r: sum((F(s['rules'][r]['gain'] if r in RULES else s[r]) for s in x['sizes'].values()), F(0))

    def universal(bad):
        if any(x is not None and bad(x) for x in rows): return 'FALSIFIED'
        return 'NOT_FALSIFIED' if rows and all(map(read, rows)) else 'INCONCLUSIVE'

    def total(bad):
        """`bad` gives, per series, a number whose sum has to stay at 0 or below."""
        if not rows or not all(map(read, rows)): return 'INCONCLUSIVE'
        return 'FALSIFIED' if sum(map(bad, rows), F(0)) > 0 else 'NOT_FALSIFIED'

    out['H1'] = universal(lambda x: x['rejected'] or x['contradiction'])
    out['H2'] = universal(lambda x: x['read'] and any(F(s['rules']['forecast']['gain']) < F(s['mean']) for s in x['sizes'].values()))
    out['H3'] = total(lambda x: MIN_SHARE * gain(x, 'best') - gain(x, 'forecast'))
    out['H4'] = total(lambda x: sum(abs(F(s['foretold']) - F(s['rules']['forecast']['gain'])) for s in x['sizes'].values()) - MAX_ERROR * gain(x, 'forecast'))
    groups = [[facts.get(k) for k in planned if family[k] == f] for f in dict.fromkeys(family[k] for k in planned)]; full = [g for g in groups if all(map(read, g))]
    out['H5'] = 'FALSIFIED' if any(sum(gain(x, 'forecast') - gain(x, r) for x in g) <= 0 for g in full for r in ('width', 'uniform')) else 'NOT_FALSIFIED' if groups and len(full) == len(groups) else 'INCONCLUSIVE'
    more = total(lambda x: gain(x, 'uniform') - gain(x, 'rates')); equal = more == 'NOT_FALSIFIED' and sum(gain(x, 'uniform') - gain(x, 'rates') for x in rows) == 0; out['H6'] = 'FALSIFIED' if equal else more
    out['H7'] = total(lambda x: x['forecast_cpu_us'] - MAX_CPU * x['run_cpu_us'])
    return out


def totals(facts):
    d = decisions(facts); g = {r: sum((F(s['rules'][r]['gain']) for _, s in d), F(0)) for r in RULES}; g.update({k: sum((F(s[k]) for _, s in d), F(0)) for k in ('best', 'mean', 'worst')}); full = [x for x in facts if x['read']]
    return dict(series=len(full), decisions=len(d), gain={k: str(v) for k, v in g.items()}, share_of_best={k: round(float(v / g['best']), 4) if g['best'] else None for k, v in g.items()},
                below_mean={r: sum(F(s['rules'][r]['gain']) < F(s['mean']) for _, s in d) for r in RULES}, equal_to_best={r: sum(F(s['rules'][r]['gain']) == F(s['best']) for _, s in d) for r in RULES},
                error=str(sum((abs(F(s['foretold']) - F(s['rules']['forecast']['gain'])) for _, s in d), F(0))), tiles={k: sum(x['tiles'][k] for x in full) for k in ('told', 'real', 'both')}, forecast_changed=sum(not v for x in full for v in x['same']),
                forecast_cpu_us=sum(x['forecast_cpu_us'] for x in full), run_cpu_us=sum(x['run_cpu_us'] for x in full), probes=sum(x['probes'] for x in full))


def evaluate(rows, part):
    p = plan(part); want = {label(x): x for x in p}; names = [r.get('label') for r in rows]; seen = {}; outside = []
    for k, r in zip(names, rows):
        x = want.get(k)
        if r.get('schema') == ROW and x is not None and names.count(k) == 1 and all(plain(x[f]) == r.get(f) for f in ('sources', 'candidates', 'source_work', 'work')): seen[k] = r
        else: outside.append(k)
    with Pool() as pool: facts = dict(zip(seen, pool.map(inspect, seen.values(), chunksize=1)))
    groups = {g: {str(v): totals([facts[k] for k, x in want.items() if k in facts and x[g] == v]) for v in dict.fromkeys(x[g] for x in p)} for g in ('kind', 'family', 'n')}
    groups['size'] = {str(k): totals([dict(x, sizes={j: v for j, v in x['sizes'].items() if j == str(k)}) if x['read'] else x for x in facts.values()]) for k in SIZES}
    return dict(schema=EVALUATION, part=part, release='HOLD', planned=len(p), rows=len(rows), counted=len(facts), outside=outside, missing=[k for k in want if k not in facts],
                hypotheses=judge(facts, list(want), {k: x['family'] for k, x in want.items()}), total=totals(list(facts.values())), by=groups, facts=[facts[k] for k in want if k in facts])


# ---- files ----------------------------------------------------------------------------------

def content(path): raw = Path(path).read_bytes(); return gzip.decompress(raw) if Path(path).suffix == '.gz' else raw


def registration(known):
    d = plain(design('heldout'))
    return dict(schema=REGISTRATION, release='HOLD', status='REGISTERED_BEFORE_HELDOUT_RUNS', written_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), design=d, design_sha256=sha(canonical(d)), code_sha256=code(),
                known=[dict(file=Path(p).name, sha256=sha(Path(p).read_bytes())) for p in known], hypotheses=list(HYPOTHESES), descriptive=list(DESCRIPTIVE),
                rules=['No held-out matrix was run through any search or forecast before this file was pushed.', 'Every row is reported; none is repeated.', 'A deviation is recorded in a later file, never by editing this one.'])


def registered(path):
    r = json.loads(Path(path).read_text()); d = plain(design('heldout'))
    need(r.get('schema') == REGISTRATION and r.get('design') == d and r.get('design_sha256') == sha(canonical(d)), 'STUDY_REGISTRATION_DESIGN'); need(r.get('code_sha256') == code() and r.get('hypotheses') == plain(HYPOTHESES), 'STUDY_REGISTRATION_CODE')
    return sha(Path(path).read_bytes())


def load_rows(files):
    """(headers, rows). Every header must name the running code. A torn last line is an error, not a row."""
    heads = []; rows = []
    for f in files:
        raw = content(f); need(raw.endswith(b'\n'), 'STUDY_TORN_FILE'); x = [json.loads(v) for v in raw.splitlines()]
        h = [v for v in x if v.get('schema') == HEADER]; need(x[0].get('schema') == HEADER and all(v.get('code_sha256') == code() for v in h), 'STUDY_HEADER'); heads += h; rows += [v for v in x if v.get('schema') != HEADER]
    return heads, rows


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--part', required=True, choices=('exploration', 'preregister', 'heldout', 'evaluate')); p.add_argument('--out', required=True, type=Path)
    p.add_argument('--registration', type=Path); p.add_argument('--shard', default='1/1'); p.add_argument('--rows', nargs='*', type=Path, default=[]); p.add_argument('--of', choices=('exploration', 'heldout'), default='heldout')
    a = p.parse_args(argv); i, k = map(int, a.shard.split('/')); need(1 <= i <= k, 'STUDY_SHARD')
    if a.part == 'preregister': need(a.rows, 'STUDY_KNOWN'); body = registration(a.rows)
    elif a.part == 'evaluate':
        need(a.rows, 'STUDY_ROWS'); heads, rows = load_rows(a.rows); body = evaluate(rows, a.of); body['headers'] = heads
        body['files'] = [dict(file=f.name, content_sha256=sha(content(f))) for f in a.rows]; body['code_sha256'] = code()
    else:
        head = dict(schema=HEADER, part=a.part, shard=a.shard, started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), code_sha256=code(), registration_sha256=None,
                    host=dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(), cpus=os.cpu_count()))
        if a.part == 'heldout': need(a.registration is not None, 'STUDY_REGISTRATION'); head['registration_sha256'] = registered(a.registration)
        with a.out.open('xb') as f:
            T.write(f, head)
            for x in plan(a.part)[i - 1::k]: row = measure(x); T.write(f, row); print(row['label'], *(r['status'] if r['status'] == 'VERIFIED' else r['reason'][:120] for r in row['source_runs'] + row['candidate_runs']), flush=True)
        return
    with a.out.open('x') as f: f.write(json.dumps(body, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__': main()
