"""A17g2k review: how much could another choice have brought? A proof after the runs, without a condition.

    python a17g2k_review.py --source CLAIM CERT --candidate CLAIM... --run CLAIM CERT --out REVIEW       make and check
    python a17g2k_review.py --source CLAIM CERT --candidate CLAIM... --run CLAIM CERT --check REVIEW     check one made elsewhere

CG-F102. R(b) is the open area that the runs of a batch b remove over all candidates, inclusion between the
claims used. For fixed results it is a coverage function, so for every set A of runs that were made

    R(b) <= R(A) + sum over s in b but not in A of R(s | A),     R(s | A) = R(A and s) - R(A).

R(A), and R(s | A) for a run that was made, are known. For a candidate that was not run, R(s | A) is at most the best
partition of s in which every box that is not proven to be undecidable counts as decided, weighed by the area it
would newly settle (as CG-F98). The least such sum over all A, and the largest over all b of the same size, bounds
what ANY batch could have brought, with any search and any sharper test, as long as its certificates are sound
and keep domain, depth and number of leaves of the claims.

No forecast enters. The file lists points only; `check` decides their sides with the arithmetic of the independent
checker (a14_checker). A bad choice of points makes the bound weaker, never wrong.
"""
from pathlib import Path
import argparse, itertools, sys
import a14_checker as I
import a17g2_coverage as C
import a17g2h_run as R
import a17g2j_bound as B
import a17g2j_plan as L
import a17g2k_advice as D
import a17g2k_forecast as K
import a17g_adaptive as G
import a9_partition as V
from cg_contract import F, Invalid, MAX_CERT, MAX_INPUT, canonical, integer, keys, load, need, parse, read, sha

SCHEMA = 'cg-a17g2k-review-v1'; FINE = 2
FIELDS = 'schema release sources candidates runs size scale points gained most digest'


def state(inst, real, batch):
    """The instance after the runs of a batch. Raises TRANSFER_CONTRADICTION if they contradict what is known."""
    a, b = list(inst['inside']), list(inst['outside'])
    for s in batch: a[s] |= real[s][0]; b[s] |= real[s][1]
    return C.instance(inst['ids'], inst['rel'], a, b, inst['full'], inst['unit'], inst['sampled'])


def open_tiles(inst): return sum(C.unknown(inst, t).bit_count() for t in range(len(inst['ids'])))


def table(rows):
    """Sum over any rectangle of tiles in four steps."""
    p = [[0] * (len(rows) + 1)]
    for r in rows: p.append([0]); [p[-1].append(p[-1][-1] + p[-2][x + 1] - p[-2][x] + v) for x, v in enumerate(r)]
    return lambda x0, x1, y0, y1: p[y1][x1] - p[y0][x1] - p[y1][x0] + p[y0][x0]


def touched(points, depth, scale):
    """Every closed box with at most `depth` cuts that holds one of the points."""
    out = set(); side = lambda v, a: [w for w in ({v >> (scale - a)} | {(v - 1) >> (scale - a)}) if 0 <= w < 1 << a and w << (scale - a) <= v <= (w + 1) << (scale - a)]
    for x, y in points: out.update((a, i, b, j) for a in range(depth + 1) for b in range(depth + 1 - a) for i in side(x, a) for j in side(y, b))
    return out


def ceiling(q, n, now, true, s, never_in, never_out):
    """At most this many open tiles, over all candidates, can a sound partition of candidate s settle in the state `now`.
    `true` is the state after all runs: a box with a tile proven to be on one side cannot be on the other."""
    m = len(now['ids']); rel = now['rel']; grid = lambda x: [list(x.to_bytes(n * n, 'little')[y * n:(y + 1) * n]) for y in range(n)]; u = [grid(C.unknown(now, t)) for t in range(m)]
    new = [table([[sum(u[t][y][x] for t in range(m) if (rel[s][t] if side else rel[t][s])) for x in range(n)] for y in range(n)]) for side in (True, False)]; has_in, has_out = (table(grid(true[k][s])) for k in ('inside', 'outside')); best = {}
    for k in L.every(q.depth):
        a, i, b, j = k; w, h = n >> a, n >> b; r = i * w, (i + 1) * w, j * h, (j + 1) * h; d = q.depth - a - b
        row = [max(0 if k in never_in or has_out(*r) else new[0](*r), 0 if k in never_out or has_in(*r) else new[1](*r))] * min(q.budget, 1 << d)          # row[c]: with at most c + 1 leaves
        for axis in (0, 1) if d else ():
            l, z = (best[c] for c in L.children(k, axis))
            for c in range(1, len(row)): row[c] = max(row[c], row[c - 1], max(l[min(e, len(l) - 1)] + z[min(c - 1 - e, len(z) - 1)] for e in range(c)))
        best[k] = row
    return best[L.ROOT][-1]


def verified(o, c): need(V.verify(o, c)['interval'] == I.verify(o, c)['interval'], 'RUN_INTERVALS'); return c


def prepare(sources, candidates, runs):
    inst, n = D.instance(sources, candidates); at = {x: i for i, x in enumerate(inst['ids'])}; real = {}; can = C.eligible(inst); need(type(runs) is list and runs, 'RUN_COUNT')
    for o, c in runs: s = at.get(sha(canonical(o))); need(s in can and s not in real, 'RUN_NOT_A_CANDIDATE'); real[s] = K.masks(K.decided(verified(o, c)), n)
    return inst, n, real, can


