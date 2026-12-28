"""A17g2j: a floating-point shadow of the classifier and the best partition for it.

The dyadic boxes of a claim with total depth D are few (at most 769 for D = 6), and the best partition for a
FIXED classification of them is a dynamic program. What is expensive is the exact classification. This
module makes the plan without it:

  Shadow   guesses from floating-point values which boxes the exact classifier can decide. It looks for
           reasons why NO certificate is possible: points on both sides of the boundary (CG-F98), the
           image of the OUTSIDE tests, the obstruction CG-F92 for a constant vector at the
           centre, and for each vector of the bank a point where it fails. What is left counts as decided.
  Planner  the partition with the smallest open area among all partitions of the claim (depth, number of
           leaves), and among these one with the fewest leaves.

Nothing here certifies anything. a17g2j_search checks what it uses with the exact classifier, and a
wrong guess costs a probe or some width, never soundness.

A box is a key (a, i, b, j): the i-th of 2^a parts in x times the j-th of 2^b parts in y, a + b <= D.
The path to a box is not unique, the key is. Only +, -, *, / on floats: the same plan on every host.
"""
from cg_contract import canonical, need
import cg_generate as G, poly_cert as P

TIGHT = 1e-9                                                                         # relative margin of a floating-point sign
ORDER = ((1, 1), (0, 0), (2, 2), (0, 2), (2, 0), (1, 0), (0, 1), (1, 2), (2, 1))     # centre and corners first
ROOT = (0, 0, 0, 0)


def children(k, axis):
    a, i, b, j = k
    return ((a + 1, 2 * i, b, j), (a + 1, 2 * i + 1, b, j)) if axis == 0 else ((a, i, b + 1, 2 * j), (a, i, b + 1, 2 * j + 1))


def box(q, k):
    a, i, b, j = k; x0, x1, y0, y1 = q.domain; w, h = (x1 - x0) / (1 << a), (y1 - y0) / (1 << b)
    return x0 + i * w, x0 + (i + 1) * w, y0 + j * h, y0 + (j + 1) * h


def key(path):
    k = ROOT
    for x in path: axis, side = divmod(int(x), 2); k = children(k, axis)[side]
    return k


def every(depth):
    """All keys, small boxes first."""
    return [(a, i, d - a, j) for d in range(depth, -1, -1) for a in range(d + 1) for i in range(1 << a) for j in range(1 << (d - a))]


