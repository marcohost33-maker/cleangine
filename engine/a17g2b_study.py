"""A17g2b study runner: real engine runs checked against the analytic oracle.

Four parts, all through the delivered path (A17d workspace, reserve, A17f start/step/finalize,
a17g_adaptive.strict_records), nothing here changes a ledger rule or authorizes anything:

  audit      every model of the A17g2 'diagonal' and 'jordan' families at eps 1/4, 1/2, 3/4 and
             profiles 1x9, 1x17, 1x33, 1x65; each certified cell is checked against the oracle,
             the exact area is enclosed rigorously, measurements are read back per role
  midpoint   the A17g2 midpoint repeat (diagonal template, sources 1/4 and 3/4 at 1x9, candidate
             1/2 at 1x9 ... 1x65) with every source and candidate cell stored; the before/after
             intervals are recomputed by an independent implementation and compared
  dimension  companion family n = 3..7 at eps 1/2 and 1x9, 1x17, 1x33: arithmetic per probe as
             a function of the dimension (descriptive, not registered; no oracle for these)
  r6         reanalysis of the R6 input (Coworker Research review round R6, 2026-12-14): ideal
             midpoint series recomputed with the oracle, benchmark pairs as a crossover

Single runs on one host. Timing is recorded, never used for a decision.

Usage (inside engine/):  python a17g2b_study.py --out <new file>      (refuses to overwrite)
"""
from fractions import Fraction as F
from pathlib import Path
from math import exp, log
import argparse, json, os, platform, random, secrets, tempfile, time
import a17g_adaptive as G
import a17g2_design as Dn
import a17g2_study as St
import a17g2b_enclosure as En
import a17g2b_measure as M
import a17g2b_oracle as O
from cg_contract import sha, need, Invalid

W = G.W; S = G.S
ROOT = Path(__file__).resolve().parent
SCHEMA = 'cg-a17g2b-measurements-v1'
SEED = 20261214
EPSILONS = ('1/4', '1/2', '3/4')
PROFILES = ((1, 9), (1, 17), (1, 33), (1, 65))
FAMILIES = ('diagonal', 'jordan')
DIMENSION_FAMILY = 'companion'
DIMENSION_PROFILES = ((1, 9), (1, 17), (1, 33))
MIDPOINT_WORK = (9, 17, 33, 65)
R6_INPUT = 'A17g2b_R6_INPUT.json'
MODULES = ('a17g2b_enclosure.py', 'a17g2b_measure.py', 'a17g2b_oracle.py', 'a17g2b_study.py', 'a17g2_study.py')


def cells_of(response):
    return [dict(box=x['box'], tag=x['tag']) for x in response['data']['cells']]


