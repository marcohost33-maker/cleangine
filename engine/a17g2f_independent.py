"""A17g2f: an area reference that shares no transcendental code with a17g2b_oracle.

Why. The area verdicts of A17g2b and the erratum of A17g2d rest on a17g2b_oracle.pi_bounds and
cap_bounds. A "second computation" that calls the same two functions reproduces their fractions
exactly; it checks the decomposition of the area and nothing below it (review round 2026-12-21).
This module computes the same quantity twice more, with nothing in common with the oracle but
exact rational arithmetic, cg_contract.parse and math.isqrt:

  fine    closed form, but every ingredient chosen differently from the oracle
            pi      6 atan(1/8) + 2 atan(1/57) + atan(1/239), the identity itself proved in
                    Gaussian integers by gaussian_identity()             (oracle: Machin 16/4)
            atan    Gregory's alternating series, bracketed by consecutive partial sums
                                                    (oracle: Euler's positive series + tail bound)
            acos    acos(t/r) = 2 atan(h/(r + t)), then three half-angle steps
                                                    (oracle: atan(h/t) and pi/2 - atan(t/h))
            sqrt    every enclosure is checked by squaring before it is returned
  slices  no pi, no atan, no closed form: the domain is cut into vertical strips; on a strip the
          half-chord of each disk is enclosed by its values at the nearest and the farthest
          abscissa, and the length of a union of intervals grows with every half-chord. Covers
          any finite union of disks, overlapping or not, crossing any number of domain edges.

`fine` is narrow (about 2^-190) and covers the geometry of the oracle (disjoint disks, each
crossing at most one edge). `slices` is coarse (about 10^-3) and covers everything.

Two rigorous enclosures of one number must intersect. An empty intersection proves that one of
the two implementations is wrong. A non-empty one proves nothing: it is evidence whose strength
is the independence of the two computations, and that is limited (see A17g2f_AUDIT.md).
The disk model itself (CG-F57, CG-F61) is re-derived here and checked against the Gram matrix in
sigma_min_le.

Exact rationals only; no floating point.
"""
import heapq
from fractions import Fraction as F
from math import isqrt
from cg_contract import need, parse

BITS = 200               # target precision of `fine`
GUARD = 48               # extra bits of the rounding grid
HALVINGS = 3             # half-angle steps before the series: argument <= tan(pi/32) < 1/10
TERMS = ((8, 6), (57, 2), (239, 1))      # pi/4 = 6 atan(1/8) + 2 atan(1/57) + atan(1/239)
SLICE_BITS = 64          # precision of the half-chords of `slices`
MAX_STRIPS = 4096        # default strip budget of `slices`
MAX_DISKS = 64


# ---- directed rounding and certified square roots -------------------------------------------