def most(qs, inst, n, real, can, size, points, scale):
    """(gained, most) in tiles: by the runs that were made, and at most by any `size` candidates."""
    m = len(qs); rel = inst['rel']; true = state(inst, real, real); start = open_tiles(inst); sets = [A for r in range(len(real) + 1) for A in itertools.combinations(sorted(real), r)]; now = {A: state(inst, real, A) for A in sets}; got = {A: start - open_tiles(now[A]) for A in sets}
    held = [[touched({tuple(p) for j in range(m) if (rel[j][s] if side == 0 else rel[s][j]) for p in points[j][side]}, qs[s].depth, scale) for side in (0, 1)] for s in range(m)]      # inside for a subset is inside; outside for a superset is outside
    more = {(s, A): got[tuple(sorted({*A, s}))] - got[A] if s in real else ceiling(qs[s], n, now[A], true, s, held[s][1], held[s][0]) for s in can for A in sets}
    return got[sets[-1]], max(min(got[A] + sum(more[s, A] for s in b if s not in A) for A in sets) for b in itertools.combinations(can, min(size, len(can))))


def value(sources, candidates, runs, size, points, scale):
    inst, n, real, can = prepare(sources, candidates, runs); integer(size, 1, C.MAX_CANDIDATES); g, t = most([parse(o) for o in candidates], inst, n, real, can, size, points, scale)
    z = dict(schema=SCHEMA, release='HOLD', sources=[c['digest'] for _, c in sources], candidates=inst['ids'], runs=[dict(claim_sha256=sha(canonical(o)), certificate_digest=c['digest']) for o, c in runs], size=size, scale=scale, points=points, gained=str(g * inst['unit']), most=str(t * inst['unit']))
    return dict(z, digest=sha(b'CG-A17G2K-REVIEW-V1\0' + canonical(z)))


def review(sources, candidates, runs, size=None, fine=FINE):
    integer(fine, 0, 6); qs = [parse(o) for o in candidates]; scale = max(q.depth for q in qs) + 1 + fine; prepare(sources, candidates, runs)
    points = [[sorted([x << (scale - q.depth - 1 - fine) for x in p] for p in side) for side in B.witnesses(q, fine)] for q in qs]; return value(sources, candidates, runs, size or len(runs), points, scale)


def check(sources, candidates, runs, z):
    """Receipt, or cg_contract.Invalid. Trusts no number of the file: sides, gains and bound are computed again."""
    keys(z, FIELDS); need(z['schema'] == SCHEMA and z['release'] == 'HOLD', 'REVIEW_PROFILE'); qs = [parse(o) for o in candidates]; scale = integer(z['scale'], max(q.depth for q in qs), 16); need(type(z['points']) is list and len(z['points']) == len(qs), 'REVIEW_POINTS'); total = 0
    for q, sides in zip(qs, z['points']):
        x0, x1, y0, y1 = q.domain; need(type(sides) is list and len(sides) == 2, 'REVIEW_POINTS')
        for out, ps in enumerate(sides):
            need(type(ps) is list and len(ps) <= B.MAX_POINTS, 'REVIEW_POINTS')
            for p in ps: need(type(p) is list and len(p) == 2, 'REVIEW_POINT'); [integer(v, 0, 1 << scale) for v in p]
            need(all(x < y for x, y in zip(ps, ps[1:])), 'REVIEW_ORDER')                       # no point twice
            for p in ps:
                s, t = (F(v, 1 << scale) for v in p); total += 1
                need(I.positive(I.gram(q, (x0 + (x1 - x0) * s, y0 + (y1 - y0) * t), F(0))) == bool(out), 'REVIEW_SIDE')
    again = value(sources, candidates, runs, z['size'], z['points'], scale); need(canonical(again) == canonical(z), 'REVIEW_REPLAY'); g, t = F(z['gained']), F(z['most'])
    return dict(schema='cg-a17g2k-review-receipt-v1', math='PASS_SCOPED', scope='EVERY_BATCH_OF_THIS_SIZE_WITH_ANY_SOUND_PARTITIONS_OF_THE_CLAIMS', review_digest=z['digest'], points=total, size=z['size'], gained=str(g), most=str(t), loss_at_most=str(max(t - g, F(0))), proven_best=t <= g, formal='NOT_RUN', release='HOLD')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); pair = dict(nargs=2, type=Path, action='append', metavar=('CLAIM', 'CERTIFICATE'))
    p.add_argument('--source', default=[], **pair); p.add_argument('--run', required=True, **pair); p.add_argument('--candidate', nargs='+', type=Path, required=True); p.add_argument('--size', type=int, help='compare with batches of this size (default: number of runs)')
    g = p.add_mutually_exclusive_group(required=True); g.add_argument('--out', type=Path); g.add_argument('--check', type=Path); a = p.parse_args(argv)
    try:
        s, r = ([(load(read(x, MAX_INPUT)), load(read(y, MAX_CERT), MAX_CERT)) for x, y in v] for v in (a.source, a.run)); c = [load(read(x, MAX_INPUT)) for x in a.candidate]
        if a.out: need(not a.out.exists(), 'OUTPUT_EXISTS'); z = review(s, c, r, a.size); t = check(s, c, r, z); R.publish(a.out, canonical(z) + b'\n')
        else: z = load(read(a.check, MAX_CERT), MAX_CERT); need(a.size in (None, z.get('size') if type(z) is dict else None), 'REVIEW_SIZE'); t = check(s, c, r, z)
        print(canonical(t).decode()); return 0
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError) as e: print(canonical({'status': 'ERROR', 'reason': str(e)[:500], 'release': 'HOLD'}).decode(), file=sys.stderr); return 2


if __name__ == '__main__': sys.exit(main())