class Shadow:
    def __init__(self, q, bank=()):
        n = self.n = q.n; self.q = q; self.D = q.depth; self.points = {}; self.guess = {}; self.masks = {}; self.evaluations = 0
        self.ar = [[float(z[0]) for z in r] for r in q.a]; self.ai = [[float(z[1]) for z in r] for r in q.a]; self.e2 = float(q.eps * q.eps)
        g = G.base_gram(q.a); self.gr = [[float(z.r) for z in r] for r in g]; self.gi = [[float(z.i) for z in r] for r in g]; self.size = max(self.gr[i][i] for i in range(n))
        x0, x1, y0, y1 = q.domain; s = 2 << self.D; self.x0, self.y0, self.dx, self.dy = x0, y0, (x1 - x0) / s, (y1 - y0) / s; self.xs = {}; self.ys = {}
        off = [q.a[i][j] for i in range(n) for j in range(n) if i != j and q.a[i][j] != (0, 0)]
        self.closed = not off or n == 2 and len(off) == 1 and q.a[0][0] == q.a[1][1]   # DIAGONAL and JORDAN find every OUTSIDE box, with a few operations
        self.bank = [tuple([[(float(a), float(b)) for a, b in c] for c in p] for p in P._prepared(q, canonical(w))[:2]) for w in bank]

    def positive(self, x, y, shift):
        """Is (zI - A)*(zI - A) - shift I positive definite at z = x + iy? By the pivots, in floating point."""
        n, ar, ai, gr, gi = self.n, self.ar, self.ai, self.gr, self.gi; self.evaluations += 1; d = x * x + y * y - shift
        r = [[gr[i][j] - (x * ar[i][j] + y * ai[i][j]) - (x * ar[j][i] + y * ai[j][i]) for j in range(i + 1)] for i in range(n)]
        m = [[gi[i][j] - (x * ai[i][j] - y * ar[i][j]) + (x * ai[j][i] - y * ar[j][i]) for j in range(i + 1)] for i in range(n)]
        for i in range(n): r[i][i] += d
        for k in range(n):
            p = r[k][k]
            if not p > 0: return False
            for i in range(k + 1, n):
                u, w = r[i][k] / p, m[i][k] / p
                for j in range(k + 1, i + 1): s, t = r[j][k], m[j][k]; r[i][j] -= u * s + w * t; m[i][j] -= w * s - u * t
        return True

    def place(self, s, t):
        """The point (s, t) of the lattice with 2^(D+1) steps on each side, exactly."""
        return self.x0 + s * self.dx, self.y0 + t * self.dy

    def spot(self, s, t):
        if s not in self.xs: self.xs[s] = float(self.x0 + s * self.dx)
        if t not in self.ys: self.ys[t] = float(self.y0 + t * self.dy)
        return self.xs[s], self.ys[t]

    def sign(self, s, t):
        """+1 outside, -1 inside, 0 too close to say."""
        k = s, t
        if k not in self.points:
            x, y = self.spot(s, t); e = TIGHT * (self.e2 + x * x + y * y + self.size)
            self.points[k] = 1 if self.positive(x, y, self.e2 + e) else 0 if self.positive(x, y, self.e2 - e) else -1
        return self.points[k]

    def lattice(self, k):
        """The nine points of a box in ORDER: centre, corners, middles of the sides."""
        a, i, b, j = k; u, v = 1 << (self.D - a), 1 << (self.D - b)
        return [((2 * i + s) * u, (2 * j + t) * v) for s, t in ORDER]

    def outside(self, k):
        """Image of the two OUTSIDE tests of the classifier, AFFINE and BERNSTEIN22."""
        x0, x1, y0, y1 = b = box(self.q, k); s, t = (x1 - x0) ** 2 / 4, (y1 - y0) ** 2 / 4
        return (all(self.clear(x, y, s + t) for x in b[:2] for y in b[2:])
                or all(self.clear(x, y, (s if i == 1 else 0) + (t if j == 1 else 0)) for i, x in enumerate((x0, (x0 + x1) / 2, x1)) for j, y in enumerate((y0, (y0 + y1) / 2, y1))))

    def clear(self, x, y, shift):
        """(zI - A)*(zI - A) - (eps^2 + shift) I positive definite? Floating point, and exact arithmetic for a tie:
        there the answer is often a clear no, and hoping would cost one probe for every box that touches the boundary."""
        u, w, h = float(x), float(y), self.e2 + float(shift); e = TIGHT * (h + u * u + w * w + self.size)
        return self.positive(u, w, h - e) and (self.positive(u, w, h + e) or G.schur(G.gram(self.q, (x, y), shift)) is None)

    def vector(self, k):
        """Can a constant vector certify the box? No, if CG-F92 excludes it at the centre."""
        x0, x1, y0, y1 = map(float, box(self.q, k)); s, t = (x1 - x0) / 2, (y1 - y0) / 2
        return not self.positive((x0 + x1) / 2, (y0 + y1) / 2, self.e2 * (1 + TIGHT) - s * s - t * t)

    def works(self, s, t):
        """The vectors v(z) of the bank with |(zI - A)v(z)| <= eps |v(z)| at this point, as bits."""
        k = s, t
        if k not in self.masks:
            x, y = self.spot(s, t); m = 0
            for i, (v, r) in enumerate(self.bank):
                if square(r, x, y) <= self.e2 * square(v, x, y) * (1 + 1e-6): m |= 1 << i
            self.masks[k] = m
        return self.masks[k]

    def polynomial(self, k):
        """Can one vector of the bank certify the box? It has to work at every point of it."""
        m = (1 << len(self.bank)) - 1
        for s, t in self.lattice(k):
            m &= self.works(s, t)
            if not m: return False
        return True

    def tag(self, k):
        """INSIDE, OUTSIDE: a certificate is possible. CROSSING: both sides seen, no certificate exists.
        OPEN: one side only, but no certificate of the classifier looks possible."""
        if k not in self.guess:
            seen = set(); out = None
            for s, t in self.lattice(k):
                seen.add(self.sign(s, t))
                if 1 in seen and -1 in seen: out = 'CROSSING'; break
            if out is None:
                b = box(self.q, k); hit = (G.diag(self.q, b) or G.jordan(self.q, b)) if self.closed else None
                if hit: out = hit['tag']
                elif not self.closed and -1 not in seen and self.outside(k): out = 'OUTSIDE'
                else: out = 'INSIDE' if 1 not in seen and (self.vector(k) or self.polynomial(k)) else 'OPEN'
            self.guess[k] = out
        return self.guess[k]


