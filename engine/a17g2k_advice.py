"""A17g2k advice: which claims of a series to run next. Use this program, not the command line of a17g2k_forecast.

    python a17g2k_advice.py --source CLAIM CERT --candidate CLAIM... --batch K --work N --out ADVICE
    python a17g2k_advice.py --source CLAIM CERT --candidate CLAIM... --check ADVICE

Forecast and objective are those of the registered study (a17g2k_forecast, whose digest is registered and which therefore stays as
it was). An independent review found four weak places in its advice; they are corrected here (ADR-003):

  1. `check` took any set of cells as a forecast. Now the cells must be what ONE run with the stated limits could decide: at most
     `work` cells, and leaves of one partition within depth and budget of the claim.
  2. A forecast that contradicts a certificate of its own candidate still counted for the other candidates. Now it counts nowhere.
  3. Runs that are expected to bring nothing were advised to fill the batch. Now the smallest batch with the largest gain is taken.
  4. An epsilon that had been computed coarsely could never be advised again. Now it can, for a claim with more depth or more leaves.

None of the four changes a choice of the study (A17g2k_REVIEW.json). The advice starts nothing: authorization NONE.
"""
from pathlib import Path
import argparse, itertools, sys
import a17g2_coverage as C
import a17g2h_run as R
import a17g2j_plan as L
import a17g2k_forecast as K
import a17g_adaptive as G
from cg_contract import F, MAX_CERT, MAX_INPUT, canonical, integer, keys, load, need, parse, read, sha

SCHEMA = 'cg-a17g2k-advice-v2'


def instance(sources, candidates):
    """As a17g2k_forecast.instance, but a candidate counts as done only if a source has the same semantics and no less depth and leaves."""
    inst, n = K.instance(sources, candidates); qs = [parse(o) for o, _ in sources]; done = [any(G.semantic(s) == G.semantic(q) and s.depth >= q.depth and s.budget >= q.budget for s in qs) for q in map(parse, candidates)]
    return C.instance(inst['ids'], inst['rel'], inst['inside'], inst['outside'], inst['full'], inst['unit'], done), n


def believable(o, cells, work):
    """The cells could come from one run: disjoint, at most one per probe, and together leaves of one partition of the claim."""
    q = parse(o); depth = q.depth; keys(cells, ' '.join(K.TAGS))
    for t in K.TAGS: p = cells[t]; need(type(p) is list and all(type(x) is str and len(x) <= depth and set(x) <= set('0123') for x in p) and p == sorted(set(p)), 'ADVICE_FORECAST')
    paths = [p for t in K.TAGS for p in cells[t]]; need(len(paths) <= work, 'ADVICE_MORE_CELLS_THAN_PROBES'); K.masks(cells, 1 << depth)
    k = {L.key(p) for p in paths}; need(L.Planner(q, k.__contains__).plan()[0] == (1 << depth) - sum(1 << (depth - len(p)) for p in paths), 'ADVICE_NO_SUCH_PARTITION')


def usable(inst, out):
    """Forecasts without what a certificate has already refuted for the same candidate."""
    return [(a & ~inst['outside'][s], b & ~inst['inside'][s]) for s, (a, b) in enumerate(out)]


def choose(inst, n, forecasts, size):
    """(batch, gain): every batch with at most `size` runs; the largest gain, then the fewest runs, then the first by claim digests."""
    out = usable(inst, [K.masks(f, n) for f in forecasts]); e = sorted(C.eligible(inst), key=lambda i: inst['ids'][i]); value = lambda b: K.gain(inst, out, b)
    b = max((b for r in range(min(size, len(e)) + 1) for b in itertools.combinations(e, r)), key=value); return b, value(b)


def seal(sources, candidates, forecasts, size, work):
    integer(size, 1, C.MAX_CANDIDATES); integer(work, 1, 769); need(len(forecasts) == len(candidates), 'ADVICE_CANDIDATES'); inst, n = instance(sources, candidates)
    for o, f in zip(candidates, forecasts): believable(o, f, work)
    batch, value = choose(inst, n, forecasts, size)
    a = dict(schema=SCHEMA, release='HOLD', authorization='NONE', rule=K.RULE, assumptions=K.ASSUMPTIONS, sources=[dict(claim_sha256=sha(canonical(o)), certificate_digest=c['digest']) for o, c in sources],
             candidates=[dict(claim_sha256=i, epsilon=o['epsilon'], width=str(C.width(inst, k)), forecast=f) for k, (i, o, f) in enumerate(zip(inst['ids'], candidates, forecasts))],
             work=work, size=size, batch=[inst['ids'][i] for i in batch], width=str(sum((C.width(inst, i) for i in range(len(candidates))), F(0))), forecast_gain=str(value))
    return dict(a, digest=sha(b'CG-A17G2K-ADVICE-V2\0' + canonical(a)))


def advise(sources, candidates, size, work): return seal(sources, candidates, [K.forecast(o, work) for o in candidates], size, work)


def check(sources, candidates, a):
    """Repeats the choice from the stored forecasts, byte for byte. Says nothing about whether the forecasts come true."""
    keys(a, 'schema release authorization rule assumptions sources candidates work size batch width forecast_gain digest'); need(type(a['candidates']) is list and len(a['candidates']) == len(candidates), 'ADVICE_CANDIDATES')
    for c in a['candidates']: keys(c, 'claim_sha256 epsilon width forecast')
    need(canonical(seal(sources, candidates, [c['forecast'] for c in a['candidates']], a['size'], a['work'])) == canonical(a), 'ADVICE_REPLAY')
    return dict(schema='cg-a17g2k-advice-receipt-v2', choice='REPLAYED_FROM_STORED_FORECAST', forecast='POSSIBLE_NOT_PROVEN', authorization='NONE', advice_digest=a['digest'], batch=a['batch'], release='HOLD')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--source', nargs=2, type=Path, action='append', default=[], metavar=('CLAIM', 'CERTIFICATE')); p.add_argument('--candidate', nargs='+', type=Path, required=True); p.add_argument('--batch', type=int, default=1); p.add_argument('--work', type=int, default=33)
    g = p.add_mutually_exclusive_group(required=True); g.add_argument('--out', type=Path); g.add_argument('--check', type=Path); a = p.parse_args(argv)
    try:
        s = [(load(read(x, MAX_INPUT)), load(read(y, MAX_CERT), MAX_CERT)) for x, y in a.source]; c = [load(read(x, MAX_INPUT)) for x in a.candidate]
        if a.out: need(not a.out.exists(), 'OUTPUT_EXISTS'); z = advise(s, c, a.batch, a.work); R.publish(a.out, canonical(z) + b'\n')
        else: z = load(read(a.check, MAX_CERT), MAX_CERT); check(s, c, z)
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError) as e: print(str(e)[:500], file=sys.stderr); return 2
    names = {x['claim_sha256']: (str(f), x['epsilon']) for f, x in zip(a.candidate, z['candidates'])}
    for b in z['batch']: print(f'next: {names[b][0]}  epsilon {names[b][1]}')
    if not z['batch']: print('next: none, no run is expected to settle anything')
    print(f"open area over all candidates {z['width']}, forecast gain {z['forecast_gain']} (not proven)"); return 0


if __name__ == '__main__': sys.exit(main())
