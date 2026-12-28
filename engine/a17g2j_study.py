"""A17g2j study: the greedy search of A17g2h against the planned search, on matrices never run before.

For every planned claim six bounded runs, each checked by both delivered verifiers, and one bound:
  greedy, plan               the full number of probes of the frame
  greedy_small, plan_small   33 probes
  greedy_tiny, plan_tiny     17 probes
  bound                      a17g2j_bound for the claim, checked by a17g2j_bound.check

This is round 3, with the hypotheses of round 2 word for word. The files of the earlier rounds end in _1 and _2.
  Round 1 (code and registration of commit 34777e0): H2 falsified by one claim at 33 probes; the search was corrected.
  Round 2 (commit f3d2459): inconclusive. For one of 160 claims no search with the vectors of A17g2h came to an end
           (a17g2j_vector); by the rules a missing answer decides nothing. The descent is bounded now.
Neither round is evidence for the present code, and their claims are known claims now.

  --part revisit       the 400 known claims of both rounds with the present code, in this process. Not evidence.
  --part preregister   design, hypotheses, decision rules and code digests. Pushed before the first held-out run.
  --part heldout       refuses to start unless design and code equal the registration.
  --part evaluate      reads rows, verifies every certificate and every bound again and applies the decision rules.

Rows, shards, files and decision rules as in a17g2h_study (CG-M70, CG-M73): one synced line per claim, a
failed run is a row with its reason and is not repeated, missing evidence never helps a hypothesis, areas and
tags come from certificates verified during the evaluation. Only calls, probes and times are taken from the row.
"""
from math import comb
from multiprocessing import Pool
from pathlib import Path
import argparse, gzip, json, os, platform, time
import a14_checker as I
import a17g2h_run as H
import a17g2h_study as T
import a17g2j_bound as B
import a17g2j_run as R
import a17g2j_search as P
import a9_partition as V
from cg_contract import F, Invalid, canonical, need, parse, sha

ROOT = Path(__file__).resolve().parent
HEADER = 'cg-a17g2j-header-v3'; ROW = 'cg-a17g2j-row-v3'; REGISTRATION = 'cg-a17g2j-preregistration-v3'; EVALUATION = 'cg-a17g2j-evaluation-v3'; REVISIT = 'cg-a17g2j-revisit-v1'
MODULES = ('a17g2j_plan.py', 'a17g2j_vector.py', 'a17g2j_search.py', 'a17g2j_worker.py', 'a17g2j_run.py', 'a17g2j_bound.py', 'a17g2j_study.py')
MODES = ('greedy', 'plan', 'greedy_small', 'plan_small', 'greedy_tiny', 'plan_tiny'); PAIRS = tuple(zip(MODES[::2], MODES[1::2])); FEW = dict(small=33, tiny=17)
LIMITS = T.LIMITS
FRAMES = dict(wide=dict(radius='2', epsilon='1', offset=('0', '0'), work=129, budget=128), narrow=dict(radius='1', epsilon='1/2', offset=('0', '0'), work=129, budget=64),
              shifted=dict(radius='3/2', epsilon='3/4', offset=('1/5', '-1/7'), work=257, budget=128),
              coarse=dict(radius='3', epsilon='1/2', offset=('0', '0'), work=129, budget=64), few=dict(radius='2', epsilon='1', offset=('1/9', '1/11'), work=129, budget=24))
EXPLORATION = dict(families=('perturbed_jordan', 'frank', 'lesp', 'dense'), sizes=(2, 3, 5, 8))
ROUND1 = dict(families=('chow', 'leslie', 'gfpp', 'twisted', 'dramadah', 'invhess', 'sparse', 'dense3'), sizes=(2, 3, 5, 8))
ROUND2 = dict(families=('hanowa', 'kms_tri', 'hilbert', 'pascal_alt', 'arrow', 'bidiag', 'scattered', 'dense4'), sizes=(2, 3, 5, 8))
HELDOUT = dict(families=('unitshift', 'cauchy_shift', 'companion_c', 'minmax', 'block2', 'checker', 'wide_band', 'dense5'), sizes=(2, 3, 5, 8))
SEED = 20261228
MAX_WIDTH = F(9, 10); MAX_CALLS = F(1, 2); MAX_GAP = F(1, 4)

