"""A17g2j: how far is a partition certificate from the best one possible? A proof, not an estimate.

    python a17g2j_bound.py CLAIM CERTIFICATE --out BOUND        make a bound and check it
    python a17g2j_bound.py CLAIM CERTIFICATE --check BOUND      check a bound made elsewhere

CG-F98. If a closed box contains a point z with sigma_min(zI - A) <= eps and another with > eps, it is
neither inside nor outside, so every sound certificate has to leave it open, whatever test is used.
Give every other box away as decided. The best partition for that is a dynamic program over the boxes of
the claim, and its open area L is a lower bound for the width of EVERY sound partition of the claim (same
domain, depth and number of leaves). Width minus L is the most that any search and any sharper test could
still gain. L = width proves the certificate optimal.

The file lists the points only. `check` decides the side of each point with the arithmetic of the
independent checker (a14_checker, no floating point, nothing of the generator) and runs a program of its
own. Floating point chooses which points to try (a17g2j_plan); a bad choice makes the bound weaker, never
wrong. More points between the lattice of the search can only raise L (option --fine).
"""
from pathlib import Path
import argparse, sys
import a14_checker as I
import a17g2h_run as R
import a17g2j_plan as L
import cg_generate as G
from cg_contract import F, Invalid, MAX_CERT, MAX_INPUT, area, canonical, integer, keys, load, need, parse, read, sha

SCHEMA = 'cg-a17g2j-bound-v1'
MAX_POINTS = 4096
FINE = 3


class Points(L.Shadow):
    """Shadow on a lattice with 2^(D+1+fine) steps, and the exact side of a point on demand."""
    def __init__(self, q, fine):
        super().__init__(q); self.fine = fine; self.dx /= 1 << fine; self.dy /= 1 << fine; self.sides = {}

    def side(self, p):
        """Exactly: True outside, False inside or on the boundary."""
        if p not in self.sides: self.sides[p] = G.schur(G.gram(self.q, self.place(*p))) is None
        return self.sides[p]

    def grids(self, k):
        """The points of a box, first 3 x 3, then finer."""
        a, i, b, j = k; u, v = 1 << (self.D + 1 + self.fine - a), 1 << (self.D + 1 + self.fine - b); seen = set()
        for m in range(1, self.fine + 2):
            new = [((i << m) + s) * (u >> m) for s in range((1 << m) + 1)], [((j << m) + t) * (v >> m) for t in range((1 << m) + 1)]
            g = [(s, t) for s in new[0] for t in new[1] if (s, t) not in seen]; seen.update(g); yield g


def holds(D, k, p, scale):
    a, i, b, j = k; return i << (scale - a) <= p[0] <= (i + 1) << (scale - a) and j << (scale - b) <= p[1] <= (j + 1) << (scale - b)


def witnesses(q, fine=FINE):
    """(inside, outside): exactly decided points, few of them, so that every box seen to cross holds one of each."""
    w = Points(q, fine); found = {True: [], False: []}; scale = q.depth + 1 + fine; crossing = {}
    for k in L.every(q.depth):
        if any(crossing.get(c) for x in (0, 1) for c in L.children(k, x)): crossing[k] = True; continue
        have = {s for s in found if any(holds(q.depth, k, p, scale) for p in found[s])}; pick = {}
        for g in w.grids(k):
            for p in g:
                s = w.sign(*p) or 1 - 2 * (not w.side(p))                            # too close for floating point: ask exactly
                if (s > 0) not in have and (s > 0) not in pick and w.side(p) == (s > 0): pick[s > 0] = p
            if len(have) + len(pick) == 2: break
        crossing[k] = len(have) + len(pick) == 2
        if crossing[k]:
            for s, p in pick.items(): found[s].append(p)
    return found[False], found[True]


