"""A17g4 range: the delivered job profile against the planned one on random claims over all allowed inputs.

The families of a17g4_study are matrices of a kind that somebody would look at. A job accepts more: every rational of 48 characters, eps = 0, any
domain. Random claims of that kind found what three rounds with families had not: numbers beyond the range of floating point, and small domains
beside large entries. Here 400 of them that nobody has seen, through the commands a user runs, one epoch of 33 probes in each profile.

Twice: with the search of round 4 (part `first`, files A17g4_RANGE*.*) and with the corrected one of round 5 (part `heldout`, files *_2).

  --part explore       other random claims, to try the program. Not evidence.
  --part preregister   design, hypotheses, power and code digests. Pushed before the first held-out run.
  --part heldout       refuses to start unless design and code equal the registration.
  --part evaluate      verifies every certificate again with both verifiers and applies the rules.
"""
from math import comb
from pathlib import Path
import argparse, json, random, time
import a17g4_study as Y
from cg_contract import F, Invalid, area, canonical, need, parse, sha

ROOT = Path(__file__).resolve().parent
REGISTRATION = 'cg-a17g4-range-preregistration-v1'; HEADER = 'cg-a17g4-range-header-v1'; ROW = 'cg-a17g4-range-row-v1'; EVALUATION = 'cg-a17g4-range-evaluation-v1'
MODES = ('delivered', 'planned'); PARTS = dict(explore=(20271111, 80, 'explore'), first=(20280101, 400, 'heldout'), heldout=(20280707, 400, 'second')); KINDS = ('free', 'triangular', 'graded', 'shifted', 'uniform'); WIDER = 4
HYPOTHESES = (
    dict(id='R1', name='nothing lost', statement='The planned profile completes every claim that the delivered profile completes with the same reservation.', falsified_if='one claim that it does not'),
    dict(id='R2', name='soundness', statement='No verifier rejects a certificate, no plan fails for another reason than a limit of the job, and no cell certified INSIDE by one profile shares area with a cell certified OUTSIDE by the other.', falsified_if='one rejection, one other reason or one such pair'),
    dict(id='R3', name='hardly ever wider', statement=f'On at most {WIDER} claims is the interval of the planned profile wider than that of the delivered profile.', falsified_if=f'{WIDER + 1} claims or more'),
)


