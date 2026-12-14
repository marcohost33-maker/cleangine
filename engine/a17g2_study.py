"""A17g2 study runner: executes the frozen plan of A17g2_PREREGISTRATION.json.

Every engine run goes through the delivered path: new A17d workspace, reserve, A17f
start/step/finalize, read back with a17g_adaptive.strict_records. Nothing here changes
a ledger rule or authorizes anything. Measurements are single runs on one host.

Phases are written once to a raw folder and never repeated: an existing phase file is
loaded, not recomputed. The training analysis is frozen (digest) before the held-out
family runs.

Usage (inside engine/):  python a17g2_study.py --raw <new or existing folder>
"""
from fractions import Fraction as F
from pathlib import Path
import argparse, copy, json, os, platform, resource, secrets, sys, tempfile, time
import a17g_adaptive as G
import a17g2_design as Dn
import a17g2_coverage as C
from cg_contract import canonical, sha, need, parse, Invalid

W = G.W; R = G.R; S = G.S
SCHEMA = 'cg-a17g2-measurements-v1'
STEPS = ('RESERVE_COMPUTE', 'RESERVE_QUERY', 'PERFORM_COMPUTE', 'PERFORM_QUERY')
DOMAIN_AREA = F(36)
SERIES_SOURCES = ('1/4', '3/4'); SERIES_CANDIDATES = ('5/16', '3/8', '1/2', '5/8', '11/16')
SERIES_PROFILE = (1, 33); BATCH_SIZES = (1, 2, 3)
H4_PAIRS = (((2, 9), (1, 17)), ((2, 11), (1, 17)), ((2, 12), (1, 21)), ((2, 17), (1, 33)), ((2, 33), (1, 65)))


def cpu_ms():
    a = resource.getrusage(resource.RUSAGE_SELF); b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime) * 1000


def signature(cells):
    """Digest of the partition geometry: sorted (box, tag). Independent of the epoch chain."""
    return sha(canonical(sorted([c['box'], c['tag']] for c in cells)))


def execute(root, key, head):
    """One reserved case through the pinned step path. Returns (head, status)."""
    v = W.reserve(root, key, head); h = v['head']; x = R.start(root, key, h)
    while x['next'] in STEPS: x = R.step(root, key, h, x['session_pin'], x['next'])
    if x['next'] != 'FINALIZE': return h, x['next']
    return R.finalize(root, key, h, x['session_pin'])['head'], 'COMPLETE'


def measure(label, claim, eps, epochs, work, family=None, keep_cells=False):
    """One fresh case. A run that does not complete is a row with its status, never repeated."""
    row = dict(family=family, model=label, epsilon=eps, epochs=epochs, work=work,
               predicted_splits=Dn.splits(epochs, work), reserved=S.budget(epochs, work))
    with tempfile.TemporaryDirectory(prefix='cg-a17g2-') as d:
        root = Path(d).resolve() / 'w'; key = secrets.token_bytes(32)
        plan = S.plan([(label, claim)], [eps], epochs, work); head = W.init(root, key, plan)['head']
        row['claim_sha256'] = sha(canonical(plan['cases'][0]['claim']))
        t = time.perf_counter_ns(); c = cpu_ms()
        try: head, status = execute(root, key, head)
        except Invalid as e: status = 'INVALID:' + str(e)[:60]
        except Exception as e: status = 'ERROR:' + type(e).__name__
        row.update(status=status, wall_ms=round((time.perf_counter_ns() - t) / 1e6, 3), cpu_ms=round(cpu_ms() - c, 3))
        if status == 'COMPLETE':
            records, _ = G.strict_records(root, key, head); v = records[0]; r = v['response']; cells = r['data']['cells']
            q = parse(v['claim']); open_leaves = sum(1 for x in cells if x['tag'] == 'UNKNOWN' and len(x['path']) < q.depth)
            need(v['reserved'] == row['reserved'], 'RESERVATION_MODEL')
            row.update(interval=r['data']['area']['interval'], width=str(Dn.width(r['data']['area']['interval'])),
                       leaves=len(cells), saturated=len(cells) >= q.budget or open_leaves == 0,
                       signature=signature(cells), certificate_digest=r['certificate_digest'])
            if keep_cells: row['cells'] = [dict(box=x['box'], tag=x['tag']) for x in cells]
    return row


