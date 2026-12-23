"""A17g2h: a better vector for the VECTOR leaf. Floating point proposes, exact arithmetic decides.

Where the delivered classifier leaves a box UNKNOWN, `propose` looks for one constant vector v that
certifies it: |(zI - A)v| <= eps |v| on the whole box. The leaf format, the leaf check and both
delivered verifiers of the partition certificate (a9_partition, a14_checker) stay as they are.

Local form (CG-F91). Let m be the centre of the box, hx, hy its half widths, B = A - mI,
r2 = hx^2 + hy^2 and c = v*Bv for |v| = 1. Then the largest value over the four corners is
    max_k |(z_k I - A)v|^2 = |Bv|^2 + r2 + 2 hx |Re c| + 2 hy |Im c|,
so one evaluation replaces four, and v certifies the box iff this is <= eps^2.

Linear dual (CG-F92). For p in the centred box let
    phi(p) = r2 + lambda_min(B*B - px (B + B*) - py (B - B*)/i).
The matrix is linear in p, so phi is concave, and phi(p) <= max_k |(z_k I - A)v|^2 for every unit v
and every p. One p with phi(p) > eps^2 excludes every vector. Each eigenvector v gives the cut
phi(p) <= |Bv|^2 + r2 - 2 px Re c - 2 py Im c, and the next p maximizes the smallest cut.

What is exact and what is not. A returned leaf has passed the exact test. None means "no leaf
found" and nothing else: inside `propose` the exclusion is a floating-point decision that saves
time. `excluded` turns it into an exact statement: it rounds p and proves phi(p) > eps^2 by the
pivots of an exact elimination.

For n >= 3 the joint range of three Hermitian forms is convex (Au-Yeung and Poon 1979), so
min_v max_k = max_p phi(p) and, up to equality and rounding, one of the two answers exists. For
n = 2 there can be a gap: a box with neither a vector nor an exclusion.

The arithmetic meter of the workers (a10_arithmetic) counts the exact part only. It refuses floats
as Fraction operands, so no float is ever handed to Fraction.

Reproducibility. Only +, -, *, / and math.sqrt on separate real floats are used, never complex
numbers, sum() of floats, hypot or trigonometric functions: those may differ between builds.
"""
from fractions import Fraction as F
from math import sqrt
from cg_contract import need

CUTS = 12                # eigenvalue problems per box at most
SWEEPS = 30
MIXES = 16
DENOMINATORS = (1, 2, 4, 8, 16, 64, 1 << 10, 1 << 20, 1 << 32)     # powers of two: scaling a float by them is exact
GRID = (1 << 10, 1 << 20, 1 << 40)                                   # rounding of the point of an exclusion
TIGHT = 1e-9             # relative: floating-point exclusion and stopping
BOUND = 10 ** 60         # data larger than this, or eps outside [1/BOUND, BOUND], is not attempted


# ---- exact side -----------------------------------------------------------------------------

def local(q, box):
    """(B, hx, hy) exactly: the matrix relative to the centre of the box, and the half widths."""
    mx, my = (box[0] + box[1]) / 2, (box[2] + box[3]) / 2
    return tuple(tuple((x - mx, y - my) if i == j else (x, y) for j, (x, y) in enumerate(r)) for i, r in enumerate(q.a)), (box[1] - box[0]) / 2, (box[3] - box[2]) / 2


def excess(b, hx, hy, eps, v):
    """|v|^2 (max over the corners - eps^2) for a rational vector v, by CG-F91. Exact."""
    n = len(b); nn = bb = cx = cy = F(0)
    for i in range(n):
        x = y = F(0)
        for (s, t), (u, w) in zip(b[i], v): x += s * u - t * w; y += s * w + t * u
        u, w = v[i]; nn += u * u + w * w; bb += x * x + y * y; cx += u * x + w * y; cy += u * y - w * x
    return bb + (hx * hx + hy * hy - eps * eps) * nn + 2 * hx * abs(cx) + 2 * hy * abs(cy)


def leaf(b, hx, hy, eps, v):
    if all(x == 0 for z in v for x in z) or excess(b, hx, hy, eps, v) > 0: return None
    return dict(tag='INSIDE', method='VECTOR', witness=[[str(x) for x in z] for z in v])


def excluded(q, box, point=(0, 0)):
    """True only if CG-F92 proves that NO vector certifies the box. Exact; the point is only a hint."""
    b, hx, hy = local(q, box); slack = q.eps * q.eps - hx * hx - hy * hy
    if slack < 0: return True
    return any(cut_off(b, slack, *(max(-h, min(h, h * F(round(float(x) / float(h) * d), d))) for x, h in zip(point, (hx, hy)))) for d in GRID)


