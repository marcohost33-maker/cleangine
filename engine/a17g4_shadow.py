"""A17g4: a floating-point shadow of the classifier for matrices of every size and scale. Like the one of A17g2j it certifies nothing.

a17g2j_plan.Shadow guesses which boxes the exact classifier can decide. For matrices with entries of very different size, or with a
domain that is small against its distance from 0, its numbers were noise or ran out of the range of floating point. Here:

Centre. Everything is moved to the centre of the domain exactly, with integers, before it is rounded: z = c + w. The entries of A - c and the
coefficients of the vectors in w keep all their digits, however large c is.

Margin. Cholesky in floating point errs, in every entry (i, j), by a small multiple of |m_i| |m_j|, where m_i are the columns of zI - A (Demmel, LAPACK
Working Note 14, 1989). So the diagonal is moved by NEAR |m_i|^2, for each column its own margin, and not by a part of the largest entry.

Range. The coefficients of a vector grow like the 7th power of the entries, and their squares left the range of floating point. Here w is
measured in units of the domain, and each vector is divided by a power of 2. The tests do not depend on such a factor. Should a number still leave
the range, the nine points decide.

Ties. A sign within the margin is settled exactly, once for each point: matrix, points and half widths have a common denominator, and Bareiss'
elimination stays in the integers (class Exact). For n = 8 that takes 0.1 ms with ordinary matrices and up to 1 ms with numbers of 48 characters. The meter does
not see integers, so there is a budget of TIES, in units of about 40 ns; after that the floating-point sign stands. It counts sizes, not time: the same on every host.

Vectors of the bank. The delivered shadow hopes that a vector v(z) certifies a box if it works at nine points of it. The classifier asks for
more: the bounds of poly_cert, or positive Bernstein coefficients of eps^2 |v|^2 - |r|^2 (coupled_bernstein). Both tests are repeated here in
floating point. The meter does not see them, so their number is bounded: after TESTS of them (about a second for n = 8) the nine points decide.
"""
from functools import lru_cache
from math import comb, frexp, isfinite, lcm, ldexp, sqrt

import a17g2j_plan as L
import poly_cert as P
from cg_contract import canonical

NEAR = 1e-13           # relative margin of a column; the error for n = 8 is below 1e-14
TIES = 15 * 10 ** 6    # budget for exact signs: about 0.6 s
TESTS = 3000           # tests of a vector on a box
LEAD = 1e-150          # a leading coefficient below this has no usable square; then the roots are not used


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


def split(a, b):
    """The quotient of two integers as (m, e) with a / b = m 2^e, rounded once and never out of range."""
    e = a.bit_length() - b.bit_length(); return ((a << -e) / b if e < 0 else a / (b << e)), e


def apart(x, c, e=0):
    """(x - c) / 2^e for fractions x and c, exact up to one rounding. No metered call."""
    m, k = split(x.numerator * c.denominator - c.numerator * x.denominator, x.denominator * c.denominator); return ldexp(m, k - e)