def profile_rows(family, log=print):
    rows = []
    for label, claim in Dn.family(family):
        for n, (e, w) in enumerate(Dn.run_order(label)):
            row = measure(label, claim, '1/2', e, w, family); row['order'] = n; rows.append(row)
            log(f"{label} {e}x{w} {row['status']} {row.get('interval')} {row['wall_ms']:.0f} ms")
    return rows


# ---- analysis (pure functions of the rows) ---------------------------------------------------

def by_model(rows):
    out = {}
    for r in rows: out.setdefault(r['model'], {})[(r['epochs'], r['work'])] = r
    return out


def analyze(rows):
    """H1-H5 and effect sizes D1-D4 for one set of profile rows (training or held-out)."""
    models = by_model(rows); done = lambda r: r is not None and r['status'] == 'COMPLETE'
    failures = [dict(model=r['model'], profile=f"{r['epochs']}x{r['work']}", status=r['status']) for r in rows if not done(r)]
    h1 = []; h3 = []; h5 = []; d1 = []
    for m, cell in models.items():
        groups = {}
        for p, r in cell.items():
            if done(r): groups.setdefault(r['predicted_splits'], []).append(r)
        for s, rs in sorted(groups.items()):
            sigs = {r['signature'] for r in rs}; ws = {F(r['width']) for r in rs}
            d1.append(dict(model=m, splits=s, profiles=len(rs), max_width_difference=str(max(ws) - min(ws))))
            if len(sigs) > 1:
                h1.append(dict(model=m, splits=s, partitions={f"{r['epochs']}x{r['work']}": r['signature'] for r in rs}))
        order = sorted(groups)
        for a, b in zip(order, order[1:]):
            if max(F(r['width']) for r in groups[b]) > min(F(r['width']) for r in groups[a]):
                h3.append(dict(model=m, splits=[a, b]))
        for r in cell.values():
            if done(r) and r['leaves'] != 1 + r['predicted_splits']:
                h5.append(dict(model=m, profile=f"{r['epochs']}x{r['work']}", leaves=r['leaves'],
                               predicted=1 + r['predicted_splits'], saturated=r['saturated']))
    h2 = []
    for m, cell in models.items():
        for a, b in (((2, 11), (1, 17)), ((1, 22), (1, 21))):
            x, y = cell.get(a), cell.get(b)
            if not (done(x) and done(y)): h2.append(dict(model=m, pair=[list(a), list(b)], result='NOT_COMPARABLE'))
            elif x['signature'] != y['signature']: h2.append(dict(model=m, pair=[list(a), list(b)], result='DIFFERENT'))
    ratios = {}; reserve_ok = True
    for two, one in H4_PAIRS:
        reserve_ok = reserve_ok and Dn.dominates_reservation(one, two)
        for m, cell in models.items():
            x, y = cell.get(two), cell.get(one)
            if done(x) and done(y): ratios.setdefault(m, []).append(F(x['wall_ms']).limit_denominator(10 ** 6) / F(y['wall_ms']).limit_denominator(10 ** 6))
    flat = lambda sample: Dn.median([v for unit in sample for v in unit])
    h4 = dict(reservation_single_epoch_dominates=reserve_ok, pairs=sum(len(v) for v in ratios.values()), models=len(ratios))
    if ratios:
        b = Dn.bootstrap(list(ratios.values()), flat)
        h4.update(median_ratio=_dec(b['estimate']), low=_dec(b['low']), high=_dec(b['high']), resamples=b['resamples'],
                  supported=reserve_ok and F(b['low']) > 1)
    d2 = {}
    for fam in sorted({r['family'] for r in rows}):
        table = {}
        for m, cell in models.items():
            for r in cell.values():
                if done(r) and r['family'] == fam and Dn.efficient(r['epochs'], r['work']) == (r['epochs'], r['work']):
                    table.setdefault(r['predicted_splits'], []).append(F(r['width']) / DOMAIN_AREA)
        d2[fam] = {str(s): dict(Dn.bootstrap(v), values=[str(x) for x in v]) for s, v in sorted(table.items())}
    cost = {}
    for r in rows:
        if done(r): cost.setdefault(f"{r['epochs']}x{r['work']}", []).append(r)
    d3 = {p: dict(runs=len(rs), median_wall_ms=float(Dn.median([F(r['wall_ms']).limit_denominator(10 ** 6) for r in rs])),
                  median_cpu_ms=float(Dn.median([F(r['cpu_ms']).limit_denominator(10 ** 6) for r in rs])),
                  mean_normalized_width=str(Dn.mean([F(r['width']) / DOMAIN_AREA for r in rs])),
                  reserved=rs[0]['reserved'], wasted_probes=Dn.wasted_probes(rs[0]['epochs'], rs[0]['work']))
          for p, rs in sorted(cost.items(), key=lambda kv: (Dn.splits(*map(int, kv[0].split('x'))), kv[0]))}
    return dict(runs=len(rows), complete=len(rows) - len(failures), failures=failures,
                H1=dict(supported=not h1, violations=h1),
                H2=dict(supported=not h2, violations=h2),
                H3=dict(supported=not h3, violations=h3),
                H4=h4,
                H5=dict(deviations=h5, all_deviations_saturated=all(x['saturated'] for x in h5)),
                D1=d1, D2=d2, D3_D4=d3)


