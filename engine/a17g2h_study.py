"""A17g2h study: the delivered search against the better vectors, on matrices never run before.

For every planned claim three bounded runs (a17g2h_run.run), each checked by both delivered verifiers:
  delivered   the search of a9_search in the delivered worker
  upgrade     that certificate, refined by a17g2h_search.upgrade
  search      a17g2h_search.generate with the same claim and the same number of probes

  --part exploration   families used by earlier stages; for choosing frames and trying the runner. Not evidence.
  --part preregister   design, hypotheses, decision rules and code digests. Pushed before the first held-out run.
  --part heldout       refuses to start unless design and code equal the registration.
  --part evaluate      reads rows, verifies every certificate again and applies the decision rules.

One line per claim is written and synced as soon as the claim is finished, so a crash loses at most
the claim in progress (NR13). Shards (--shard i/k) are written to separate files. A failed run is a
row with its reason and is not repeated.

Decision rules (CG-M70). A universal statement is falsified by one counterexample; otherwise every
planned run it speaks about must have been read, else it is INCONCLUSIVE. A statement about a total
needs every planned run. Rows outside the design, or a claim that occurs twice, count for nothing
and are listed. The evaluation takes areas and tags from certificates it has verified itself; only
calls and times are taken from the row.

Certificates are reproducible byte for byte. Metered calls of the generate role are not quite: they vary by
about 1 part in 10 000 with the hash seed of the interpreter, for the delivered worker as well. Times are
single runs on one host, recorded and never used for a decision.
"""
from pathlib import Path
import argparse, json, os, platform, time
import a17g2d_families as D
import a17g2h_run as R
import a17g2h_search as S
import a14_checker as I
import a9_partition as V
from cg_contract import F, Invalid, canonical, need, parse, sha

ROOT = Path(__file__).resolve().parent
HEADER = 'cg-a17g2h-header-v1'; ROW = 'cg-a17g2h-row-v1'; REGISTRATION = 'cg-a17g2h-preregistration-v1'; EVALUATION = 'cg-a17g2h-evaluation-v1'
MODULES = ('a17g2h_vector.py', 'a17g2h_search.py', 'a17g2h_worker.py', 'a17g2h_run.py', 'a17g2h_study.py')
MODES = ('delivered', 'upgrade', 'search')
LIMITS = dict(cpu=120, seconds=120, ops=20_000_000, bits=8192, memory=512)
FRAMES = dict(wide=dict(radius='2', epsilon='1', offset=('0', '0'), work=129, budget=128),
              narrow=dict(radius='1', epsilon='1/2', offset=('0', '0'), work=129, budget=64),
              shifted=dict(radius='3/2', epsilon='3/4', offset=('1/5', '-1/7'), work=257, budget=128))
EXPLORATION = dict(families=('perturbed_jordan', 'frank', 'lesp', 'dense'), sizes=(2, 3, 4, 6))
HELDOUT = dict(families=('clement', 'triw', 'limacon', 'bullhead', 'parter', 'convdiff', 'circulant', 'dense2'), sizes=(2, 3, 5, 7))
SEED = 20261223
LEDGER_LIMIT = 2_000_000                                                             # metered calls per role in the delivered jobs
MIN_REDUCTION = F(1, 10); MAX_COST = F(21, 20)