def claim(g):
    """One random claim, or None if a number is too long for the contract. Only g.random() is used: the same claims with every version of Python."""
    pick = lambda *x: x[int(g.random() * len(x))]; whole = lambda a, b: a + int(g.random() * (b - a + 1)); ten = lambda k: F(10) ** k
    n = pick(2, 2, 3, 3, 4, 4, 5, 6, 8); span = pick(1, 4, 12, 22, 44); kind = pick(*KINDS); e = [whole(-span // 2, span // 2) for _ in range(n)]; u = whole(-span, span)

    def number(span, zero): return F(0) if g.random() < zero else pick(-1, 1) * whole(1, 99) * ten(whole(-span, span) - 1)

    def entry(i, j):
        if kind == 'triangular' and j < i: return F(0), F(0)
        if kind in ('free', 'triangular'): return number(span, .3), number(span, .7)
        f = ten(e[i] - e[j] if kind == 'graded' else u if kind == 'uniform' or i == j else 0); return number(0, .3) * f, number(0, .7) * f
    a = [[entry(i, j) for j in range(n)] for i in range(n)]; s = ten(pick(u, 0, whole(-span, span))); i = whole(0, n - 1); c = a[i][i] if g.random() < .7 else (F(0), F(0)); r = s * pick(1, 3, 10)
    eps = pick(F(0), s / 2, s / ten(whole(0, 9)), s * 3); box = (c[0] - r, c[0] + r * pick(1, 2), c[1] - r, c[1] + r)
    o = dict(schema='cg-a3-claim-v1', matrix=[[[str(x), str(y)] for x, y in row] for row in a], epsilon=str(eps), domain=[str(x) for x in box], depth=pick(4, 6, 6), budget=64, target_unknown='1/3')
    try: parse(o)
    except Invalid: return None
    return dict(kind=kind, n=n, span=span, claim=o)


def plan(part):
    seed, count, name = PARTS[part]; g = random.Random(seed); out = []
    while len(out) < count:
        x = claim(g)
        if x is not None: out.append(dict(x, label=f"{name}-{len(out):03}-{x['kind']}{x['n']}-{x['span']}"))
    return out


def design(part): return dict(modes={m: Y.MODES[m] for m in MODES}, plan=[dict(label=x['label'], claim_sha256=sha(canonical(x['claim']))) for x in plan(part)])
def code(): return dict(Y.code(), **{Path(__file__).name: sha(Path(__file__).read_bytes())})
def measure(x): return dict(x, schema=ROW, runs={m: Y.attempt(x['claim'], m) for m in MODES})


def inspect(row):
    """Facts of one row, from certificates verified here."""
    o = row['claim']; q = parse(o); out = dict(label=row['label'], runs={}, rejected=[]); cells = {}
    for m in MODES:
        r = row['runs'][m]; f = out['runs'][m] = dict(read=False, status=r['status'], calls=r.get('calls'), cpu_us=r.get('cpu_us'), probes=r.get('probes'))
        if r['status'] != 'COMPLETE':
            f['reason'] = r['reason'] + ' ' + r['diagnosis']
            if not Y.limit(r['diagnosis']): out['rejected'].append(m)
            continue
        c = r['certificate']
        try: need(Y.V.verify(o, c)['interval'] == Y.I.verify(o, c)['interval'] == c['interval'], 'STUDY_INTERVALS')
        except (Invalid, KeyError, TypeError) as e: out['rejected'].append(m); f['reason'] = 'EVALUATION:' + str(e)[:200]; continue
        lo, hi = map(F, c['interval']); cells[m] = Y.T.cells(q, c); f.update(read=True, interval=c['interval'], share=round(float((hi - lo) / area(q.domain)), 6), width=str(hi - lo))
    out['conflicts'] = sum(Y.T.meets(b, d) for m in cells for k in cells for b, t in cells[m] if t == 'INSIDE' for d, s in cells[k] if s == 'OUTSIDE'); return out


def judge(facts, planned):
    rows = [facts.get(k) for k in planned]; full = bool(rows) and all(x is not None for x in rows); rows = [x for x in rows if x is not None]; read = lambda x, m: x['runs'][m]['read']
    lost = [x['label'] for x in rows if read(x, 'delivered') and not read(x, 'planned')]; bad = [x['label'] for x in rows if x['rejected'] or x['conflicts']]
    both = [x for x in rows if read(x, 'delivered') and read(x, 'planned')]; w = lambda x, m: F(x['runs'][m]['width']); wider = [x['label'] for x in both if w(x, 'planned') > w(x, 'delivered')]
    verdict = lambda wrong: 'FALSIFIED' if wrong else 'NOT_FALSIFIED' if full else 'INCONCLUSIVE'
    return dict(hypotheses=dict(R1=verdict(lost), R2=verdict(bad), R3=verdict(len(wider) > WIDER)), lost=lost, bad=bad, wider=wider, both=len(both), narrower=sum(w(x, 'planned') < w(x, 'delivered') for x in both),
                saved=[x['label'] for x in rows if read(x, 'planned') and not read(x, 'delivered')], neither=[x['label'] for x in rows if not read(x, 'planned') and not read(x, 'delivered')])


def evaluate(rows, part):
    want = {x['label']: plain(x) for x in plan(part)}; names = [r.get('label') for r in rows]; good = lambda r: names.count(r.get('label')) == 1 and r.get('schema') == ROW and {k: r.get(k) for k in ('kind', 'n', 'span', 'claim', 'label')} == want.get(r.get('label'))
    facts = {r['label']: inspect(r) for r in rows if good(r)}
    return dict(schema=EVALUATION, part=part, release='HOLD', planned=len(want), rows=len(rows), counted=len(facts), outside=[r.get('label') for r in rows if not good(r)], missing=[k for k in want if k not in facts], **judge(facts, list(want)), facts=[facts[k] for k in want if k in facts])


def plain(x): return json.loads(json.dumps(x))


def power():
    """How often each rule passes, for claims that fail independently at a given rate."""
    n = PARTS['heldout'][1]; at_most = lambda k, p: round(sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1)), 4)
    return dict(R1_R2=dict(rate_excluded=.0075, pass_at_that_rate=at_most(0, .0075), rate_that_matters_little=.0005, pass_at_small_rate=at_most(0, .0005)),
                R3=dict(rate_excluded=.025, pass_at_that_rate=at_most(WIDER, .025), rate_that_matters_little=.005, pass_at_small_rate=at_most(WIDER, .005)))