def _dec(s):
    return round(float(F(s)), 4)


def decision_rule(rows):
    """Rule R on the held-out family: replace k x w (k>1) by the single-epoch profile of equal splits."""
    models = by_model(rows); checks = []; bad = []
    for m, cell in models.items():
        for (e, w), r in sorted(cell.items()):
            if e == 1: continue
            rep = Dn.efficient(e, w); x = cell.get(rep)
            if r['status'] != 'COMPLETE':
                verdict = 'ORIGINAL_NOT_COMPLETE'
            elif x is None or x['status'] != 'COMPLETE':
                verdict = 'REPLACEMENT_FAILS'
            elif x['signature'] != r['signature']:
                verdict = 'PARTITION_DIFFERS'
            elif any(x['reserved'][k] > r['reserved'][k] for k in S.FIELDS):
                verdict = 'RESERVES_MORE'
            else:
                verdict = 'OK'
            item = dict(model=m, original=f'{e}x{w}', replacement=f'{rep[0]}x{rep[1]}' if rep else None, verdict=verdict)
            checks.append(item)
            if verdict not in ('OK', 'ORIGINAL_NOT_COMPLETE'): bad.append(item)
    return dict(checks=checks, counterexamples=bad, accepted=bool(checks) and not bad,
                compared=sum(c['verdict'] == 'OK' for c in checks))


# ---- midpoint repeat --------------------------------------------------------------------------

def midpoint(log=print):
    """The documented A17g adaptive case, repeated with deeper profiles for the midpoint."""
    out = []
    with tempfile.TemporaryDirectory(prefix='cg-a17g2-') as d:
        base = Path(d).resolve(); root = base / 'source'; key = secrets.token_bytes(32)
        plan = S.plan([('Diagonal', G.B.template('diagonal'))], ['1/4', '3/4'], 1, 9); head = W.init(root, key, plan)['head']
        for _ in plan['cases']:
            head, status = execute(root, key, head); need(status == 'COMPLETE', 'MIDPOINT_SOURCE')
        for work in (9, 17, 33, 65):
            profiles = [dict(epochs=1, work=work)]; x = G.decide(root, key, head, S.budget(1, work), profiles)
            need(x['selected'] is not None and len(x['candidates']) == 1, 'MIDPOINT_DECISION')
            dest = base / f'next-{work}'; nkey = secrets.token_bytes(32)
            v = G.initialize(root, key, head, x, x['digest'], dest, nkey); nhead, status = execute(dest, nkey, v['head'])
            row = dict(profile=f'1x{work}', candidate=x['candidates'][0]['claim']['epsilon'], status=status,
                       decision_digest=x['digest'], reserved=x['selected']['cost'])
            if status == 'COMPLETE':
                cv = G.compare_rounds(root, key, head, dest, nkey, nhead, x['candidates'])['rows'][0]
                row.update(before=cv['before'], after=cv['after'], observed_width_reduction=cv['observed_width_reduction'])
            out.append(row); log(f"midpoint 1x{work} {status} {row.get('observed_width_reduction')}")
    return out


def midpoint_check(rows, prediction):
    table = [dict(profile=r['profile'], predicted=prediction[r['profile']], observed=r.get('observed_width_reduction'),
                  match=r.get('observed_width_reduction') == prediction[r['profile']]) for r in rows]
    return dict(rows=table, supported=bool(table) and all(x['match'] for x in table))