def _dn(x, q): return F((x.numerator << q) // x.denominator, 1 << q)


def _up(x, q): return F(-((-x.numerator << q) // x.denominator), 1 << q)


def root(x, q):
    """Rationals lo <= sqrt(x) <= hi on the grid 2^-q, hi - lo <= 2^-q. The enclosure is proved
    by squaring the returned numbers, whatever produced them."""
    need(type(x) is F and x >= 0 and type(q) is int and 1 <= q <= 4096, 'INDEPENDENT_ROOT')
    s = isqrt((x.numerator << (2 * q)) // x.denominator); lo = F(s, 1 << q)
    hi = lo if lo * lo == x else F(s + 1, 1 << q)
    need(0 <= lo and lo * lo <= x <= hi * hi, 'INDEPENDENT_ROOT_NOT_ENCLOSING')
    return lo, hi


# ---- arctangent and pi ----------------------------------------------------------------------

def _gregory(x, lower, q):
    """One-sided bound of atan(x), 0 <= x and 2 x^2 <= 1, on the grid 2^-q.
    atan(x) = sum_k (-1)^k x^(2k+1)/(2k+1); for 0 <= x <= 1 the terms decrease in size, so a
    partial sum that ends with a subtracted term is a lower bound and one that ends with an added
    term is an upper bound. Each term is rounded in the direction that keeps the bound.
    2 x^2 <= 1 makes the power that is rounded up at least halve per step until it reaches one
    grid unit, so the loop ends on every grid (for x near 1 it would stall above the grid)."""
    need(type(x) is F and 0 <= x and 2 * x * x <= 1, 'INDEPENDENT_ATAN_ARGUMENT')
    if x == 0: return F(0)
    x2 = x * x; plo = phi = x; s = F(0); k = 0        # plo <= x^(2k+1) <= phi
    while True:
        if k % 2 == 0: s += _dn(plo / (2 * k + 1), q) if lower else _up(phi / (2 * k + 1), q)
        else: s -= _up(phi / (2 * k + 1), q) if lower else _dn(plo / (2 * k + 1), q)
        done = phi <= F(1, 1 << q) and (k % 2 == 1) == lower      # phi is rounded up: it never drops below one grid unit
        k += 1
        if done: return s
        need(k <= 2 * q + 4, 'INDEPENDENT_ATAN_NO_CONVERGENCE')  # the power halves: at most q + 1 steps, parity one more
        plo, phi = _dn(plo * x2, q), _up(phi * x2, q)


def gaussian_identity(terms=TERMS):
    """Proof of pi/4 = sum m atan(1/n) over terms (n, m) in integers; for TERMS:
    arg(n + i) = atan(1/n), arguments add under multiplication, and the product
    (8 + i)^6 (57 + i)^2 (239 + i) equals c (1 + i) with c > 0. The angle sum lies in
    (0, sum m/n), and sum m/n < 6 < 2 pi, so the sum is the principal argument pi/4."""
    need(all(type(n) is int and type(m) is int and n >= 1 and m >= 1 for n, m in terms), 'INDEPENDENT_PI_IDENTITY')
    re, im = 1, 0                    # n >= 1 keeps every atan(1/n) in (0, pi/4]: arg(n + i) is that angle
    for n, m in terms:
        for _ in range(m): re, im = re * n - im, re + im * n
    need(re == im and re > 0 and sum(F(m, n) for n, m in terms) < 6, 'INDEPENDENT_PI_IDENTITY')
    return re


_PI = {}


def pi_enclosure(bits=BITS):
    """Rationals lo <= pi <= hi, by the identity above and Gregory's series."""
    need(type(bits) is int and 8 <= bits <= 2048, 'INDEPENDENT_BITS')
    if bits not in _PI:
        gaussian_identity(); q = bits + GUARD; lo = hi = F(0)
        for n, m in TERMS:
            lo += 4 * m * _gregory(F(1, n), True, q); hi += 4 * m * _gregory(F(1, n), False, q)
        need(lo <= hi and hi - lo < F(1, 1 << bits), 'INDEPENDENT_PI_WIDTH')
        _PI[bits] = (lo, hi)
    return _PI[bits]


def _halve(u, upper, q):
    """Bound of tan(atan(u)/2) = u / (1 + sqrt(1 + u^2)), increasing in u >= 0."""
    r = root(1 + u * u, q)
    return _up(u / (1 + r[0]), q) if upper else _dn(u / (1 + r[1]), q)


def _half_tangent(t, r2, q):
    """Enclosure of tan(acos(t/r)/2) = h/(r + t), h = sqrt(r2 - t^2), r = sqrt(r2)."""
    h = root(r2 - t * t, q); r = root(r2, q)
    return _dn(h[0] / (r[1] + t), q), _up(h[1] / (r[0] + t), q)


def acos_ratio(t, r2, bits=BITS):
    """Enclosure of acos(t/r), r = sqrt(r2), 0 <= t < r.
    With h = sqrt(r2 - t^2): tan(acos(t/r)/2) = h/(r + t) in [0, 1]. HALVINGS further half-angle
    steps give acos(t/r) = 2^(HALVINGS+1) atan(v) with v <= tan(pi/32)."""
    need(type(t) is F and type(r2) is F and 0 <= t and t * t < r2, 'INDEPENDENT_CAP_ARGUMENT')
    need(type(bits) is int and 8 <= bits <= 2048, 'INDEPENDENT_BITS')
    q = bits + GUARD; lo, hi = _half_tangent(t, r2, q)
    for _ in range(HALVINGS): lo, hi = _halve(lo, False, q), _halve(hi, True, q)
    need(0 <= lo <= hi <= F(1, 10), 'INDEPENDENT_ACOS_REDUCTION')
    m = 1 << (HALVINGS + 1)
    return m * _gregory(lo, True, q), m * _gregory(hi, False, q)


def cap(t, r2, bits=BITS):
    """Enclosure of the area of disk(0, r) beyond a line at distance 0 <= t < r from the centre:
    sector 2 * (r^2/2) * acos(t/r) minus triangle t * h."""
    a = acos_ratio(t, r2, bits); h = root(r2 - t * t, bits + GUARD)
    return r2 * a[0] - t * h[1], r2 * a[1] - t * h[0]


# ---- the disk model, re-derived -------------------------------------------------------------

def disks(claim):
    """Disks (cx, cy, r2) whose union is the closed pseudospectrum, or None.
    Diagonal D: sigma_min(zI - D) = min_i |z - d_i|, radius eps.
    2x2 [[a, b], [0, a]] with real b: sigma_min <= eps iff |z - a|^2 <= eps^2 + eps |b|."""
    q = parse(claim); a = q.a; n = q.n; e = q.eps; zero = (F(0), F(0))
    need(e > 0, 'INDEPENDENT_EPSILON')
    off = [a[i][j] for i in range(n) for j in range(n) if i != j]
    if all(v == zero for v in off):
        seen = []
        for i in range(n):
            d = (a[i][i][0], a[i][i][1], e * e)
            if d not in seen: seen.append(d)
        return tuple(sorted(seen))
    if n == 2 and a[1][0] == zero and a[0][0] == a[1][1] and a[0][1][1] == 0:
        return ((a[0][0][0], a[0][0][1], e * e + e * abs(a[0][1][0])),)
    return None


def sigma_min_le(claim, x, y):
    """Exact decision of sigma_min(zI - A) <= eps at z = x + iy for a 2x2 matrix, from the Gram
    matrix G = M* M of M = zI - A: the smaller eigenvalue of G is <= eps^2 unless both
    eigenvalues of G - eps^2 I are positive, i.e. unless its determinant and trace are > 0."""
    q = parse(claim); need(q.n == 2 and type(x) is F and type(y) is F, 'INDEPENDENT_GRAM')
    m = [[(-q.a[i][j][0] + (x if i == j else 0), -q.a[i][j][1] + (y if i == j else 0)) for j in range(2)] for i in range(2)]

    def dot(c1, c2):          # sum_k conj(m[k][c1]) * m[k][c2]
        re = sum(m[k][c1][0] * m[k][c2][0] + m[k][c1][1] * m[k][c2][1] for k in range(2))
        im = sum(m[k][c1][0] * m[k][c2][1] - m[k][c1][1] * m[k][c2][0] for k in range(2))
        return re, im
    e2 = q.eps * q.eps; g00 = dot(0, 0)[0] - e2; g11 = dot(1, 1)[0] - e2; g01 = dot(0, 1)
    det = g00 * g11 - (g01[0] ** 2 + g01[1] ** 2)
    return not (det > 0 and g00 + g11 > 0)


def _check(ds, domain):
    need(type(ds) is tuple and 1 <= len(ds) <= MAX_DISKS, 'INDEPENDENT_DISKS')
    for d in ds: need(type(d) is tuple and len(d) == 3 and all(type(v) is F for v in d) and d[2] >= 0, 'INDEPENDENT_DISK')
    need(len(set(ds)) == len(ds), 'INDEPENDENT_DISKS')
    need(type(domain) is tuple and len(domain) == 4 and all(type(v) is F for v in domain)
         and domain[0] < domain[1] and domain[2] < domain[3], 'INDEPENDENT_DOMAIN')


def separated(ds):
    """True if no two disks overlap in positive area. With d the distance of the centres:
    d >= r1 + r2  iff  s := d^2 - r1^2 - r2^2 >= 0 and s^2 >= 4 r1^2 r2^2."""
    for i, (x1, y1, a) in enumerate(ds):
        for x2, y2, b in ds[i + 1:]:
            s = (x1 - x2) ** 2 + (y1 - y2) ** 2 - a - b
            if s < 0 or s * s < 4 * a * b: return False
    return True


# ---- fine: closed form ----------------------------------------------------------------------

def fine(ds, domain, bits=BITS):
    """Enclosure (lo, hi) of |union of disks intersect domain| for separated disks that each
    cross at most one edge line of the domain; None for any other geometry."""
    _check(ds, domain)
    if not separated(ds): return None
    x0, x1, y0, y1 = domain; p = pi_enclosure(bits); lo = hi = F(0)
    for cx, cy, r2 in ds:
        if r2 == 0: continue
        gx = max(x0 - cx, cx - x1, F(0)); gy = max(y0 - cy, cy - y1, F(0))
        if gx * gx + gy * gy >= r2: continue                       # meets the domain in measure zero
        cut = [s for s in (cx - x0, x1 - cx, cy - y0, y1 - cy) if s < 0 or s * s < r2]
        if len(cut) > 1: return None
        if not cut: part = (r2 * p[0], r2 * p[1])
        elif cut[0] >= 0:                                           # centre inside: disk minus cap
            c = cap(cut[0], r2, bits); part = (r2 * p[0] - c[1], r2 * p[1] - c[0])
        else: part = cap(-cut[0], r2, bits)                         # centre outside: the cap
        lo += part[0]; hi += part[1]
    need(0 <= lo <= hi, 'INDEPENDENT_FINE_ORDER')
    return lo, hi


# ---- slices: no pi --------------------------------------------------------------------------

def _union_length(intervals):
    total = F(0); end = None
    for a, b in sorted(intervals):
        if end is None or a > end: total += b - a; end = b
        elif b > end: total += b - end; end = b
    return total


def _strip(ds, a, b, y0, y1, q):
    """Bounds of the length of {y in [y0, y1] : (x, y) in the union} valid for every x in [a, b].
    Requires that no centre abscissa lies strictly inside (a, b): then |x - cx| runs from
    near = min(|a - cx|, |b - cx|) to far = max(...), the half-chord sqrt(r2 - (x - cx)^2) is
    monotone in between, and enlarging any half-chord can only enlarge the union."""
    low = []; high = []
    for cx, cy, r2 in ds:
        need(not a < cx < b, 'INDEPENDENT_STRIP_BREAKPOINT')
        da, db = abs(a - cx), abs(b - cx); near, far = min(da, db), max(da, db)
        if near * near <= r2:
            s = root(r2 - near * near, q)[1]; u, v = max(cy - s, y0), min(cy + s, y1)
            if u < v: high.append((u, v))
        if far * far < r2:
            s = root(r2 - far * far, q)[0]; u, v = max(cy - s, y0), min(cy + s, y1)
            if u < v: low.append((u, v))
    return _union_length(low), _union_length(high)


def slices(ds, domain, max_strips=MAX_STRIPS, q=SLICE_BITS):
    """Enclosure (lo, hi, strips) of |union of disks intersect domain| for any finite union.
    Strips start at the domain edges and the centre abscissas; the strip with the largest
    (hi - lo) * width is bisected until max_strips strips exist. Deterministic."""
    _check(ds, domain)
    need(type(max_strips) is int and 1 <= max_strips <= 1 << 20 and type(q) is int and 8 <= q <= 1024, 'INDEPENDENT_STRIPS')
    x0, x1, y0, y1 = domain
    cuts = sorted({x0, x1, *(d[0] for d in ds if x0 < d[0] < x1)}); heap = []

    def push(a, b):
        l, h = _strip(ds, a, b, y0, y1, q); need(0 <= l <= h <= y1 - y0, 'INDEPENDENT_STRIP_ORDER')   # hence 0 <= lo <= hi <= |domain|
        heapq.heappush(heap, (-(h - l) * (b - a), a, b, l, h))
    for a, b in zip(cuts, cuts[1:]): push(a, b)
    need(len(heap) <= max_strips, 'INDEPENDENT_STRIPS')
    while len(heap) < max_strips and heap[0][0] < 0:
        _, a, b, _, _ = heapq.heappop(heap); m = (a + b) / 2; push(a, m); push(m, b)
    lo = sum(((b - a) * l for _, a, b, l, _ in heap), F(0)); hi = sum(((b - a) * h for _, a, b, _, h in heap), F(0))
    return lo, hi, len(heap)


# ---- one claim ------------------------------------------------------------------------------

def reference(claim, bits=BITS, max_strips=MAX_STRIPS):
    """Both enclosures of |Lambda_eps(A) intersect domain| for a claim the disk model covers.
    Raises if the two disagree: that is a defect in this module, not a property of the claim."""
    ds = disks(claim); need(ds is not None, 'INDEPENDENT_MODEL_NOT_COVERED')
    dom = parse(claim).domain; f = fine(ds, dom, bits); s = slices(ds, dom, max_strips)
    need(f is None or (f[0] <= s[1] and s[0] <= f[1]), 'INDEPENDENT_SELF_CONTRADICTION')
    return dict(disks=ds, domain=dom, fine=f, slices=s[:2], strips=s[2])


def verdict(enclosure, lo, hi):
    """Position of an engine interval [lo, hi] against an enclosure (a, b) of the exact area."""
    need(type(lo) is F and type(hi) is F and lo <= hi, 'INDEPENDENT_INTERVAL')
    if enclosure is None: return 'NOT_SUPPORTED'
    a, b = enclosure
    if lo <= a and b <= hi: return 'CONTAINED'
    if lo > b or hi < a: return 'VIOLATED'
    return 'UNDECIDED'