HYPOTHESES = (
    dict(id='H1', name='soundness', kind='universal', statement='No verifier rejects a certificate or a bound, no cell certified INSIDE in one partition of a claim shares area with a cell certified OUTSIDE in another, and no certificate is narrower than the lower bound of its claim.',
         falsified_if='one rejection, one such pair of cells, or one width below the bound'),
    dict(id='H2', name='never wider', kind='universal', statement='With the same limit of probes the interval of the planned search is at most as wide as that of the greedy search, with the full number of probes, with 33 and with 17. Not a theorem.',
         falsified_if='one claim with a wider interval in one of the three pairs'),
    dict(id='H3', name='effect', kind='total', statement='Summed over all planned claims the planned search reduces the interval width of the greedy search by at least 10 % (full number of probes).',
         falsified_if='total width of plan > 9/10 of the total width of greedy'),
    dict(id='H4', name='cost', kind='total', statement='Summed over all planned claims the planned search needs at most half of the metered calls of the generate role (full number of probes).',
         falsified_if='total calls of plan > 1/2 of the total calls of greedy'),
    dict(id='H5', name='few probes', kind='total', statement='Summed over all planned claims the planned search with 33 probes is at most as wide as the greedy search with the full number.',
         falsified_if='total width of plan_small > total width of greedy'),
    dict(id='H6', name='close to the best possible', kind='total', statement='Summed over all planned claims at most 25 % of the width of the planned search lies above the proven lower bound for every sound partition.',
         falsified_if='total width of plan - total bound > 1/4 of the total width of plan'),
    dict(id='H7', name='effect in every family', kind='universal', statement='The family is the independent unit: in each of the eight families the summed width of the planned search is below that of the greedy search. If neither search were better, each direction equally likely, all eight would agree by chance with probability 1/256.',
         falsified_if='one family whose summed width is not smaller'),
)
DESCRIPTIVE = ('widths, probes, calls and gap per frame, family and size', 'claims proven optimal', 'families in which the planned search is narrower in total', 'CPU time per role', 'runs above the 2 000 000 calls per role of the delivered jobs')


# ---- models ---------------------------------------------------------------------------------