# ---- coverage comparison ----------------------------------------------------------------------

def series_claims(claim, epsilons):
    out = []
    for e in epsilons:
        c = copy.deepcopy(claim); c['epsilon'] = e; parse(c); out.append(c)
    return out


def coverage_exact():
    """Level a: Jordan family, exact disk geometry, ideal 16x16 classifier. No engine run."""
    out = []
    for label, claim in Dn.family('jordan'):
        b = F(claim['matrix'][0][1][0]); ids = [sha(canonical(c)) for c in series_claims(claim, SERIES_CANDIDATES)]
        inst, outcomes, rate = C.jordan_series(b, [F(e) for e in SERIES_SOURCES], [F(e) for e in SERIES_CANDIDATES], ids=ids)
        out.append(dict(model=label, level='a', rate=str(rate), epsilon_of=dict(zip(ids, SERIES_CANDIDATES)),
                        rows=C.comparison(inst, outcomes, BATCH_SIZES, rate)))
    return out


def coverage_engine(families, log=print):
    """Level b: sources and all candidates computed once per model with the series profile."""
    out = []
    for fam in families:
        for label, claim in Dn.family(fam):
            runs = [measure(label, claim, e, *SERIES_PROFILE, fam, keep_cells=True) for e in SERIES_SOURCES + SERIES_CANDIDATES]
            item = dict(model=label, family=fam, level='b', profile='%dx%d' % SERIES_PROFILE,
                        runs=[{k: v for k, v in r.items() if k != 'cells'} for r in runs])
            if all(r['status'] == 'COMPLETE' for r in runs):
                recs = [dict(claim=c, response=dict(data=dict(cells=r['cells'])))
                        for c, r in zip(series_claims(claim, SERIES_SOURCES + SERIES_CANDIDATES), runs)]
                src = recs[:len(SERIES_SOURCES)]; cand = [dict(label='eps=' + r['claim']['epsilon'], claim=r['claim']) for r in recs[len(SERIES_SOURCES):]]
                inst = C.from_records(src, cand); n = 2 ** max(parse(r['claim']).depth for r in recs); N = n * n
                outcomes = [C.masks(parse(r['claim']), r['response']['data']['cells'], n) for r in recs[len(SERIES_SOURCES):]]
                rate = sum((F(sum(m.bit_count() for m in C.masks(parse(r['claim']), r['response']['data']['cells'], n)), N) for r in src), F(0)) / len(src)
                item.update(rate=str(rate), epsilon_of=dict(zip(inst['ids'], SERIES_CANDIDATES)),
                            eligible=len(C.eligible(inst)), status='COMPLETE')
                item['rows'] = C.comparison(inst, outcomes, [k for k in BATCH_SIZES if k <= len(C.eligible(inst))], rate) if C.eligible(inst) else []
            else:
                item.update(status='INCOMPLETE', rows=[])
            out.append(item); log(f"series {label} {item['status']}")
    return out


def coverage_check(series):
    """H6 per level: greedy realized reduction >= tie-class average for every (series, k)."""
    below = []; strict = 0; cells = 0; cal = dict(width_sum=[], f1=[], frate=[])
    for s in series:
        for r in s['rows']:
            cells += 1; g = F(r['realized_greedy']); mean = F(r['realized_mean'])
            if g < mean: below.append(dict(model=s['model'], k=r['k'], greedy=str(g), mean=str(mean)))
            strict += g > mean
            for key, field in (('width_sum', 'width_sum_greedy'), ('f1', 'f1_greedy'), ('frate', 'frate_greedy')):
                cal[key].append(abs(F(r[field]) - g))
    d5 = {k: dict(mean_abs_error=_dec(str(Dn.mean(v))), median_abs_error=_dec(str(Dn.median(v)))) for k, v in cal.items() if v}
    return dict(series=len(series), complete=sum(1 for s in series if s['rows']), cells=cells, below_average=below,
                strictly_above=strict, supported=cells > 0 and not below and strict > 0,
                greedy_is_oracle=sum(1 for s in series for r in s['rows'] if r['regret'] == '0'),
                greedy_beats_digest_prefix=sum(1 for s in series for r in s['rows'] if F(r['realized_greedy']) > F(r['realized_prefix'])),
                greedy_below_digest_prefix=sum(1 for s in series for r in s['rows'] if F(r['realized_greedy']) < F(r['realized_prefix'])),
                D5=d5)