HYPOTHESES = (
    dict(id='H1', name='soundness', kind='universal', statement='No verifier rejects a certificate, and no cell certified INSIDE in one of the three partitions of a claim shares area with a cell certified OUTSIDE in another.',
         falsified_if='one rejected certificate or one such pair of cells'),
    dict(id='H2', name='upgrade is never worse', kind='universal', statement='The upgrade keeps the paths, every certified leaf and the upper end of the interval, and does not lower the lower end (CG-F93, a check of the implementation).',
         falsified_if='one claim where it does not'),
    dict(id='H3', name='search is never worse', kind='universal', statement='With the same number of probes the interval of the new search is at most as wide as that of the delivered search. Not a theorem: the search is greedy.',
         falsified_if='one claim with a wider interval'),
    dict(id='H4', name='effect', kind='total', statement='Summed over all planned claims the new search reduces the interval width by at least 10 %.',
         falsified_if='total width of search > 9/10 of the total width of delivered'),
    dict(id='H5', name='nothing left for a vector', kind='universal', statement='For n >= 3, every leaf the new search leaves UNKNOWN has an exact proof that no constant vector certifies it.',
         falsified_if='one such leaf without that proof, or one that a vector certifies'),
    dict(id='H6', name='cost', kind='total', statement='Summed over all planned claims the metered calls of the generate role grow by at most 5 %.',
         falsified_if='total calls of search > 21/20 of the total calls of delivered'),
)
DESCRIPTIVE = ('width reduction per frame, family and size', 'certificate bytes', 'CPU time per role', 'runs above the 2 000 000 calls per role of the delivered jobs', 'n = 2: leaves with neither a vector nor an exclusion')


# ---- models ---------------------------------------------------------------------------------

def lcg(state):
    while True: state = (D.LCG_A * state + D.LCG_C) % D.LCG_M; yield state >> 33


def raw(family, n):
    """Exact entries (re, im) of a held-out family; i, j from 0."""
    def fill(f): return [[tuple(map(F, f(i, j))) for j in range(n)] for i in range(n)]
    if family == 'clement': return fill(lambda i, j: (i + 1 if j == i + 1 else n - i if j == i - 1 else 0, 0))
    if family == 'triw': return fill(lambda i, j: (i if i == j else -1 if j > i else 0, 0))
    if family == 'limacon': return fill(lambda i, j: (1 if j - i in (1, 2) else 0, 0))
    if family == 'bullhead': return fill(lambda i, j: {-1: (0, 2), 2: (1, 0), 3: (F(7, 10), 0)}.get(i - j, (0, 0)))
    if family == 'parter': return fill(lambda i, j: (1 / (i - j + F(1, 2)), 0))
    if family == 'convdiff': return fill(lambda i, j: {0: (2, 0), 1: (F(-1, 4), 0), -1: (F(-7, 4), 0)}.get(j - i, (0, 0)))
    g = lcg(SEED + n)
    if family == 'circulant':                                                        # normal: sigma_min is the distance to the spectrum
        row = [(next(g) % 7 - 3, next(g) % 7 - 3) for _ in range(n)]; return fill(lambda i, j: row[(j - i) % n])
    need(family == 'dense2', 'STUDY_FAMILY'); return [[(F(next(g) % 13 - 6, 3), F(next(g) % 13 - 6, 3)) for _ in range(n)] for _ in range(n)]


def matrix(family, n):
    if family in D.FAMILIES: return D.matrix(family, n)
    return [[[str(x), str(y)] for x, y in r] for r in D.normalise(raw(family, n))]


def claim(family, n, frame):
    f = FRAMES[frame]; a = matrix(family, n); r = F(f['radius'])
    c = [F(round(4 * sum(F(a[i][i][k]) for i in range(n)) / n), 4) + F(f['offset'][k]) for k in (0, 1)]
    return dict(schema='cg-a3-claim-v1', matrix=a, epsilon=f['epsilon'], domain=[str(v) for v in (c[0] - r, c[0] + r, c[1] - r, c[1] + r)], depth=6, budget=f['budget'], target_unknown='1/3')


def plan(part):
    """Planned claims in a fixed order that spreads the sizes over the shards."""
    p = dict(exploration=EXPLORATION, heldout=HELDOUT)[part]
    return [dict(family=f, n=n, frame=k, work=FRAMES[k]['work'], claim=claim(f, n, k)) for n in p['sizes'] for k in FRAMES for f in p['families']]


def label(x): return f"{x['family']}-{x['n']}-{x['frame']}"
def design(part): return dict(frames=FRAMES, limits=LIMITS, seed=SEED, modes=MODES, plan=[dict(label=label(x), work=x['work'], claim_sha256=sha(canonical(x['claim']))) for x in plan(part)])
def code(): return {m: sha((ROOT / m).read_bytes()) for m in MODULES}
def plain(x): return json.loads(canonical(x))