def moved(p, c, e):
    """Coefficients of p(c + 2^e t) in t as pairs of (m, e), for exact ones of p from low to high. Integers only."""
    d = lcm(c[0].denominator, c[1].denominator); u, w = (x.numerator * (d // x.denominator) for x in c); den = lcm(*(x.denominator for z in p for x in z)); n = len(p) - 1
    a = [[x.numerator * (den // x.denominator) * d ** (n - k) for x in z] for k, z in enumerate(p)]
    for i in range(n):
        for j in range(n - 1, i - 1, -1): x, y = a[j + 1]; a[j][0] += u * x - w * y; a[j][1] += u * y + w * x
    den *= d ** n; return [[(m, k + e * j) for m, k in (split(x * d ** j, den) for x in z)] for j, z in enumerate(a)]


class Exact:
    """The sign of (zI - A)*(zI - A) - (eps^2 + d) I at the points of the lattice, in integers."""
    def __init__(self, q):
        x0, x1, y0, y1 = q.domain; k = 2 << q.depth; all_ = [x for row in q.a for z in row for x in z] + [x0, x1 - x0, y0, y1 - y0, q.eps]; den = lcm(*(x.denominator for x in all_)) * k
        f = lambda x: x.numerator * (den // x.denominator); a = self.a = [[(f(z[0]), f(z[1])) for z in row] for row in q.a]; N = range(q.n); self.n = q.n
        self.x0, self.dx, self.y0, self.dy, self.e = f(x0), f(x1 - x0) // k, f(y0), f(y1 - y0) // k, f(q.eps)
        self.g = [[(sum(a[k][i][0] * a[k][j][0] + a[k][i][1] * a[k][j][1] for k in N), sum(a[k][i][0] * a[k][j][1] - a[k][i][1] * a[k][j][0] for k in N)) for j in range(i + 1)] for i in N]
        self.price = q.n ** 3 * (4 + (max(x.bit_length() for row in self.g for z in row for x in z) // 90) ** 2)

    def positive(self, s, t, d):
        n, a, g = self.n, self.a, self.g; x, y = self.x0 + s * self.dx, self.y0 + t * self.dy; r = []; m = []; old = 1
        for i in range(n):
            r.append([g[i][j][0] - x * (a[i][j][0] + a[j][i][0]) - y * (a[i][j][1] + a[j][i][1]) for j in range(i + 1)])
            m.append([g[i][j][1] - x * (a[i][j][1] - a[j][i][1]) + y * (a[i][j][0] - a[j][i][0]) for j in range(i + 1)])
            r[i][i] += x * x + y * y - self.e ** 2 - d
        for k in range(n):
            p = r[k][k]                                                             # the leading minor of order k + 1
            if p <= 0: return False
            for i in range(k + 1, n):
                u, w, ri, mi = r[i][k], m[i][k], r[i], m[i]
                for j in range(k + 1, i + 1): b, c = r[j][k], m[j][k]; ri[j] = (p * ri[j] - u * b - w * c) // old; mi[j] = (p * mi[j] - w * b + u * c) // old
            old = p
        return True


class Shadow(L.Shadow):
    def __init__(self, q, bank=()):
        n = self.n = q.n; N = range(n); self.q = q; self.D = q.depth; self.exact = None; self.points, self.guess, self.masks, self.ties = {}, {}, {}, {}
        self.evaluations = self.unsettled = self.tests = 0; self.e2 = float(q.eps * q.eps); a = q.a; x0, x1, y0, y1 = q.domain; c = (x0 + x1) / 2, (y0 + y1) / 2
        self.closed = not any(x for i in N for j in N if i != j for x in map(abs, a[i][j])) or n == 2 and (not any(a[0][1]) or not any(a[1][0])) and a[0][0] == a[1][1]
        self.hx, self.hy = apart(x1, c[0]), apart(y1, c[1]); e = frexp(max(self.hx, self.hy))[1]; self.wx, self.wy = ldexp(self.hx, -e), ldexp(self.hy, -e)
        zero = 0 * x0; self.ar, self.ai = ([[apart(a[i][j][k], c[k] if i == j else zero) for j in N] for i in N] for k in (0, 1))      # A - c
        r, i_ = self.ar, self.ai; self.own = [sum(r[k][i] ** 2 + i_[k][i] ** 2 for k in N if k != i) for i in N]
        self.cr = [[sum(r[k][i] * r[k][j] + i_[k][i] * i_[k][j] for k in N if k not in (i, j)) for j in range(i)] for i in N]
        self.ci = [[sum(r[k][i] * i_[k][j] - i_[k][i] * r[k][j] for k in N if k not in (i, j)) for j in range(i)] for i in N]
        self.vectors = [self.scaled(P._prepared(q, canonical(w)), c, e) for w in bank]

    def scaled(self, prepared, c, e):
        """(vector, residual), each a list of (coefficients, roots or None) in the unit 2^e about c, both divided by the same power of 2."""
        v, r, vf, rf = prepared; v, r = ([moved(p, c, e) for p in x] for x in (v, r)); top = max(k for p in v for z in p for m, k in z if m); out = []
        for polys, roots in ((v, vf), (r, rf)):
            polys = [[complex(*(ldexp(m, k - top) for m, k in z)) for z in p] for p in polys]
            out.append([(p, None if f is None or abs(p[-1]) < LEAD else [complex(apart(x, c[0], e), apart(y, c[1], e)) for x, y in f]) for p, f in zip(polys, roots)])
        return tuple(out)

    def positive(self, x, y, h, size=0.0, part=0.0):
        """Is M*M - h I positive definite, M = A - (c + x + iy)? The diagonal is raised by `part` of |m_i|^2 + size."""
        n, ar, ai, cr, ci = self.n, self.ar, self.ai, self.cr, self.ci; self.evaluations += 1
        u = [ar[i][i] - x for i in range(n)]; w = [ai[i][i] - y for i in range(n)]; r = []; m = []
        for i in range(n):
            a, b, s, t = ar[i], ai[i], u[i], w[i]; d = self.own[i] + s * s + t * t
            r.append([cr[i][j] + s * a[j] + t * b[j] + ar[j][i] * u[j] + ai[j][i] * w[j] for j in range(i)] + [d - h + part * (d + size)])
            m.append([ci[i][j] + s * b[j] - t * a[j] + ar[j][i] * w[j] - ai[j][i] * u[j] for j in range(i)] + [0.0])
        for k in range(n):
            p = r[k][k]
            if not p > 0: return False
            for i in range(k + 1, n):
                u, w = r[i][k] / p, m[i][k] / p
                for j in range(k + 1, i + 1): s, t = r[j][k], m[j][k]; r[i][j] -= u * s + w * t; m[i][j] -= w * s - u * t
        return True

    def definite(self, s, t, h, size):
        """1 yes, -1 no, 0 too close to say, at a point of the lattice."""
        x, y = self.spot(s, t); return 1 if self.positive(x, y, h, size, -NEAR) else 0 if self.positive(x, y, h, size, NEAR) else -1

    def spot(self, s, t): k = 1 << self.D; return (s / k - 1) * self.hx, (t / k - 1) * self.hy          # relative to the centre

    def sign(self, s, t):
        """+1 outside, -1 inside, 0 too close to say."""
        if (s, t) not in self.points: self.points[s, t] = self.definite(s, t, self.e2, self.e2)
        return self.points[s, t]

    def clear(self, s, t, *halves, way=1):
        """(zI - A)*(zI - A) - (eps^2 + way * d) I positive definite, d the sum of the squares of these half widths? `halves` holds (axis, level)."""
        d = sum((self.hy if axis else self.hx) ** 2 / 4 ** level for axis, level in halves); h = self.e2 + way * d
        return (self.definite(s, t, h, self.e2 + d) or (1 if self.tie(s, t, halves, way, h) else -1)) > 0

    def tie(self, s, t, halves, way, h):
        k = s, t, h
        if k not in self.ties:
            if self.exact is None: self.exact = Exact(self.q)
            x = self.exact
            if (len(self.ties) + 1) * x.price > TIES: self.unsettled += 1; return self.positive(*self.spot(s, t), h)
            self.ties[k] = x.positive(s, t, way * sum(((x.dy if axis else x.dx) << (self.D - level)) ** 2 for axis, level in halves))
        return self.ties[k]

    def outside(self, k):
        """Image of the two OUTSIDE tests of the classifier, AFFINE and BERNSTEIN22."""
        a, i, b, j = k; u, v = 1 << (self.D - a), 1 << (self.D - b); p = lambda s, t: ((2 * i + s) * u, (2 * j + t) * v)
        return (all(self.clear(*p(s, t), (0, a), (1, b)) for s in (0, 2) for t in (0, 2))
                or all(self.clear(*p(s, t), *[(0, a)] * (s == 1), *[(1, b)] * (t == 1)) for s in range(3) for t in range(3)))

    def vector(self, k):
        """Can a constant vector certify the box? No, if CG-F92 excludes it at the centre or in the middle of a side. At p from the centre its matrix is
        (B - p)*(B - p) + (r^2 - |p|^2 - eps^2) I, so only the half width that p leaves counts."""
        a, i, b, j = k; u, v = 1 << (self.D - a), 1 << (self.D - b); s, t = (2 * i + 1) * u, (2 * j + 1) * v
        return not (self.clear(s, t, (0, a), (1, b), way=-1) or any(self.clear(s + d * u, t, (1, b), way=-1) or self.clear(s, t + d * v, (0, a), way=-1) for d in (-1, 1)))

    def works(self, s, t):
        """The vectors v(z) of the bank with |(zI - A)v(z)| <= eps |v(z)| at this point, as bits."""
        if (s, t) not in self.masks:
            k = 1 << self.D; z = complex((s / k - 1) * self.wx, (t / k - 1) * self.wy); m = 0
            for i, x in enumerate(self.vectors):
                v, r = (sum(y.real * y.real + y.imag * y.imag for y in (value(p, z) for p, _ in polys)) for polys in x)
                if r <= self.e2 * v * (1 + 1e-6): m |= 1 << i
            self.masks[s, t] = m
        return self.masks[s, t]

    def polynomial(self, k):
        """Can one vector of the bank certify the box? Nine points first, then the two tests of the classifier."""
        m = (1 << len(self.vectors)) - 1
        for s, t in self.lattice(k):
            m &= self.works(s, t)
            if not m: return False
        if self.tests >= TESTS: return True
        b = self.edges(k); left = [x for i, x in enumerate(self.vectors) if m >> i & 1]; self.tests += len(left)
        try: return any(self.bounded(x, b) or self.bernstein(x, b) for x in left)
        except OverflowError: return True

    def edges(self, k):
        """The sides of the box in the unit and about the centre of the vectors."""
        a, i, b, j = k; edge = lambda i, a, w: (i / 2 ** a * 2 - 1) * w; return edge(i, a, self.wx), edge(i + 1, a, self.wx), edge(j, b, self.wy), edge(j + 1, b, self.wy)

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
            sums.append(within(s))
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
        return all(within(sum(e * rows[a][l] * sx[a] for a, e in enumerate(line))) > 0 for line in up for l in range(m + 1))


def value(p, z):
    out = 0j
    for c in reversed(p): out = out * z + c
    return out


def within(x):
    if not isfinite(x): raise OverflowError('SHADOW_RANGE')
    return x