def square(p, x, y):
    """|p(z)|^2 for a vector of polynomials (coefficients from low to high) at z = x + iy."""
    out = 0.0
    for c in p:
        u = w = 0.0
        for a, b in reversed(c): u, w = u * x - w * y + a, u * y + w * x + b
        out += u * u + w * w
    return out


class Planner:
    """Smallest open area for a classification decided(key) -> bool. Areas in units of domain / 2^D.

    The front of a box lists (leaves, open area, cut) with more leaves only for less area. If the budget
    cannot bind (at least 2^D leaves), only the last entry is kept: area first, leaves second is additive."""
    def __init__(self, q, decided, previous=None):
        self.depth, self.budget, self.decided, self.fronts = q.depth, q.budget, decided, {}; self.free = q.budget >= 1 << q.depth
        self.old = None if previous is None else {x['path']: x['proof']['tag'] != 'UNKNOWN' for x in previous['leaves']}

    def pareto(self, options):
        out = []; low = None
        for n, u, cut in sorted(options, key=lambda x: x[:2]):
            if low is None or u < low: out.append((n, u, cut)); low = u
        return out[-1:] if self.free else out

    def join(self, axis, left, right):
        return [(n + m, u + w, (axis, n, m)) for n, u, _ in left for m, w, _ in right if n + m <= self.budget]

    def front(self, k):
        if k not in self.fronts:
            d = self.depth - k[0] - k[2]
            if self.decided(k): f = [(1, 0, None)]
            else:
                f = [(1, 1 << d, None)]
                if d:
                    for axis in (0, 1): f += self.join(axis, *map(self.front, children(k, axis)))
                    f = self.pareto(f)
            self.fronts[k] = f
        return self.fronts[k]

    def forget(self, k):
        """The classification of k has changed: every box that contains k is planned again."""
        a, i, b, j = k
        for s in range(a + 1):
            for t in range(b + 1): self.fronts.pop((s, i >> (a - s), t, j >> (b - t)), None)

    def plan(self):
        """(open area, [(path, key)]) of the best partition. With a previous certificate: of its best refinement."""
        out = []

        def walk(p, k, n):
            cut = next(c for m, u, c in self.front(k) if m == n)
            if cut is None: out.append((p, k)); return
            for side, (c, m) in enumerate(zip(children(k, cut[0]), cut[1:])): walk(p + str(2 * cut[0] + side), c, m)

        def forced(p, k):
            """Front of a node of the previous tree, and how to walk it."""
            if p in self.old:
                if self.old[p]: return [(1, 0, None)], lambda n: out.append((p, k))
                return self.front(k), lambda n: walk(p, k, n)
            axis = next(int(x[len(p)]) // 2 for x in self.old if x.startswith(p)); parts = [forced(p + str(2 * axis + s), c) for s, c in enumerate(children(k, axis))]
            f = self.pareto(self.join(axis, parts[0][0], parts[1][0]))

            def go(n): cut = next(c for m, u, c in f if m == n); parts[0][1](cut[1]); parts[1][1](cut[2])
            return f, go

        f, go = (self.front(ROOT), lambda n: walk('', ROOT, n)) if self.old is None else forced('', ROOT)
        need(bool(f), 'PLAN_BUDGET'); go(f[-1][0]); return f[-1][1], out