# ---- running --------------------------------------------------------------------------------

def attempt(o, mode, work, previous):
    t = time.monotonic_ns()
    try: z = R.run(o, mode, work, previous, **LIMITS)
    except Invalid as e: return dict(status='FAILED', reason=str(e)[:300], wall_us=(time.monotonic_ns() - t) // 1000)
    return dict(status='VERIFIED', certificate=z['certificate'], telemetry=z['telemetry'], wall_us=(time.monotonic_ns() - t) // 1000,
                calls={k: v['arithmetic']['method_calls'] for k, v in z['roles'].items()}, cpu_us={k: v['child_cpu_us'] for k, v in z['roles'].items()})


def measure(x):
    runs = {'delivered': attempt(x['claim'], 'delivered', x['work'], None)}
    runs['upgrade'] = attempt(x['claim'], 'upgrade', x['work'], runs['delivered']['certificate']) if runs['delivered']['status'] == 'VERIFIED' else dict(status='FAILED', reason='NO_CERTIFICATE_TO_UPGRADE', wall_us=0)
    runs['search'] = attempt(x['claim'], 'search', x['work'], None)
    return dict(schema=ROW, label=label(x), family=x['family'], n=x['n'], frame=x['frame'], work=x['work'], claim=x['claim'], runs=runs)


def write(f, row): f.write(canonical(row) + b'\n'); f.flush(); os.fsync(f.fileno())


# ---- evaluation -----------------------------------------------------------------------------

RESOURCE = ('ARITHMETIC_OP_LIMIT', 'ARITHMETIC_BIT_BOUND', 'RATIONAL_RESULT_BITS', 'WORKER_TIMEOUT', 'DEADLINE', 'MemoryError', 'WORKER_ERROR:-')


def rejected(run):
    """A verifier said no. Running out of a resource is a missing answer, not a rejection."""
    r = run.get('reason', ''); return run['status'] != 'VERIFIED' and r.startswith(('VERIFY:', 'INDEPENDENT:')) and not any(k in r for k in RESOURCE)


def cells(q, c): return [(V.box_for(q, x['path']), x['proof']['tag']) for x in c['leaves']]
def meets(a, b): return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def inspect(row):
    """Facts of one planned row, from certificates verified here."""
    o = row['claim']; q = parse(o); out = dict(label=row['label'], rejected=[m for m in MODES if rejected(row['runs'][m])], runs={}); part = {}; certs = {}
    for m in MODES:
        r = row['runs'][m]
        if r['status'] != 'VERIFIED': out['runs'][m] = dict(read=False, reason=r['reason']); continue
        c = r['certificate']; old = certs.get('delivered') if m == 'upgrade' and c['parent'] is not None else None
        try: a = V.verify(o, c, old); b = I.verify(o, c, old); need(a['interval'] == b['interval'], 'STUDY_INTERVALS')
        except (Invalid, KeyError, TypeError) as e: out['rejected'].append(m); out['runs'][m] = dict(read=False, reason='EVALUATION:' + str(e)[:200]); continue
        lo, hi = map(F, a['interval']); certs[m] = c; part[m] = cells(q, c)
        out['runs'][m] = dict(read=True, interval=a['interval'], width=str(hi - lo), leaves=len(c['leaves']), bytes=len(canonical(c)), calls=r['calls'], cpu_us=r['cpu_us'])
    out['conflicts'] = sum(meets(b, d) for m in part for k in part for b, t in part[m] if t == 'INSIDE' for d, s in part[k] if s == 'OUTSIDE')
    if 'delivered' in certs and 'upgrade' in certs:
        a, b = certs['delivered'], certs['upgrade']; new = {x['path']: x['proof'] for x in b['leaves']}
        out['upgrade_kept'] = (set(new) == {x['path'] for x in a['leaves']} and all(new[x['path']] == x['proof'] for x in a['leaves'] if x['proof']['tag'] != 'UNKNOWN')
                               and F(a['interval'][1]) == F(b['interval'][1]) and F(a['interval'][0]) <= F(b['interval'][0]))
    if 'search' in certs: out['exclusions'] = S.exclusions(o, certs['search'])
    return out


def judge(facts, planned, sizes):
    """Verdicts from the facts of the rows that belong to the design, by CG-M70."""
    read = lambda x, *m: x is not None and all(x['runs'][k]['read'] for k in m); rows = [facts.get(k) for k in planned]; out = {}

    def universal(names, bad, scope=rows):
        if any(x is not None and bad(x) for x in scope): return 'FALSIFIED'
        return 'NOT_FALSIFIED' if scope and all(read(x, *names) for x in scope) else 'INCONCLUSIVE'

    def total(value, limit):
        if not rows or not all(read(x, 'delivered', 'search') for x in rows): return 'INCONCLUSIVE'
        return 'FALSIFIED' if sum(value(x['runs']['search']) for x in rows) > limit * sum(value(x['runs']['delivered']) for x in rows) else 'NOT_FALSIFIED'

    width = lambda r: F(r['width'])
    out['H1'] = universal(MODES, lambda x: x['rejected'] or x['conflicts'])
    out['H2'] = universal(('delivered', 'upgrade'), lambda x: x.get('upgrade_kept') is False)
    out['H3'] = universal(('delivered', 'search'), lambda x: read(x, 'delivered', 'search') and width(x['runs']['search']) > width(x['runs']['delivered']))
    out['H4'] = total(width, 1 - MIN_REDUCTION)
    out['H5'] = universal(('search',), lambda x: 'exclusions' in x and bool(x['exclusions']['open'] or x['exclusions']['missed']), [facts.get(k) for k in planned if sizes[k] >= 3])
    out['H6'] = total(lambda r: r['calls']['generate'], MAX_COST)
    return out


def totals(facts):
    full = [x for x in facts if all(x['runs'][m]['read'] for m in MODES)]; s = {m: sum((F(x['runs'][m]['width']) for x in full), F(0)) for m in MODES}
    out = dict(claims=len(full), width={m: str(v) for m, v in s.items()}, reduction={m: None if s['delivered'] == 0 else round(float(1 - s[m] / s['delivered']), 4) for m in ('upgrade', 'search')},
               narrower={m: sum(F(x['runs'][m]['width']) < F(x['runs']['delivered']['width']) for x in full) for m in ('upgrade', 'search')},
               wider={m: sum(F(x['runs'][m]['width']) > F(x['runs']['delivered']['width']) for x in full) for m in ('upgrade', 'search')})
    for k, f in (('bytes', lambda r: r['bytes']), ('generate_calls', lambda r: r['calls']['generate']), ('verify_calls', lambda r: r['calls']['verify']), ('independent_calls', lambda r: r['calls']['independent']),
                 ('generate_cpu_us', lambda r: r['cpu_us']['generate']), ('above_ledger_limit', lambda r: max(r['calls'].values()) > LEDGER_LIMIT)):
        out[k] = {m: sum(f(x['runs'][m]) for x in full) for m in MODES}
    out['exclusions'] = {k: sum(x['exclusions'][k] if type(x['exclusions'][k]) is int else len(x['exclusions'][k]) for x in full) for k in ('unknown', 'excluded', 'open', 'missed')}
    return out


def evaluate(rows, part):
    p = plan(part); want = {label(x): x for x in p}; names = [r.get('label') for r in rows]; seen = {}; outside = []
    for k, r in zip(names, rows):
        x = want.get(k)
        if r.get('schema') == ROW and x is not None and names.count(k) == 1 and plain(x['claim']) == r.get('claim') and r.get('work') == x['work']: seen[k] = r
        else: outside.append(k)
    facts = {k: inspect(r) for k, r in seen.items()}; sizes = {k: x['n'] for k, x in want.items()}
    groups = {g: {str(v): totals([facts[k] for k, x in want.items() if k in facts and x[g] == v]) for v in dict.fromkeys(x[g] for x in p)} for g in ('frame', 'family', 'n')}
    return dict(schema=EVALUATION, part=part, release='HOLD', planned=len(p), rows=len(rows), counted=len(facts), outside=outside, missing=[k for k in want if k not in facts],
                hypotheses=judge(facts, list(want), sizes), total=totals(list(facts.values())), by=groups, facts=[facts[k] for k in want if k in facts])


# ---- files ----------------------------------------------------------------------------------

def registration(exploration):
    d = plain(design('heldout'))
    return dict(schema=REGISTRATION, release='HOLD', status='REGISTERED_BEFORE_HELDOUT_RUNS', written_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), design=d, design_sha256=sha(canonical(d)), code_sha256=code(),
                exploration=[dict(file=Path(p).name, sha256=sha(Path(p).read_bytes())) for p in exploration], hypotheses=list(HYPOTHESES), descriptive=list(DESCRIPTIVE),
                rules=['No held-out claim was run through any search before this file was pushed.', 'Every row is reported; none is repeated.',
                       'A deviation is recorded in a later file, never by editing this one.'])


