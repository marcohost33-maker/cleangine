"""A17g4: the floating-point shadow of A17g2j with two corrections. Like that one it certifies nothing.

Ties. Where the sign of a pivot is too close to call, a17g2j_plan.Shadow asks exact arithmetic, on the metered calls of the job. Its
margin is 1e-9 of the largest number in the matrix. With entries of 1e5 that is more than eps^2, everything is a tie, and planning alone
used up the calls of a job. Here the margin is NEAR for every sign, each tie is settled once, and all ties together get 1/TIES of the calls. After
that the floating-point sign stands.

Vectors of the bank. a17g2j_plan.Shadow hopes that a vector v(z) certifies a box if it works at nine points of it. The classifier asks for
more: the bounds of poly_cert, or positive Bernstein coefficients of eps^2 |v|^2 - |r|^2 (coupled_bernstein). For badly scaled matrices
two of three such hopes were refused, at one probe each. Here both tests are repeated in floating point. The meter does not see
them, so their number is bounded: after TESTS of them (about a second for n = 8) the nine points decide, as before.
"""
from functools import lru_cache
from math import comb, sqrt

import a17g2j_plan as L
import cg_generate as G
import poly_cert as P
from cg_contract import canonical

NEAR = 1e-13           # relative margin of a floating-point sign; the pivots of an 8 x 8 matrix are good to about 1e-15
TIES = 10              # exact ties may use 1/TIES of the calls
TESTS = 3000           # tests of a vector on a box


@lru_cache(maxsize=None)
def powers(d):
    """(i, j, [coefficient of x^a y^(i+j-a) in z^i conj(z)^j, a = 0..i+j]) for j <= i <= d."""
    out = []
    for i in range(d + 1):
        for j in range(i + 1):
            c = [0] * (i + j + 1)
            for s in range(i + 1):
                for t in range(j + 1): c[i + j - s - t] += comb(i, s) * comb(j, t) * (-1) ** t * (1, 1j, -1, -1j)[(s + t) % 4]
            out.append((i, j, [complex(x) for x in c]))
    return out


@lru_cache(maxsize=None)
def elevate(m): return [[comb(k, i) / comb(m, i) for i in range(k + 1)] for k in range(m + 1)]


def shift(p, c):
    """Coefficients of p(c + t) in t, for those of p from low to high."""
    p = list(p)
    for i in range(len(p) - 1):
        for j in range(len(p) - 2, i - 1, -1): p[j] += c * p[j + 1]
    return p


class Shadow(L.Shadow):
    def __init__(self, q, bank=(), meter=None):
        super().__init__(q, bank); self.meter = meter; self.ties = {}; self.paid = self.unsettled = self.tests = 0
        c = lambda p: [complex(*map(float, z)) for z in p]
        self.vectors = [tuple([(c(p), f if f is None else c(f)) for p, f in zip(*x)] for x in ((v, vf), (r, rf))) for v, r, vf, rf in (P._prepared(q, canonical(w)) for w in bank)]

    def sign(self, s, t):
        """+1 outside, -1 inside, 0 too close to say."""
        k = s, t
        if k not in self.points:
            x, y = self.spot(s, t); e = NEAR * (self.e2 + x * x + y * y + self.size)
            self.points[k] = 1 if self.positive(x, y, self.e2 + e) else 0 if self.positive(x, y, self.e2 - e) else -1
        return self.points[k]

    def clear(self, x, y, shift):
        u, w, h = float(x), float(y), self.e2 + float(shift); e = NEAR * (h + u * u + w * w + self.size)
        return self.positive(u, w, h - e) and (self.positive(u, w, h + e) or self.tie(x, y, shift, u, w, h))

    def tie(self, x, y, shift, u, w, h):
        k = tuple(v.as_integer_ratio() for v in (x, y, shift))                     # equality of fractions is a metered call
        if k not in self.ties:
            if self.meter is not None and self.paid * TIES >= self.meter.limit: self.unsettled += 1; return self.positive(u, w, h)
            before = self.meter.count if self.meter else 0; self.ties[k] = G.schur(G.gram(self.q, (x, y), shift)) is None
            self.paid += self.meter.count - before if self.meter else 0
        return self.ties[k]

    def polynomial(self, k):
        """Can one vector of the bank certify the box? Nine points first, then the two tests of the classifier."""
        m = (1 << len(self.bank)) - 1
        for s, t in self.lattice(k):
            m &= self.works(s, t)
            if not m: return False
        if self.tests >= TESTS: return True
        b = tuple(map(float, L.box(self.q, k))); left = [x for i, x in enumerate(self.vectors) if m >> i & 1]; self.tests += len(left)
        return any(self.bounded(x, b) or self.bernstein(x, b) for x in left)

    def bounded(self, vector, b):
        """Image of poly_cert.prove: the smallest |v|^2 against the largest |r|^2, by the roots or by an expansion about the centre."""
        c = complex((b[0] + b[1]) / 2, (b[2] + b[3]) / 2); rr = sqrt((b[1] - b[0]) ** 2 + (b[3] - b[2]) ** 2) / 2; sums = []
        for end, polys in enumerate(vector):
            s = 0.0
            for p, roots in polys:
                if roots is not None:
                    a = abs(p[-1]) ** 2
                    for z in roots:
                        far = ((l - x, x - h) for l, h, x in ((b[0], b[1], z.real), (b[2], b[3], z.imag)))
                        a *= sum(max(d, e) ** 2 if not end and max(d, e) > 0 else 0 if not end else max(abs(d), abs(e)) ** 2 for d, e in far)
                else: t = [abs(x) for x in shift(p, c)]; err = sum(x * rr ** i for i, x in enumerate(t) if i); a = (t[0] + err if end else max(0.0, t[0] - err)) ** 2
                s += a
            sums.append(s)
        return sums[0] > 0 and sums[1] <= self.e2 * sums[0]

    def bernstein(self, vector, b):
        """Image of coupled_bernstein.prove: are all Bernstein coefficients of eps^2 |v|^2 - |r|^2 on the box positive?"""
        c = complex(b[0], b[2]); dx, dy = b[1] - b[0], b[3] - b[2]; d = max(len(p) for polys in vector for p, _ in polys) - 1; m = 2 * d
        mixed = [[0j] * (d + 1) for _ in range(d + 1)]
        for f, polys in zip((self.e2, -1.0), vector):
            for p, _ in polys:
                t = shift(p, c)
                for i, x in enumerate(t):
                    x *= f; row = mixed[i]
                    for j in range(i + 1): row[j] += x * t[j].conjugate()
        power = [[0.0] * (m + 1) for _ in range(m + 1)]
        for i, j, co in powers(d):
            x = mixed[i][j] * (1 if i == j else 2)                                  # the part (j, i) is the conjugate one
            if x:
                for a, y in enumerate(co): power[a][i + j - a] += (x * y).real
        up = elevate(m); sx = [dx ** a for a in range(m + 1)]; sy = [dy ** a for a in range(m + 1)]
        rows = [[sum(e * v * s for e, v, s in zip(line, row, sy)) for line in up] for row in power]
        return all(sum(e * rows[a][l] * sx[a] for a, e in enumerate(line)) > 0 for line in up for l in range(m + 1))