def cut_off(b, slack, px, py):
    """Is B*B - px (B + B*) - py (B - B*)/i - slack I positive definite? Exact."""
    n = len(b)
    m = [[[F(0), F(0)] for _ in range(n)] for _ in range(n)]
    for i in range(n):
        for j in range(n):
            x = y = F(0)
            for k in range(n): (s, t), (u, w) = b[k][i], b[k][j]; x += s * u + t * w; y += s * w - t * u
            (s, t), (u, w) = b[i][j], b[j][i]                                        # b_ij and b_ji
            m[i][j] = [x - px * (s + u) - py * (t + w) - (slack if i == j else 0), y - px * (t - w) + py * (s - u)]
    for k in range(n):                                                               # positive definite iff every pivot is positive
        d = m[k][k][0]
        if d <= 0: return False
        for i in range(k + 1, n):
            u, w = m[i][k][0] / d, m[i][k][1] / d
            for j in range(k + 1, n):
                s, t = m[k][j]; m[i][j][0] -= u * s - w * t; m[i][j][1] -= u * t + w * s
    return True


# ---- floating point: small Hermitian eigenproblem ------------------------------------------

def eigen(hr, hi):
    """(values ascending, vectors as (re, im) lists) of the Hermitian matrix hr + i hi, by cyclic Jacobi."""
    n = len(hr); a = [r[:] for r in hr]; b = [r[:] for r in hi]
    u = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]; w = [[0.0] * n for _ in range(n)]; size = 0.0
    for i in range(n):
        for j in range(n): size += a[i][j] * a[i][j] + b[i][j] * b[i][j]
    for _ in range(SWEEPS):
        off = 0.0
        for i in range(n):
            for j in range(i): off += a[i][j] * a[i][j] + b[i][j] * b[i][j]
        if off <= 1e-30 * size: break
        for i in range(n):
            for j in range(i + 1, n):
                m = sqrt(a[i][j] * a[i][j] + b[i][j] * b[i][j])
                if m * m <= 1e-36 * size: continue
                fr, fi = a[i][j] / m, b[i][j] / m; k = (a[j][j] - a[i][i]) / (2 * m)
                t = (1.0 if k >= 0 else -1.0) / ((k if k >= 0 else -k) + sqrt(k * k + 1)); c = 1 / sqrt(t * t + 1); s = t * c
                for p, q in ((a, b), (u, w)):                                         # columns
                    for r in range(n):
                        xr, xi, yr, yi = p[r][i], q[r][i], p[r][j], q[r][j]
                        p[r][i], q[r][i] = c * xr - s * (fr * yr + fi * yi), c * xi - s * (fr * yi - fi * yr)
                        p[r][j], q[r][j] = s * xr + c * (fr * yr + fi * yi), s * xi + c * (fr * yi - fi * yr)
                for r in range(n):                                                    # rows
                    xr, xi, yr, yi = a[i][r], b[i][r], a[j][r], b[j][r]
                    a[i][r], b[i][r] = c * xr - s * (fr * yr - fi * yi), c * xi - s * (fr * yi + fi * yr)
                    a[j][r], b[j][r] = s * xr + c * (fr * yr - fi * yi), s * xi + c * (fr * yi + fi * yr)
    o = sorted(range(n), key=lambda i: a[i][i])
    return [a[i][i] for i in o], [([u[r][i] for r in range(n)], [w[r][i] for r in range(n)]) for i in o]


class Problem:
    """Floating-point image of one box."""
    def __init__(self, b, hx, hy, eps):
        n = self.n = len(b); self.br = [[float(z[0]) for z in r] for r in b]; self.bi = [[float(z[1]) for z in r] for r in b]
        self.hx, self.hy = float(hx), float(hy); self.r2 = float(hx * hx + hy * hy); self.e2 = float(eps * eps); self.eigenproblems = 0
        br, bi = self.br, self.bi; self.gr = [[0.0] * n for _ in range(n)]; self.gi = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                x = y = 0.0
                for k in range(n): x += br[k][i] * br[k][j] + bi[k][i] * bi[k][j]; y += br[k][i] * bi[k][j] - bi[k][i] * br[k][j]
                self.gr[i][j], self.gi[i][j] = x, y

    def lowest(self, px, py):
        """Spectrum of the matrix of CG-F92 at p."""
        n, br, bi = self.n, self.br, self.bi; self.eigenproblems += 1
        return eigen([[self.gr[i][j] - px * (br[i][j] + br[j][i]) - py * (bi[i][j] + bi[j][i]) for j in range(n)] for i in range(n)],
                     [[self.gi[i][j] - px * (bi[i][j] - bi[j][i]) + py * (br[i][j] - br[j][i]) for j in range(n)] for i in range(n)])

    def forms(self, v):
        """(|Bv|^2, Re v*Bv, Im v*Bv) / |v|^2."""
        vr, vi = v; nn = bb = cx = cy = 0.0
        for i in range(self.n):
            x = y = 0.0
            for j in range(self.n): x += self.br[i][j] * vr[j] - self.bi[i][j] * vi[j]; y += self.br[i][j] * vi[j] + self.bi[i][j] * vr[j]
            nn += vr[i] * vr[i] + vi[i] * vi[i]; bb += x * x + y * y; cx += vr[i] * x + vi[i] * y; cy += vr[i] * y - vi[i] * x
        return bb / nn, cx / nn, cy / nn

    def worst(self, v):
        a, x, y = self.forms(v); return a + self.r2 + 2 * self.hx * (x if x >= 0 else -x) + 2 * self.hy * (y if y >= 0 else -y)