def run(label, claim, eps, epochs, work):
    """One fresh case. A run that does not complete is a row with its status, never repeated."""
    row = dict(model=label, epsilon=eps, epochs=epochs, work=work, reserved=S.budget(epochs, work))
    with tempfile.TemporaryDirectory(prefix='cg-a17g2b-') as d:
        root = Path(d).resolve() / 'w'; key = secrets.token_bytes(32)
        plan = S.plan([(label, claim)], [eps], epochs, work); head = W.init(root, key, plan)['head']
        t = time.perf_counter_ns()
        try: head, status = St.execute(root, key, head)
        except Invalid as e: status = 'INVALID:' + str(e)[:60]
        except Exception as e: status = 'ERROR:' + type(e).__name__
        row.update(status=status, runner_wall_us=(time.perf_counter_ns() - t) // 1000)
        if status == 'COMPLETE':
            records, _ = G.strict_records(root, key, head); v = records[0]; r = v['response']; cells = cells_of(r)
            row.update(claim=v['claim'], interval=r['data']['area']['interval'], leaves=len(cells),
                       certificate_digest=r['certificate_digest'], cells_sha256=St.signature(cells), cells=cells,
                       measurement=M.read_back(records, M.snapshots(root))[0])
    return row


def compact(m):
    """Measurement row without repeating the role dicts of every epoch in full."""
    return dict(snapshot_sha256=m['snapshot_sha256'], generate_method_calls=m['generate_method_calls'],
                probes_reported=m['probes_reported'], generate_calls_per_probe=m['generate_calls_per_probe'],
                epochs=[dict(status=e['status'], probes_reported=e['probes_reported'], roles=e['roles'], sums=e['sums']) for e in m['epochs']])


def audit_series(log=print):
    jobs = [(label, claim, e, p) for fam in FAMILIES for label, claim in Dn.family(fam) for e in EPSILONS for p in PROFILES]
    random.Random(SEED).shuffle(jobs); out = []
    for n, (label, claim, e, (k, w)) in enumerate(jobs):
        row = run(label, claim, e, k, w); row['order'] = n
        if row['status'] == 'COMPLETE':
            row['oracle'] = O.audit(row['claim'], row['cells']); row['measurement'] = compact(row['measurement'])
            del row['cells']
        out.append(row)
        log(f"{label} eps={e} {k}x{w} {row['status']} {row.get('interval')} "
            f"{'' if 'oracle' not in row else row['oracle']['area']['verdict']} viol={len(row.get('oracle', {}).get('violations', []))}")
    return out


def dimension_series(log=print):
    out = []
    for label, claim in Dn.family(DIMENSION_FAMILY):
        for k, w in DIMENSION_PROFILES:
            row = run(label, claim, '1/2', k, w); row['dimension'] = len(claim['matrix'])
            if row['status'] == 'COMPLETE':
                row['measurement'] = compact(row['measurement']); del row['cells']
            out.append(row)
            log(f"{label} {k}x{w} {row['status']} calls/probe={row.get('measurement', {}).get('generate_calls_per_probe')}")
    return out


def midpoint_stored(log=print):
    """A17g2 midpoint repeat with every cell kept; engine and independent recombination compared."""
    claim = G.B.template('diagonal'); out = dict(sources=[], candidates=[])
    with tempfile.TemporaryDirectory(prefix='cg-a17g2b-') as d:
        base = Path(d).resolve(); root = base / 'source'; key = secrets.token_bytes(32)
        plan = S.plan([('Diagonal', claim)], ['1/4', '3/4'], 1, 9); head = W.init(root, key, plan)['head']
        for _ in plan['cases']:
            head, status = St.execute(root, key, head); need(status == 'COMPLETE', 'MIDPOINT_SOURCE')
        records, _ = G.strict_records(root, key, head); meas = M.read_back(records, M.snapshots(root))
        sources = [(v['claim'], cells_of(v['response'])) for v in records]
        for v, (c, cells), m in zip(records, sources, meas):
            out['sources'].append(dict(case=v['id'], claim=c, epsilon=c['epsilon'], profile='1x9', interval=v['response']['data']['area']['interval'],
                                       cells=cells, cells_sha256=St.signature(cells), oracle=O.audit(c, cells), measurement=compact(m)))
        for work in MIDPOINT_WORK:
            x = G.decide(root, key, head, S.budget(1, work), [dict(epochs=1, work=work)])
            need(x['selected'] is not None and len(x['candidates']) == 1, 'MIDPOINT_DECISION')
            dest = base / f'next-{work}'; nkey = secrets.token_bytes(32)
            v = G.initialize(root, key, head, x, x['digest'], dest, nkey); nhead, status = St.execute(dest, nkey, v['head'])
            row = dict(profile=f'1x{work}', candidate=x['candidates'][0]['claim']['epsilon'], status=status, decision_digest=x['digest'])
            if status == 'COMPLETE':
                engine = G.compare_rounds(root, key, head, dest, nkey, nhead, x['candidates'])['rows'][0]
                nrec, _ = G.strict_records(dest, nkey, nhead); c = nrec[0]['claim']; cells = cells_of(nrec[0]['response'])
                mine = En.round_gain(sources, (c, cells))
                row.update(claim=c, engine=dict(before=engine['before'], after=engine['after'], observed_width_reduction=engine['observed_width_reduction']),
                           independent=mine, agree=all(engine[k] == mine[k] for k in ('before', 'after', 'observed_width_reduction')),
                           cells=cells, cells_sha256=St.signature(cells), oracle=O.audit(c, cells),
                           measurement=compact(M.read_back(nrec, M.snapshots(dest))[0]),
                           containment=dict(before=O.containment(c, *map(F, engine['before']))['verdict'],
                                            after=O.containment(c, *map(F, engine['after']))['verdict']))
            out['candidates'].append(row)
            log(f"midpoint 1x{work} {status} engine={row.get('engine')} agree={row.get('agree')}")
    return out


def ideal_midpoint(depths=range(1, 7)):
    """R6 ideal series: uniform grid, oracle classification, sources 1/4 and 3/4, candidate 1/2."""
    base = G.B.template('diagonal'); rows = []
    def at(e):
        c = dict(base); c['epsilon'] = e; return c
    for depth in depths:
        obs = {e: (at(e), O.ideal_cells(at(e), depth)) for e in ('1/4', '3/4', '1/2')}
        g = En.round_gain([obs['1/4'], obs['3/4']], obs['1/2'])
        lo, hi = map(F, g['after'])
        rows.append(dict(depth=depth, tiles=4 ** depth, **g, width=str(hi - lo),
                         containment=O.containment(at('1/2'), lo, hi)['verdict']))
    return rows


def registered_midpoint(path=ROOT / 'A17g2_MEASUREMENTS.json'):
    """The four registered A17g2 midpoint rows (primary source in this repository)."""
    return {r['profile']: r for r in json.loads(Path(path).read_text())['midpoint']['rows']}


def r6_reanalysis(path=ROOT / R6_INPUT):
    src = json.loads(Path(path).read_text()); mine = ideal_midpoint()
    theirs = {r['depth']: r for r in src['ideal_midpoint']}
    same = [m['depth'] in theirs and m['before'] == theirs[m['depth']]['before'] and m['after'] == theirs[m['depth']]['after']
            and m['observed_width_reduction'] == theirs[m['depth']]['gain'] for m in mine]
    reg = registered_midpoint(); hist = []
    for r in src['historical_midpoint']:
        g = reg[r['profile']]; (l, u), (L, U) = map(lambda x: tuple(map(F, x)), (g['before'], g['after']))
        hist.append(dict(profile=r['profile'], r6_copy_matches_registered=[r['before'], r['after'], r['gain']] == [g['before'], g['after'], g['observed_width_reduction']],
                         arithmetic=(u - l) - (U - L) == F(g['observed_width_reduction']),
                         containment=O.containment(G.B.template('diagonal'), L, U)['verdict'],
                         informative_lower_bound=L > 0))
    return dict(input_sha256=sha(Path(path).read_bytes()), ideal_midpoint=mine,
                ideal_matches_r6=all(same) and len(same) == len(theirs),
                historical_midpoint=hist, benchmark=M.crossover(src['paired_100']))


def dimension_fit(dimension):
    """Least-squares slope of log(generate calls per probe) on log(n), per profile; descriptive,
    floats, one family at one epsilon. Not a cost model and not registered."""
    out = {}
    for k, w in DIMENSION_PROFILES:
        pts = [(log(r['dimension']), log(F(r['measurement']['generate_calls_per_probe'])))
               for r in dimension if (r['epochs'], r['work']) == (k, w) and r['status'] == 'COMPLETE'
               and r['measurement']['generate_calls_per_probe'] is not None]
        if len(pts) < 3 or len({x for x, _ in pts}) < 3: out[f'{k}x{w}'] = None; continue
        mx = sum(x for x, _ in pts) / len(pts); my = sum(y for _, y in pts) / len(pts)
        b = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x, _ in pts); a = my - b * mx
        out[f'{k}x{w}'] = dict(points=len(pts), exponent=b, constant=exp(a), max_relative_residual=max(exp(abs(y - a - b * x)) - 1 for x, y in pts))
    return out