def least(q, crossing):
    """Smallest open area (units of domain / 2^D) if exactly the boxes with crossing(k) stay open. Small boxes first,
    best[k][n] = with at most n + 1 leaves; written apart from a17g2j_plan.Planner."""
    best = {}
    for k in L.every(q.depth):
        d = q.depth - k[0] - k[2]
        if not crossing(k): best[k] = [0]; continue
        row = [1 << d] * min(q.budget, 1 << d)
        for x in (0, 1):
            if not d: continue
            l, r = (best[c] for c in L.children(k, x))
            for n in range(1, len(row)):                                             # n + 1 leaves: i + 1 left, n - i right
                row[n] = min(row[n], min(l[min(i, len(l) - 1)] + r[min(n - 1 - i, len(r) - 1)] for i in range(n)))
        for n in range(1, len(row)): row[n] = min(row[n], row[n - 1])
        best[k] = row
    return best[L.ROOT][-1]


def bound(o, c, fine=FINE):
    q = parse(o); integer(fine, 0, 6); inside, outside = witnesses(q, fine); scale = q.depth + 1 + fine
    b = dict(schema=SCHEMA, claim_sha256=sha(canonical(o)), certificate_digest=c['digest'], scale=scale, inside=sorted(map(list, inside)), outside=sorted(map(list, outside)), release='HOLD')
    b['lower'] = str(lower(q, b)); b['digest'] = identity(b); return b


def identity(b): return sha(b'CG-A17G2J-BOUND\0' + canonical({k: v for k, v in b.items() if k != 'digest'}))


def lower(q, b):
    """The bound that follows from the points if their sides are right."""
    scale = b['scale']; open_ = lambda k: all(any(holds(q.depth, k, p, scale) for p in b[s]) for s in ('inside', 'outside'))
    return least(q, open_) * area(q.domain) / (1 << q.depth)


def check(o, c, b):
    """Receipt, or cg_contract.Invalid. Verifies the certificate too, with the independent checker."""
    q = parse(o); keys(b, 'schema claim_sha256 certificate_digest scale inside outside lower digest release'); need(b['schema'] == SCHEMA and b['release'] == 'HOLD', 'BOUND_PROFILE')
    v = I.verify(o, c, None); need(b['claim_sha256'] == v['claim_sha256'] and b['certificate_digest'] == c['digest'], 'BOUND_BINDING'); need(b['digest'] == identity(b), 'BOUND_DIGEST')
    scale = integer(b['scale'], q.depth, 16); x0, x1, y0, y1 = q.domain; n = 0
    for name, out in (('inside', False), ('outside', True)):
        need(type(b[name]) is list and len(b[name]) <= MAX_POINTS, 'BOUND_POINTS')
        for p in b[name]:
            need(type(p) is list and len(p) == 2, 'BOUND_POINT'); s, t = (integer(x, 0, 1 << scale) for x in p); z = x0 + (x1 - x0) * F(s, 1 << scale), y0 + (y1 - y0) * F(t, 1 << scale)
            need(I.positive(I.gram(q, z, F(0))) == out, 'BOUND_SIDE'); n += 1
    low = lower(q, b); need(b['lower'] == str(low), 'BOUND_VALUE'); lo, hi = map(F, c['interval']); width = hi - lo; need(low <= width, 'BOUND_ABOVE_WIDTH')
    return dict(schema='cg-a17g2j-bound-receipt-v1', math='PASS_SCOPED', scope='LOWER_BOUND_FOR_EVERY_SOUND_PARTITION_OF_THE_CLAIM', claim_sha256=b['claim_sha256'], certificate_digest=c['digest'], points=n,
                width=str(width), lower=str(low), gap=str(width - low), optimal=low == width, formal='NOT_RUN', release='HOLD')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('claim', type=Path); p.add_argument('certificate', type=Path); g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--out', type=Path); g.add_argument('--check', type=Path); p.add_argument('--fine', type=int, default=FINE); a = p.parse_args(argv)
    try:
        o = load(read(a.claim, MAX_INPUT)); c = load(read(a.certificate, MAX_CERT), MAX_CERT); b = load(read(a.check, MAX_CERT), MAX_CERT) if a.check else bound(o, c, a.fine); r = check(o, c, b)
        if a.out: R.publish(a.out, canonical(b))
        print(canonical(r).decode()); return 0
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError) as e:
        print(canonical({'status': 'ERROR', 'reason': str(e)[:500], 'release': 'HOLD'}).decode(), file=sys.stderr); return 2


if __name__ == '__main__': sys.exit(main())