def raw(family, n):
    """Exact entries (re, im) of a held-out family; i, j from 0."""
    def fill(f): return [[tuple(map(F, f(i, j))) for j in range(n)] for i in range(n)]
    if family == 'chow': return fill(lambda i, j: (1 if i >= j - 1 else 0, 0))                                       # Toeplitz, lower Hessenberg
    if family == 'leslie': return fill(lambda i, j: (F(n - j, 2) if i == 0 else F(j + 1, n) if i == j + 1 else 0, 0))    # births in the first row, survival below
    if family == 'gfpp': return fill(lambda i, j: (1 if i == j or j == n - 1 else -1 if i > j else 0, 0))
    if family == 'twisted': return fill(lambda i, j: {0: (F(2 * i, n), F(i * i, n * n)), 1: (F(i + 1, n), 0), -1: (0, F(1, 2))}.get(j - i, (0, 0)))   # variable coefficients, complex
    if family == 'dramadah': return fill(lambda i, j: (1 if j - i in (0, 1) or i - j in (2, 3) else 0, 0))
    if family == 'invhess': return fill(lambda i, j: (F(j + 1, n) if i >= j else F(-(i + 1), n), 0))
    g = T.lcg(SEED + n)
    if family == 'sparse': return [[(F(next(g) % 9 - 4, 2), F(next(g) % 9 - 4, 2)) if next(g) % 3 == 0 or i == j else (F(0), F(0)) for j in range(n)] for i in range(n)]
    if family == 'dense3': return [[(F(next(g) % 17 - 8, 4), F(next(g) % 17 - 8, 4)) for _ in range(n)] for _ in range(n)]
    h = n // 2                                                                       # round 2
    if family == 'hanowa': return fill(lambda i, j: (-1 if i == j else -(i + 1) if j == i + h else j + 1 if i == j + h else 0, 0))    # normal for even n, eigenvalues on a line
    if family == 'kms_tri':                                                          # upper triangular powers of (1 + i)/2
        p = [(F(1), F(0))]
        for _ in range(n): x, y = p[-1]; p.append(((x - y) / 2, (x + y) / 2))
        return fill(lambda i, j: p[j - i] if j >= i else (0, 0))
    if family == 'hilbert': return fill(lambda i, j: (F(4, i + j + 1), 0))
    if family == 'pascal_alt': return fill(lambda i, j: (F((-1) ** j * comb(i, j), 1 + i), 0))
    if family == 'arrow': return fill(lambda i, j: (F(i, 2) if i == j else 0, 1 if i == 0 < j else F(1, 2) if j == 0 < i else 0))
    if family == 'bidiag': return fill(lambda i, j: ((-1) ** i if i == j else F(3, 2) if j == i + 1 else 0, F(i, n) if i == j else 0))
    if family == 'scattered': return [[(F(next(g) % 13 - 6, 4), F(next(g) % 13 - 6, 4)) if i == j else (F(0), F(0)) for j in range(n)] for i in range(n)]                # diagonal: small disks
    if family == 'dense4': return [[(F(next(g) % 7 - 3), F(next(g) % 7 - 3)) for _ in range(n)] for _ in range(n)]
    if family == 'unitshift': return fill(lambda i, j: ((1 - i * i) / F(1 + i * i), 2 * i / F(1 + i * i)) if i == j else (1 if j == (i + 1) % n else 0, 0))      # round 3: rational points of the unit circle, cyclic shift
    if family == 'cauchy_shift': return fill(lambda i, j: (1 / (i - j + F(1, 3)), 0))
    if family == 'companion_c': return fill(lambda i, j: (1 if i == j + 1 else 0, 0) if j < n - 1 else (F(i % 3 - 1), F(1, i + 1) if i else F(1, 2)) if i < n - 1 or n < 3 else (1, 1))
    if family == 'minmax': return fill(lambda i, j: (F(min(i, j) + 1, max(i, j) + 1) if i <= j else F(-(j + 1), i + 1), 0))
    if family == 'block2': return fill(lambda i, j: (F(i // 2, 2) if i == j else 1 if i // 2 == j // 2 and j > i else F(1, 2) if j == i + 2 else 0, F(-1, 2) if i // 2 == j // 2 and i > j else 0))
    if family == 'checker': return fill(lambda i, j: (1 if (i + j) % 2 else 0, 1 if (i + j) % 2 == 0 and i < j else 0) if i != j else (F(i, 4), 0))
    if family == 'wide_band': return fill(lambda i, j: (F(3 - abs(i - j), 2 if i < j else 4) if 0 < abs(i - j) < 3 else 0, F(i % 2) if i == j else 0))
    need(family == 'dense5', 'STUDY_FAMILY'); return [[(F(next(g) % 21 - 10, 5), F(next(g) % 21 - 10, 5)) for _ in range(n)] for _ in range(n)]


def matrix(family, n):
    if family in EXPLORATION['families']: return T.matrix(family, n)
    return [[[str(x), str(y)] for x, y in r] for r in T.D.normalise(raw(family, n))]


def claim(family, n, frame):
    f = FRAMES[frame]; a = matrix(family, n); r = F(f['radius'])
    c = [F(round(4 * sum(F(a[i][i][k]) for i in range(n)) / n), 4) + F(f['offset'][k]) for k in (0, 1)]
    return dict(schema='cg-a3-claim-v1', matrix=a, epsilon=f['epsilon'], domain=[str(v) for v in (c[0] - r, c[0] + r, c[1] - r, c[1] + r)], depth=6, budget=f['budget'], target_unknown='1/3')


def plan(part):
    """Planned claims in a fixed order that spreads the sizes over the shards."""
    p = dict(exploration=EXPLORATION, round1=ROUND1, round2=ROUND2, heldout=HELDOUT)[part]
    return [dict(family=f, n=n, frame=k, work=FRAMES[k]['work'], claim=claim(f, n, k)) for n in p['sizes'] for k in FRAMES for f in p['families']]


label = T.label; plain = T.plain
def design(part): return dict(frames=FRAMES, limits=LIMITS, seed=SEED, modes=MODES, few=FEW, fine=B.FINE, plan=[dict(label=label(x), work=x['work'], claim_sha256=sha(canonical(x['claim']))) for x in plan(part)])
def code(): return {m: sha((ROOT / m).read_bytes()) for m in MODULES}


# ---- running --------------------------------------------------------------------------------

def attempt(o, mode, work):
    t = time.monotonic_ns()
    try: z = H.run(o, 'search', work, None, **LIMITS) if mode.startswith('greedy') else R.run(o, work, None, **LIMITS)
    except Invalid as e: return dict(status='FAILED', reason=str(e)[:300], wall_us=(time.monotonic_ns() - t) // 1000)
    return dict(status='VERIFIED', certificate=z['certificate'], telemetry=z['telemetry'], wall_us=(time.monotonic_ns() - t) // 1000,
                calls={k: v['arithmetic']['method_calls'] for k, v in z['roles'].items()}, cpu_us={k: v['child_cpu_us'] for k, v in z['roles'].items()})


def measure(x):
    o = x['claim']; runs = {m: attempt(o, m, FEW.get(m.split('_')[-1], x['work'])) for m in MODES}; t = time.process_time_ns(); b = None
    if runs['plan']['status'] == 'VERIFIED':
        try: b = dict(status='MADE', bound=B.bound(o, runs['plan']['certificate']))
        except (Invalid, ArithmeticError) as e: b = dict(status='FAILED', reason=str(e)[:300])
        b['cpu_us'] = (time.process_time_ns() - t) // 1000
    return dict(schema=ROW, label=label(x), family=x['family'], n=x['n'], frame=x['frame'], work=x['work'], claim=o, runs=runs, bound=b or dict(status='FAILED', reason='NO_CERTIFICATE'))


# ---- evaluation -----------------------------------------------------------------------------

def inspect(row):
    """Facts of one planned row, from certificates and bounds verified here."""
    o = row['claim']; q = parse(o); out = dict(label=row['label'], rejected=[m for m in MODES if T.rejected(row['runs'][m])], runs={}, bound=dict(read=False)); part = {}
    for m in MODES:
        r = row['runs'][m]
        if r['status'] != 'VERIFIED': out['runs'][m] = dict(read=False, reason=r['reason']); continue
        c = r['certificate']
        try: a = V.verify(o, c); b = I.verify(o, c); need(a['interval'] == b['interval'], 'STUDY_INTERVALS')
        except (Invalid, KeyError, TypeError) as e: out['rejected'].append(m); out['runs'][m] = dict(read=False, reason='EVALUATION:' + str(e)[:200]); continue
        lo, hi = map(F, a['interval']); part[m] = T.cells(q, c); t = r['telemetry']
        out['runs'][m] = dict(read=True, interval=a['interval'], width=str(hi - lo), leaves=len(c['leaves']), bytes=len(canonical(c)), calls=r['calls'], cpu_us=r['cpu_us'], probes=t['epoch_probes_reported'], plan=t.get('plan'))
    out['conflicts'] = sum(T.meets(b, d) for m in part for k in part for b, t in part[m] if t == 'INSIDE' for d, s in part[k] if s == 'OUTSIDE')
    if row['bound']['status'] == 'MADE' and 'plan' in part:
        try: r = B.check(o, row['runs']['plan']['certificate'], row['bound']['bound']); out['bound'] = dict(read=True, lower=r['lower'], points=r['points'], optimal=r['optimal'], cpu_us=row['bound']['cpu_us'])
        except (Invalid, KeyError, TypeError) as e: out['rejected'].append('bound'); out['bound'] = dict(read=False, reason='EVALUATION:' + str(e)[:200])
    elif row['bound']['status'] != 'MADE': out['bound']['reason'] = row['bound']['reason']
    out['below_bound'] = [m for m in part if out['bound']['read'] and F(out['runs'][m]['width']) < F(out['bound']['lower'])]
    return out


def judge(facts, planned, family):
    """Verdicts from the facts of the rows that belong to the design, by CG-M70."""
    rows = [facts.get(k) for k in planned]; out = {}; width = lambda x, m: F(x['runs'][m]['width']); read = lambda x, *m: x is not None and all(x['runs'][k]['read'] for k in m); bounded = lambda x: x is not None and x['bound']['read']

    def universal(bad, full):
        if any(x is not None and bad(x) for x in rows): return 'FALSIFIED'
        return 'NOT_FALSIFIED' if rows and all(map(full, rows)) else 'INCONCLUSIVE'

    def total(bad, full):
        if not rows or not all(map(full, rows)): return 'INCONCLUSIVE'
        return 'FALSIFIED' if sum((bad(x) for x in rows), F(0)) > 0 else 'NOT_FALSIFIED'

    out['H1'] = universal(lambda x: x['rejected'] or x['conflicts'] or x['below_bound'], lambda x: read(x, *MODES) and bounded(x))
    out['H2'] = universal(lambda x: any(read(x, a, b) and width(x, b) > width(x, a) for a, b in PAIRS), lambda x: read(x, *MODES))
    out['H3'] = total(lambda x: width(x, 'plan') - MAX_WIDTH * width(x, 'greedy'), lambda x: read(x, 'greedy', 'plan'))
    out['H4'] = total(lambda x: x['runs']['plan']['calls']['generate'] - MAX_CALLS * x['runs']['greedy']['calls']['generate'], lambda x: read(x, 'greedy', 'plan'))
    out['H5'] = total(lambda x: width(x, 'plan_small') - width(x, 'greedy'), lambda x: read(x, 'greedy', 'plan_small'))
    out['H6'] = total(lambda x: (1 - MAX_GAP) * width(x, 'plan') - F(x['bound']['lower']), lambda x: read(x, 'plan') and bounded(x))
    groups = [[facts.get(k) for k in planned if family[k] == f] for f in dict.fromkeys(family[k] for k in planned)]; full = [g for g in groups if all(read(x, 'greedy', 'plan') for x in g)]
    out['H7'] = 'FALSIFIED' if any(sum(width(x, 'plan') - width(x, 'greedy') for x in g) >= 0 for g in full) else 'NOT_FALSIFIED' if groups and len(full) == len(groups) else 'INCONCLUSIVE'
    return out


def totals(facts):
    full = [x for x in facts if x['bound']['read'] and all(x['runs'][m]['read'] for m in MODES)]; s = {m: sum((F(x['runs'][m]['width']) for x in full), F(0)) for m in MODES}; low = sum((F(x['bound']['lower']) for x in full), F(0))
    count = lambda f: {b: sum(f(F(x['runs'][b]['width']), F(x['runs'][a]['width'])) for x in full) for a, b in PAIRS}
    out = dict(claims=len(full), width={m: str(v) for m, v in s.items()}, lower=str(low), reduction={b: round(float(1 - s[b] / s[a]), 4) if s[a] else None for a, b in PAIRS}, gap=round(float(1 - low / s['plan']), 4) if s['plan'] else None,
               narrower=count(lambda b, a: b < a), wider=count(lambda b, a: b > a), optimal={m: sum(F(x['runs'][m]['width']) == F(x['bound']['lower']) for x in full) for m in MODES}, bound_cpu_us=sum(x['bound']['cpu_us'] for x in full))
    for k, f in (('probes', lambda r: r['probes']), ('leaves', lambda r: r['leaves']), ('bytes', lambda r: r['bytes']), *((f'{r}_calls', lambda x, r=r: x['calls'][r]) for r in ('generate', 'verify', 'independent')), *((f'{r}_cpu_us', lambda x, r=r: x['cpu_us'][r]) for r in ('generate', 'verify', 'independent')),
                 ('above_ledger_limit', lambda r: max(r['calls'].values()) > T.LEDGER_LIMIT), ('confirmed', lambda r: (r['plan'] or {}).get('status') == 'CONFIRMED'), ('late', lambda r: (r['plan'] or {}).get('late', 0))):
        out[k] = {m: sum(f(x['runs'][m]) for x in full) for m in MODES}
    return out


def evaluate(rows, part):
    p = plan(part); want = {label(x): x for x in p}; names = [r.get('label') for r in rows]; seen = {}; outside = []
    for k, r in zip(names, rows):
        x = want.get(k)
        if r.get('schema') == ROW and x is not None and names.count(k) == 1 and plain(x['claim']) == r.get('claim') and r.get('work') == x['work']: seen[k] = r
        else: outside.append(k)
    facts = {k: inspect(r) for k, r in seen.items()}
    groups = {g: {str(v): totals([facts[k] for k, x in want.items() if k in facts and x[g] == v]) for v in dict.fromkeys(x[g] for x in p)} for g in ('frame', 'family', 'n')}
    return dict(schema=EVALUATION, part=part, release='HOLD', planned=len(p), rows=len(rows), counted=len(facts), outside=outside, missing=[k for k in want if k not in facts],
                hypotheses=judge(facts, list(want), {k: x['family'] for k, x in want.items()}), total=totals(list(facts.values())), by=groups, facts=[facts[k] for k in want if k in facts])


# ---- files ----------------------------------------------------------------------------------

def lines(path):
    """The lines of a stored file; the files of the earlier rounds are compressed."""
    raw = Path(path).read_bytes(); return (gzip.decompress(raw) if Path(path).suffix == '.gz' else raw).decode().splitlines()


def again(r):
    o = r['claim']; x = dict(label=r['label'])
    for m, w, k in (('full', r['work'], 'greedy'), ('small', 33, 'greedy_small'), ('tiny', 17, 'greedy_tiny')):
        c, t = P.generate(o, w); V.verify(o, c); g = r['runs'].get(k, {}); i, j = ([F(v) for v in y['interval']] for y in (c, g.get('certificate', c)))
        x[m] = dict(plan=str(i[1] - i[0]), greedy=str(j[1] - j[0]) if 'certificate' in g else None, probes=t['epoch_probes_reported'], status=t['plan']['status'], late=t['plan']['late'])
    return x


def revisit(files):
    """Known claims, present code: widths and probes next to the stored greedy certificates, where there is one."""
    with Pool() as p: out = p.map(again, [r for f in files for r in map(json.loads, lines(f)) if 'runs' in r], chunksize=1)
    s = {m: dict(compared=sum(x[m]['greedy'] is not None for x in out), plan=str(sum(F(x[m]['plan']) for x in out if x[m]['greedy'])), greedy=str(sum(F(x[m]['greedy']) for x in out if x[m]['greedy'])), probes=sum(x[m]['probes'] for x in out), wider=[x['label'] for x in out if x[m]['greedy'] and F(x[m]['plan']) > F(x[m]['greedy'])], confirmed=sum(x[m]['status'] == 'CONFIRMED' for x in out)) for m in ('full', 'small', 'tiny')}
    return dict(schema=REVISIT, release='HOLD', code_sha256=code(), files=[dict(file=f.name, sha256=sha(f.read_bytes())) for f in files], claims=len(out), total=s, rows=out)


def registration(exploration):
    d = plain(design('heldout'))
    return dict(schema=REGISTRATION, release='HOLD', status='REGISTERED_BEFORE_HELDOUT_RUNS', written_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), design=d, design_sha256=sha(canonical(d)), code_sha256=code(),
                known=[dict(file=Path(p).name, sha256=sha(Path(p).read_bytes())) for p in exploration], hypotheses=list(HYPOTHESES), descriptive=list(DESCRIPTIVE),
                rules=['No held-out claim was run through any search before this file was pushed.', 'Every row is reported; none is repeated.', 'A deviation is recorded in a later file, never by editing this one.'])


def registered(path):
    r = json.loads(Path(path).read_text()); d = plain(design('heldout'))
    need(r.get('schema') == REGISTRATION and r.get('design') == d and r.get('design_sha256') == sha(canonical(d)), 'STUDY_REGISTRATION_DESIGN'); need(r.get('code_sha256') == code(), 'STUDY_REGISTRATION_CODE')
    return sha(Path(path).read_bytes())


def load_rows(files):
    """(headers, rows). Every header must name the running code. A torn last line is an error, not a row."""
    heads = []; rows = []
    for f in files:
        need(f.read_bytes().endswith(b'\n'), 'STUDY_TORN_FILE'); x = [json.loads(v) for v in f.read_text().splitlines()]
        h = [v for v in x if v.get('schema') == HEADER]; need(x[0].get('schema') == HEADER and all(v.get('code_sha256') == code() for v in h), 'STUDY_HEADER'); heads += h; rows += [v for v in x if v.get('schema') != HEADER]
    return heads, rows


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--part', required=True, choices=('revisit', 'preregister', 'heldout', 'evaluate')); p.add_argument('--out', required=True, type=Path)
    p.add_argument('--registration', type=Path); p.add_argument('--shard', default='1/1'); p.add_argument('--rows', nargs='*', type=Path, default=[]); p.add_argument('--of', choices=('exploration', 'round1', 'round2', 'heldout'), default='heldout')
    a = p.parse_args(argv); i, k = map(int, a.shard.split('/')); need(1 <= i <= k, 'STUDY_SHARD')
    if a.part == 'preregister': need(a.rows, 'STUDY_KNOWN'); body = registration(a.rows)
    elif a.part == 'revisit': need(a.rows, 'STUDY_ROWS'); body = revisit(a.rows)
    elif a.part == 'evaluate':
        need(a.rows, 'STUDY_ROWS'); heads, rows = load_rows(a.rows); body = evaluate(rows, a.of); body['headers'] = heads
        body['files'] = [dict(file=f.name, sha256=sha(f.read_bytes())) for f in a.rows]; body['code_sha256'] = code()
    else:
        head = dict(schema=HEADER, part=a.part, shard=a.shard, started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), code_sha256=code(), registration_sha256=None,
                    host=dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(), cpus=os.cpu_count()))
        need(a.registration is not None, 'STUDY_REGISTRATION'); head['registration_sha256'] = registered(a.registration)
        with a.out.open('xb') as f:
            T.write(f, head)
            for x in plan(a.part)[i - 1::k]:
                row = measure(x); T.write(f, row)
                print(row['label'], *(f"{m}={v['certificate']['interval']}" if v['status'] == 'VERIFIED' else f"{m}={v['reason'][:120]}" for m, v in row['runs'].items()), 'bound', row['bound'].get('bound', {}).get('lower', row['bound'].get('reason')), flush=True)
        return
    with a.out.open('x') as f: f.write(json.dumps(body, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__': main()