def registration():
    d = plain(design('heldout')); seen = {sha(canonical(x['claim'])) for p in ('explore', 'first') for x in plan(p)}; need(len({x['claim_sha256'] for x in d['plan']} - seen - Y.known_claims()) == len(d['plan']), 'STUDY_CLAIM_KNOWN')
    return dict(schema=REGISTRATION, release='HOLD', status='REGISTERED_BEFORE_HELDOUT_RUNS', written_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), design=d, design_sha256=sha(canonical(d)), code_sha256=code(), hypotheses=list(HYPOTHESES), power=power(),
                rules=['No claim of this design was run through any search before this file was pushed.', 'Every row is reported; none is repeated.', 'The consequence is the one of A17g4_PREREGISTRATION_5.json.', 'A deviation is recorded in a later file, never by editing this one.'])


def registered(path):
    r = json.loads(Path(path).read_text()); d = plain(design('heldout')); need(r.get('schema') == REGISTRATION and r.get('design') == d and r.get('design_sha256') == sha(canonical(d)), 'STUDY_REGISTRATION_DESIGN')
    need(r.get('code_sha256') == code(), 'STUDY_REGISTRATION_CODE'); return sha(Path(path).read_bytes())


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--part', required=True, choices=('explore', 'preregister', 'heldout', 'evaluate')); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--registration', type=Path); p.add_argument('--shard', default='1/1'); p.add_argument('--rows', type=Path, nargs='*'); p.add_argument('--of', choices=tuple(PARTS), default='heldout'); a = p.parse_args(argv)
    i, k = map(int, a.shard.split('/')); need(1 <= i <= k, 'STUDY_SHARD')
    if a.part in ('explore', 'heldout'):
        head = dict(schema=HEADER, part=a.part, shard=a.shard, started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), code_sha256=code(), registration_sha256=None)
        if a.part == 'heldout': need(a.registration is not None, 'STUDY_REGISTRATION'); head['registration_sha256'] = registered(a.registration)
        with a.out.open('xb') as f:
            Y.T.write(f, head)
            for x in plan(a.part)[i - 1::k]: row = measure(x); Y.T.write(f, row); print(row['label'], *(f"{m}={v['status']}" for m, v in row['runs'].items()), flush=True)
        return
    if a.part == 'preregister': body = registration()
    else:
        need(a.rows, 'STUDY_ROWS'); x = [json.loads(v) for f in a.rows for v in Y.O.lines(f)]; heads = [v for v in x if v.get('schema') == HEADER]; need(heads and all(h['code_sha256'] == code() for h in heads), 'STUDY_HEADER')
        body = dict(evaluate([v for v in x if v.get('schema') != HEADER], a.of), headers=heads, files=[dict(file=f.name, sha256=sha(f.read_bytes())) for f in a.rows], code_sha256=code())
    with a.out.open('x') as f: f.write(json.dumps(body, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__': main()
