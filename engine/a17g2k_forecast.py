"""A17g2k: which epsilon should be computed next? A choice by forecast. RELEASE HOLD, advice only.

    python a17g2k_forecast.py --source CLAIM CERTIFICATE ... --candidate CLAIM ... --batch K --work N --out ADVICE
    python a17g2k_forecast.py --source CLAIM CERTIFICATE ... --candidate CLAIM ... --check ADVICE

A certificate for one claim also decides cells of others: INSIDE cells hold for every claim whose set contains this one, OUTSIDE
cells for every claim whose set lies in this one (CG-F49). So the best next runs are those that decide the most area over ALL
candidates. The objective of A17g2 guessed that area from a prior that treats INSIDE and OUTSIDE alike, and was worse than the average batch in 22
of 60 cases with the real engine. Here it is not guessed: the planner of A17g2j says, before anything is proved, which cells a run
will decide (`forecast`), and the batch with the largest forecast gain is taken (CG-F100).

A wrong forecast costs gain, never soundness: nothing here decides a cell. The forecast comes from floating point, so it is stored
in the advice as data. `check` repeats the choice from the stored forecast in exact arithmetic, on every machine alike, and
verifies the source certificates. An advice authorizes nothing and starts nothing.
"""
from fractions import Fraction as F
from pathlib import Path
import argparse, itertools, sys
import a14_checker as I
import a17g2_coverage as C
import a17g2h_run as R
import a17g2j_plan as L
import a17g_adaptive as G
import a8_basis, a9_partition as V, poly_generate as PG
from cg_contract import Invalid, MAX_CERT, MAX_INPUT, area, canonical, integer, keys, load, need, parse, read, sha

SCHEMA = 'cg-a17g2k-advice-v1'; RULE = 'FORECAST_GAIN_OVER_ALL_CANDIDATES'
TAGS = ('INSIDE', 'OUTSIDE')
ASSUMPTIONS = ['THE_FORECAST_IS_FLOATING_POINT_AND_NOT_PROVEN', 'EVERY_RUN_IS_A_FRESH_A17G2J_SEARCH_WITH_THE_STATED_WORK', 'GAIN_COUNTS_AREA_OVER_ALL_CANDIDATES_WITH_EQUAL_WEIGHT']


def forecast(o, work):
    """{tag: [paths]}: the cells a planned search with this limit of probes is expected to decide. No cell is proved."""
    q = parse(o); integer(work, 1, 769); basis = a8_basis.propose(q); bank = list(reversed(PG.candidates(q, canonical(basis) if basis is not None else None)))
    shadow = L.Shadow(q, bank); hope = lambda k: shadow.tag(k) in TAGS; leaves = L.Planner(q, hope).plan()[1]
    probes = sorted((k for _, k in leaves if hope(k)), key=lambda k: k[0] + k[2])       # the order of a17g2j_search
    if len(probes) > work: done = set(probes[:work]); leaves = L.Planner(q, done.__contains__).plan()[1]; hope = done.__contains__
    return {t: sorted(p for p, k in leaves if hope(k) and shadow.tag(k) == t) for t in TAGS}


def masks(cells, n):
    """(inside, outside) as bits of the common n x n grid, one byte per tile, as in a17g2_coverage. The cells must not overlap."""
    out = []; seen = 0
    for t in TAGS:
        m = 0
        for p in cells[t]:
            a, i, b, j = L.key(p); w, h = n >> a, n >> b; need(w > 0 and h > 0, 'FORECAST_DEPTH'); row = int.from_bytes(b'\1' * w, 'little') << 8 * i * w
            for y in range(j * h, (j + 1) * h): r = row << 8 * n * y; need(not seen & r, 'FORECAST_OVERLAP'); seen |= r; m |= r
        out.append(m)
    return tuple(out)


def decided(c): return {t: [x['path'] for x in c['leaves'] if x['proof']['tag'] == t] for t in TAGS}


def instance(sources, candidates):
    """The state before the choice, as an instance of a17g2_coverage. Sources are (claim, certificate), verified by both verifiers."""
    need(type(sources) is list and len(sources) <= C.MAX_CANDIDATES, 'SOURCE_COUNT'); need(type(candidates) is list and 1 <= len(candidates) <= C.MAX_CANDIDATES, 'CANDIDATE_COUNT')
    qs = [parse(o) for o, _ in sources]; cq = [parse(o) for o in candidates]; need(all(q.domain == cq[0].domain for q in qs + cq), 'COMMON_DOMAIN_REQUIRED'); need(len({G.semantic(q) for q in cq}) == len(cq), 'DUPLICATE_SEMANTIC_CANDIDATE')
    for o, c in sources: need(V.verify(o, c)['interval'] == I.verify(o, c)['interval'], 'SOURCE_INTERVALS')
    n = 1 << max(q.depth for q in qs + cq); full = int.from_bytes(b'\1' * (n * n), 'little'); raw = [masks(decided(c), n) for _, c in sources]; inside, outside = [], []
    for q in cq:
        x = y = 0
        for s, (a, b) in zip(qs, raw):
            if G.inclusion(s, q): x |= a
            if G.inclusion(q, s): y |= b
        inside.append(x); outside.append(y)
    done = {G.semantic(q) for q in qs}
    return C.instance([sha(canonical(o)) for o in candidates], [[G.inclusion(a, b) for b in cq] for a in cq], inside, outside, full, area(cq[0].domain) / (n * n), [G.semantic(q) in done for q in cq]), n