def reproducibility(profile_rows_, series):
    """Same claim and profile measured in two phases must give the same partition (determinism)."""
    first = {(r['claim_sha256'], r['epochs'], r['work']): r.get('signature') for r in profile_rows_ if r['status'] == 'COMPLETE'}
    pairs = [(first[k], r['signature']) for s in series for r in s.get('runs', [])
             for k in [(r['claim_sha256'], r['epochs'], r['work'])] if r['status'] == 'COMPLETE' and k in first]
    return dict(repeated_cells=len(pairs), identical=sum(a == b for a, b in pairs))


# ---- orchestration ----------------------------------------------------------------------------

def phase(raw, name, make):
    """Run a phase once. An existing phase file is authoritative and is not recomputed."""
    f = raw / f'{name}.json'
    if f.exists(): return json.loads(f.read_text())
    value = make()
    with open(f, 'x') as h: json.dump(value, h)
    return value


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('--raw', required=True, type=Path)
    ap.add_argument('--output', type=Path, default=Path('A17g2_MEASUREMENTS.json')); a = ap.parse_args()
    here = Path(__file__).resolve().parent
    pre = Dn.preregistration()
    need((here / 'A17g2_PREREGISTRATION.json').read_bytes() == canonical(pre) + b'\n', 'PREREGISTRATION_DRIFT')
    raw = a.raw.resolve(); raw.mkdir(parents=True, exist_ok=True)
    cpu = min(os.sched_getaffinity(0)); os.sched_setaffinity(0, {cpu})
    log = lambda s: print(time.strftime('%H:%M:%S'), s, flush=True)
    training = []
    for fam in Dn.TRAINING: training += phase(raw, f'1_profiles_{fam}', lambda: profile_rows(fam, log))
    frozen_training = phase(raw, '2_training_analysis', lambda: (lambda x: dict(analysis=x, digest=sha(canonical(json.loads(json.dumps(x))))))(analyze(training)))
    heldout = phase(raw, f'3_profiles_{Dn.HELDOUT}', lambda: profile_rows(Dn.HELDOUT, log))
    mid = phase(raw, '4_midpoint', lambda: midpoint(log))
    exact = phase(raw, '5_coverage_exact', coverage_exact)
    engine = phase(raw, '6_coverage_engine', lambda: coverage_engine(Dn.TRAINING + (Dn.HELDOUT,), log))
    result = dict(
        schema=SCHEMA, stage='A17g2', release='HOLD', preregistration_digest=pre['digest'],
        code={n: sha((here / n).read_bytes()) for n in ('a17g2_design.py', 'a17g2_coverage.py', 'a17g2_study.py')},
        host=dict(python=platform.python_version(), machine=platform.machine(), system=platform.system(), pinned_cpu=cpu,
                  cpus=os.cpu_count()),
        scope='single runs on one shared host; synthetic benchmark models; domain [-3,3]^2, epsilon 1/2 for the '
              'profile phases; stored receipts, not fresh replay; no authorization',
        training=dict(rows=training, analysis=frozen_training['analysis'], frozen_digest=frozen_training['digest']),
        heldout=dict(rows=heldout, analysis=analyze(heldout), decision_rule=decision_rule(heldout)),
        midpoint=dict(rows=mid, check=midpoint_check(mid, pre['midpoint_repeat']['prediction'])),
        coverage=dict(exact=exact, engine=engine, H6a=coverage_check(exact), H6b=coverage_check(engine),
                      reproducibility=reproducibility(training + heldout, engine)),
    )
    a.output.write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    t = result['training']['analysis']; h = result['heldout']
    print(json.dumps(dict(training={k: t[k].get('supported') for k in ('H1', 'H2', 'H3', 'H4')}, training_failures=len(t['failures']),
                          heldout={k: h['analysis'][k].get('supported') for k in ('H1', 'H2', 'H3', 'H4')},
                          rule_accepted=h['decision_rule']['accepted'], midpoint=result['midpoint']['check']['supported'],
                          H6a=result['coverage']['H6a']['supported'], H6b=result['coverage']['H6b']['supported']), indent=1))


if __name__ == '__main__': main()