def registered(path):
    r = json.loads(Path(path).read_text()); d = plain(design('heldout'))
    need(r.get('schema') == REGISTRATION and r.get('design') == d and r.get('design_sha256') == sha(canonical(d)), 'STUDY_REGISTRATION_DESIGN'); need(r.get('code_sha256') == code(), 'STUDY_REGISTRATION_CODE')
    return sha(Path(path).read_bytes())


def load_rows(files):
    """(headers, rows). A file starts with a header; joined shards have several. All must name the running code.
    A torn last line is an error, not a row."""
    heads = []; rows = []
    for f in files:
        need(f.read_bytes().endswith(b'\n'), 'STUDY_TORN_FILE'); x = [json.loads(v) for v in f.read_text().splitlines()]
        h = [v for v in x if v.get('schema') == HEADER]; need(x[0].get('schema') == HEADER and all(v.get('code_sha256') == code() for v in h), 'STUDY_HEADER'); heads += h; rows += [v for v in x if v.get('schema') != HEADER]
    return heads, rows


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--part', required=True, choices=('exploration', 'preregister', 'heldout', 'evaluate')); p.add_argument('--out', required=True, type=Path)
    p.add_argument('--registration', type=Path); p.add_argument('--shard', default='1/1'); p.add_argument('--rows', nargs='*', type=Path, default=[]); p.add_argument('--of', choices=('exploration', 'heldout'), default='heldout')
    a = p.parse_args(argv); i, k = map(int, a.shard.split('/')); need(1 <= i <= k, 'STUDY_SHARD')
    if a.part == 'preregister': need(a.rows, 'STUDY_EXPLORATION'); body = registration(a.rows)
    elif a.part == 'evaluate':
        need(a.rows, 'STUDY_ROWS'); heads, rows = load_rows(a.rows); body = evaluate(rows, a.of); body['headers'] = heads
        body['files'] = [dict(file=f.name, sha256=sha(f.read_bytes())) for f in a.rows]; body['code_sha256'] = code()
    else:
        head = dict(schema=HEADER, part=a.part, shard=a.shard, started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), code_sha256=code(), registration_sha256=None,
                    host=dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(), cpus=os.cpu_count()))
        if a.part == 'heldout': need(a.registration is not None, 'STUDY_REGISTRATION'); head['registration_sha256'] = registered(a.registration)
        with a.out.open('xb') as f:
            write(f, head)
            for x in plan(a.part)[i - 1::k]:
                row = measure(x); write(f, row); r = row['runs']
                print(row['label'], *(f"{m}={v['certificate']['interval']}" if v['status'] == 'VERIFIED' else f"{m}={v['reason'][:120]}" for m, v in r.items()), flush=True)
        return
    with a.out.open('x') as f: f.write(json.dumps(body, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__': main()