def gain(inst, outcomes, batch):
    """a17g2_coverage.realized for forecasts. A certificate is never wrong, a forecast may be: what is known already wins, and a tile
    that two forecasts put on different sides stays open."""
    m = len(inst['ids']); rel = inst['rel']; total = 0
    for t in range(m):
        x = y = 0; u = C.unknown(inst, t)
        for s in batch: x |= outcomes[s][0] if rel[s][t] else 0; y |= outcomes[s][1] if rel[t][s] else 0
        total += (u & (x ^ y)).bit_count()
    return total * inst['unit']


def best(inst, size, value):
    """The batch of at most `size` eligible candidates with the largest value; the first by claim digests among equals."""
    e = sorted(C.eligible(inst), key=lambda i: inst['ids'][i]); return max(itertools.combinations(e, min(size, len(e))), key=value)


def choose(inst, n, forecasts, size):
    """(batch, gain) by the forecasts alone."""
    out = [masks(f, n) for f in forecasts]; b = best(inst, size, lambda c: gain(inst, out, c)); return b, gain(inst, out, b)


# ---- the advice -----------------------------------------------------------------------------

def seal(sources, candidates, forecasts, size, work):
    integer(size, 1, C.MAX_CANDIDATES); integer(work, 1, 769); inst, n = instance(sources, candidates); batch, value = choose(inst, n, forecasts, size); width = sum((C.width(inst, i) for i in range(len(candidates))), F(0))
    a = dict(schema=SCHEMA, release='HOLD', authorization='NONE', rule=RULE, assumptions=ASSUMPTIONS, sources=[dict(claim_sha256=sha(canonical(o)), certificate_digest=c['digest']) for o, c in sources],
             candidates=[dict(claim_sha256=i, epsilon=o['epsilon'], width=str(C.width(inst, k)), forecast=f) for k, (i, o, f) in enumerate(zip(inst['ids'], candidates, forecasts))],
             work=work, size=size, batch=[inst['ids'][i] for i in batch], width=str(width), forecast_gain=str(value))
    return dict(a, digest=sha(b'CG-A17G2K-ADVICE-V1\0' + canonical(a)))


def advise(sources, candidates, size, work): return seal(sources, candidates, [forecast(o, work) for o in candidates], size, work)


def check(sources, candidates, a):
    """Repeats the choice from the stored forecasts, byte for byte. Says nothing about whether the forecasts come true."""
    keys(a, 'schema release authorization rule assumptions sources candidates work size batch width forecast_gain digest'); need(type(a['candidates']) is list and len(a['candidates']) == len(candidates), 'ADVICE_CANDIDATES'); f = []
    for c, o in zip(a['candidates'], candidates):
        keys(c, 'claim_sha256 epsilon width forecast'); keys(c['forecast'], ' '.join(TAGS)); depth = parse(o).depth
        for t in TAGS: p = c['forecast'][t]; need(type(p) is list and all(type(x) is str and len(x) <= depth and set(x) <= set('0123') for x in p) and p == sorted(set(p)), 'ADVICE_FORECAST')
        f.append(c['forecast'])
    need(canonical(seal(sources, candidates, f, a['size'], a['work'])) == canonical(a), 'ADVICE_REPLAY')
    return dict(schema='cg-a17g2k-advice-receipt-v1', choice='REPLAYED_FROM_STORED_FORECAST', forecast='NOT_PROVEN', authorization='NONE', advice_digest=a['digest'], batch=a['batch'], release='HOLD')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--source', nargs=2, type=Path, action='append', default=[], metavar=('CLAIM', 'CERTIFICATE')); p.add_argument('--candidate', nargs='+', type=Path, required=True); p.add_argument('--batch', type=int, default=1); p.add_argument('--work', type=int, default=33)
    g = p.add_mutually_exclusive_group(required=True); g.add_argument('--out', type=Path); g.add_argument('--check', type=Path); a = p.parse_args(argv)
    try:
        s = [(load(read(x, MAX_INPUT)), load(read(y, MAX_CERT), MAX_CERT)) for x, y in a.source]; c = [load(read(x, MAX_INPUT)) for x in a.candidate]
        if a.out: need(not a.out.exists(), 'OUTPUT_EXISTS'); z = advise(s, c, a.batch, a.work); check(s, c, z); R.publish(a.out, canonical(z) + b'\n')
        else: z = load(read(a.check, MAX_CERT), MAX_CERT); check(s, c, z)
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError) as e: print(str(e)[:500], file=sys.stderr); return 2
    names = {x['claim_sha256']: (str(f), x['epsilon']) for f, x in zip(a.candidate, z['candidates'])}
    for b in z['batch']: print(f'next: {names[b][0]}  epsilon {names[b][1]}')
    print(f"open area over all candidates {z['width']}, forecast gain {z['forecast_gain']} (not proven)"); return 0


if __name__ == '__main__': sys.exit(main())