def summary(audit, dimension, midpoint, r6):
    done = [r for r in audit if r['status'] == 'COMPLETE']
    verdicts = {}
    for r in done: verdicts[r['oracle']['area']['verdict']] = verdicts.get(r['oracle']['area']['verdict'], 0) + 1
    slack = {k: F(0) for k in O.CLASSES}; width = ideal = F(0)
    for r in done:
        for k, v in r['oracle']['unknown_by_oracle'].items(): slack[k] += F(v)
        width += F(r['oracle']['width']); ideal += F(r['oracle']['ideal_width'])
    return dict(audit_runs=len(audit), audit_complete=len(done),
                audit_not_complete=[dict(model=r['model'], epsilon=r['epsilon'], profile=f"{r['epochs']}x{r['work']}", status=r['status']) for r in audit if r['status'] != 'COMPLETE'],
                violations=sum(len(r['oracle']['violations']) for r in done),
                boundary_contacts=sum(len(r['oracle']['boundary_contacts']) for r in done),
                inside_unconfirmed=sum(len(r['oracle']['inside_unconfirmed']) for r in done),
                area_verdicts=verdicts, engine_width_total=str(width), ideal_width_total=str(ideal),
                unknown_area_by_oracle_total={k: str(v) for k, v in slack.items()},
                midpoint_agree=bool(midpoint['candidates']) and all(c.get('agree') for c in midpoint['candidates']),
                midpoint_reproduces_a17g2=bool(midpoint['candidates']) and all(
                    c.get('engine', {}).get(k) == registered_midpoint()[c['profile']][k]
                    for c in midpoint['candidates'] for k in ('before', 'after', 'observed_width_reduction')),
                midpoint_violations=sum(len(x['oracle']['violations']) for x in midpoint['sources'] + midpoint['candidates'] if 'oracle' in x),
                dimension_complete=sum(r['status'] == 'COMPLETE' for r in dimension), dimension_runs=len(dimension),
                dimension_fit=dimension_fit(dimension),
                r6_ideal_matches=r6['ideal_matches_r6'])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out', required=True, type=Path); p.add_argument('--parts', default='audit,midpoint,dimension,r6')
    a = p.parse_args(); parts = set(a.parts.split(','))
    fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)      # a new run is a new file
    log = lambda s: print(s, flush=True)
    started = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    audit = audit_series(log) if 'audit' in parts else []
    midpoint = midpoint_stored(log) if 'midpoint' in parts else dict(sources=[], candidates=[])
    dimension = dimension_series(log) if 'dimension' in parts else []
    r6 = r6_reanalysis() if 'r6' in parts else None
    out = dict(schema=SCHEMA, release='HOLD', status='SINGLE_RUNS_ONE_HOST_NOT_REGISTERED', started_utc=started,
               finished_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               host=dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(), cpus=os.cpu_count()),
               code_sha256={m: sha((ROOT / m).read_bytes()) for m in MODULES},
               design=dict(seed=SEED, epsilons=EPSILONS, profiles=PROFILES, families=FAMILIES,
                           dimension_family=DIMENSION_FAMILY, dimension_profiles=DIMENSION_PROFILES, midpoint_work=MIDPOINT_WORK),
               summary=summary(audit, dimension, midpoint, r6) if r6 is not None else None,
               audit=audit, midpoint=midpoint, dimension=dimension, r6=r6)
    with os.fdopen(fd, 'w') as f: f.write(json.dumps(out, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