def mix(x, y, p, q, s): return [s * a + p * c - q * d for a, c, d in zip(x[0], y[0], y[1])], [s * b + p * d + q * c for b, c, d in zip(x[1], y[0], y[1])]


def blends(x, y):
    """Mixtures of two vectors by weight and four phases."""
    for k in range(1, MIXES):
        s, c = sqrt(k / MIXES), sqrt(1 - k / MIXES)
        for p, q in ((s, 0.0), (-s, 0.0), (0.0, s), (0.0, -s)): yield mix(x, y, p, q, c)


def polish(g, best, others):
    """Descent of the worst corner by steps along the other vectors; steps shrink when none helps."""
    value = g.worst(best); step = 0.25
    while step > 1e-6 and value > g.e2 * (1 - 1e-6):
        found = None
        for o in others:
            for p, q in ((step, 0.0), (-step, 0.0), (0.0, step), (0.0, -step)):
                w = mix(best, o, p, q, 1.0); f = g.worst(w)
                if f < value: found, value = w, f
        if found is None: step /= 2
        else: best = found
    return best


def next_point(cuts, hx, hy):
    """(value, px, py) maximizing the smallest cut a - 2 px x - 2 py y over the box: vertices by enumeration."""
    lines = []                                                                       # where two cuts are equal, and the four sides: u px + w py = k
    for i, (a, x, y) in enumerate(cuts):
        for b, s, t in cuts[:i]: lines.append((2 * (x - s), 2 * (y - t), a - b))
    lines += [(1.0, 0.0, hx), (1.0, 0.0, -hx), (0.0, 1.0, hy), (0.0, 1.0, -hy)]; best = None; tx, ty = hx * (1 + 1e-12), hy * (1 + 1e-12)
    for i, (u, w, k) in enumerate(lines):
        for s, t, l in lines[:i]:
            d = u * t - w * s
            if d == 0: continue
            x, y = (k * t - w * l) / d, (u * l - k * s) / d
            if not (-tx <= x <= tx and -ty <= y <= ty): continue
            v = min(a - 2 * x * p - 2 * y * q for a, p, q in cuts)
            if best is None or v > best[0]: best = v, x, y
    return best


def rationals(v):
    """v scaled to a largest entry 1, rounded to growing denominators."""
    size = [a * a + b * b for a, b in zip(*v)]; k = size.index(max(size)); u, w, m = v[0][k], v[1][k], size[k]
    z = [((a * u + b * w) / m, (b * u - a * w) / m) for a, b in zip(*v)]
    for d in DENOMINATORS: yield [(F(round(x * d), d), F(round(y * d), d)) for x, y in z]


def propose(q, box, trace=None):
    """A VECTOR leaf for the closed box that passed the exact test, or None."""
    b, hx, hy = local(q, box); eps = q.eps; t = {} if trace is None else trace; t.update(result='TOO_LARGE', eigenproblems=0, point=(0.0, 0.0))
    if hx * hx + hy * hy > eps * eps: return None                                    # |Bv|^2 >= 0 in CG-F91
    t['result'] = 'NONE'
    if not (F(1, BOUND) < eps < BOUND and max(abs(x) for r in b for z in r for x in z) < BOUND): return None
    g = Problem(b, hx, hy, eps); cuts = []; vectors = []; px = py = 0.0

    def attempt(v, how):
        if g.worst(v) > g.e2 * (1 + TIGHT): return None
        for w in rationals(v):
            r = leaf(b, hx, hy, eps, w)
            if r is not None: t['result'] = how; return r

    for step in range(CUTS):
        values, e = g.lowest(px, py); t.update(eigenproblems=g.eigenproblems, point=(px, py))
        if values[0] + g.r2 > g.e2 * (1 + TIGHT): t['result'] = 'EXCLUDED'; return None
        out = attempt(e[0], 'EIGENVECTOR' if step == 0 else 'CUT')
        if out: return out
        if len(e) > 1:
            v = min(blends(e[0], e[1]), key=g.worst); out = attempt(v, 'MIXTURE' if step == 0 else 'CUT_MIXTURE')
            if out: return out
            out = attempt(polish(g, v if g.worst(v) < g.worst(e[0]) else e[0], e + vectors[-3:]), 'POLISHED')
            if out: return out
        a, x, y = g.forms(e[0]); cuts.append((a + g.r2, x, y)); vectors.append(e[0]); top, px, py = next_point(cuts, g.hx, g.hy)
        if top - (values[0] + g.r2) <= TIGHT * g.e2: break
    return None
