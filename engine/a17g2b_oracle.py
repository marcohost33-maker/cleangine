"""A17g2b analytic oracle: exact closed-disk pseudospectra and rigorous area bounds.

The oracle covers exactly the matrices whose closed 2-norm pseudospectrum is a union of closed
disks with rational squared radii, and rejects every other matrix (fail closed):

  * diagonal D = diag(l_1, ..., l_n), complex rational l_i. D is normal, so
    sigma_min(zI - D) = min_i |z - l_i| and Lambda_eps(D) = union_i disk(l_i, eps)   (CG-F61)
  * 2x2 [[a, b], [0, a]], complex rational a, real rational b:
    Lambda_eps = disk(a, r) with r^2 = eps^2 + eps*|b|                               (CG-F57, CG-F07)

It is used as a reference against which certified engine cells are checked. It is not a proof
kernel of the engine and does not replace its verifier. No floating point anywhere: geometry is
decided with exact rationals, and transcendental quantities (pi, atan) are enclosed between
rationals with directed rounding.

Box classes (closed boxes, closed set S = Lambda_eps):
  INSIDE      box lies in one disk (all four corners in it; disks are convex)
  OUTSIDE     box is disjoint from every closed disk
  TOUCH       box meets S only on its boundary (measure zero), never its interior
  CROSSING    box has positive area inside S and positive area outside S
  UNRESOLVED  only with overlapping disks: the box meets S, no single disk contains it, and
              no corner lies outside S. The oracle does not decide such a box.
"""
from fractions import Fraction as F
from math import isqrt
from cg_contract import need, parse, area
import a17g2b_enclosure as En

CLASSES = ('INSIDE', 'OUTSIDE', 'TOUCH', 'CROSSING', 'UNRESOLVED')
PRECISION = 200          # bits of the directed rounding grid for transcendental bounds


# ---- model recognition ----------------------------------------------------------------------

def disks(claim):
    """Disks (cx, cy, r2) of the closed pseudospectrum, or None if the matrix is not covered."""
    q = parse(claim); a = q.a; n = q.n; e = q.eps
    need(e > 0, 'ORACLE_EPSILON')
    if all(a[i][j] == (0, 0) for i in range(n) for j in range(n) if i != j):
        return tuple(sorted({(a[i][i][0], a[i][i][1], e * e) for i in range(n)}))   # repeated eigenvalues: one disk
    if n == 2 and a[1][0] == (0, 0) and a[0][0] == a[1][1] and a[0][1][1] == 0:
        b = a[0][1][0]
        return ((a[0][0][0], a[0][0][1], e * e + e * abs(b)),)
    return None


def disjoint_union(ds):
    """True if no two disks overlap in positive area (touching is allowed). Exact:
    d^2 >= (r1 + r2)^2  <=>  d^2 - r1^2 - r2^2 >= 0  and  (d^2 - r1^2 - r2^2)^2 >= 4 r1^2 r2^2."""
    for i in range(len(ds)):
        for j in range(i + 1, len(ds)):
            (x1, y1, a), (x2, y2, b) = ds[i], ds[j]
            d2 = (x1 - x2) ** 2 + (y1 - y2) ** 2; s = d2 - a - b
            if s < 0 or s * s < 4 * a * b: return False
    return True


# ---- exact box classification ---------------------------------------------------------------

def _clamp_dist2(box, d):
    x0, x1, y0, y1 = box; cx, cy, _ = d
    dx = max(x0 - cx, F(0), cx - x1); dy = max(y0 - cy, F(0), cy - y1)
    return dx * dx + dy * dy


def _in_disk(x, y, d):
    cx, cy, r2 = d
    return (x - cx) ** 2 + (y - cy) ** 2 <= r2


def classify(box, ds, exact_union=None):
    """Class of the closed box with respect to the closed union of disks ds."""
    x0, x1, y0, y1 = box
    need(all(type(v) is F for v in box) and x0 < x1 and y0 < y1, 'ORACLE_BOX')
    corners = ((x0, y0), (x0, y1), (x1, y0), (x1, y1))
    if any(all(_in_disk(x, y, d) for x, y in corners) for d in ds): return 'INSIDE'
    gaps = [_clamp_dist2(box, d) - d[2] for d in ds]
    if all(g > 0 for g in gaps): return 'OUTSIDE'
    if all(g >= 0 for g in gaps): return 'TOUCH'
    # The box meets the interior of S, hence positive area inside.
    if exact_union is None: exact_union = disjoint_union(ds)
    if exact_union: return 'CROSSING'           # a connected box inside a disjoint union lies in one disk
    if any(not any(_in_disk(x, y, d) for d in ds) for x, y in corners): return 'CROSSING'
    return 'UNRESOLVED'


# ---- audit of certified engine cells --------------------------------------------------------

def audit(claim, cells):
    """Check every certified cell of one engine result against the oracle.

    Returns violations (positive-area errors), boundary contacts (OUTSIDE cells that touch S on a
    set of measure zero), the UNKNOWN area split by oracle class, the engine interval, the
    best interval any sound classifier could reach on the same leaves, and the rigorous
    containment verdict of the exact area. Raises if the model is not covered."""
    q = parse(claim); ds = disks(claim); need(ds is not None, 'ORACLE_MODEL_NOT_COVERED')
    En.partition(claim, cells)                  # well-formed cells that tile the domain exactly
    exact = disjoint_union(ds); total = area(q.domain)
    tagged = {t: F(0) for t in ('INSIDE', 'OUTSIDE', 'UNKNOWN')}
    slack = {c: F(0) for c in CLASSES}; ideal = {c: F(0) for c in CLASSES}
    violations = []; contacts = []; unconfirmed = []
    for i, c in enumerate(cells):
        box = tuple(F(v) for v in c['box']); k = classify(box, ds, exact); a = area(box); tagged[c['tag']] += a; ideal[k] += a
        if c['tag'] == 'INSIDE':
            if k == 'UNRESOLVED': unconfirmed.append(i)
            elif k != 'INSIDE': violations.append(dict(index=i, box=c['box'], tag='INSIDE', oracle=k))
        elif c['tag'] == 'OUTSIDE':
            if k == 'TOUCH': contacts.append(dict(index=i, box=c['box']))
            elif k != 'OUTSIDE': violations.append(dict(index=i, box=c['box'], tag='OUTSIDE', oracle=k))
        else:
            slack[k] += a
    lo, hi = tagged['INSIDE'], total - tagged['OUTSIDE']
    best = (ideal['INSIDE'], total - ideal['OUTSIDE'])    # a TOUCH box cannot be certified OUTSIDE on a closed cell
    return dict(scope='ORACLE_REFERENCE_NOT_A_PROOF', exact_union=exact, violations=violations,
                boundary_contacts=contacts, inside_unconfirmed=unconfirmed,
                interval=[str(lo), str(hi)], width=str(hi - lo),
                ideal_interval=[str(best[0]), str(best[1])], ideal_width=str(best[1] - best[0]),
                unknown_by_oracle={k: str(v) for k, v in slack.items()},
                area=containment(claim, lo, hi))


def containment(claim, lo, hi, precision=PRECISION):
    """Rigorous verdict on lo <= |Lambda_eps intersect domain| <= hi."""
    b = area_bounds(claim, precision)
    if b is None: return dict(verdict='NOT_SUPPORTED', bounds=None)
    alo, ahi = b
    if lo <= alo and ahi <= hi: v = 'CONTAINED'
    elif lo > ahi or hi < alo: v = 'VIOLATED'
    else: v = 'UNDECIDED'
    return dict(verdict=v, bounds=[_dec(alo), _dec(ahi)])


def _dec(x, digits=30):
    """Decimal string of a rational, truncated toward zero; for reports only."""
    s = '-' if x < 0 else ''; x = abs(x); i = int(x); f = int((x - i) * 10 ** digits)
    return f'{s}{i}.{f:0{digits}d}'


# ---- rigorous rational enclosures -----------------------------------------------------------

def _down(x, p): return F((x.numerator << p) // x.denominator, 1 << p)


def _up(x, p): return F(-((-x.numerator << p) // x.denominator), 1 << p)


def sqrt_bounds(x, p=PRECISION):
    """Rationals lo <= sqrt(x) <= hi with hi - lo <= 2^-p (exact if x is a rational square)."""
    need(type(x) is F and x >= 0, 'SQRT_ARGUMENT')
    s = isqrt((x.numerator << (2 * p)) // x.denominator); lo = F(s, 1 << p)
    return (lo, lo) if lo * lo == x else (lo, F(s + 1, 1 << p))


def _atan_series(x, lower, p):
    """Euler's series atan(x) = sum_k t_k, t_0 = x/(1+x^2), t_{k+1} = t_k*(2k+2)/(2k+3)*x^2/(1+x^2),
    all terms positive, ratio < q = x^2/(1+x^2) <= 1/2 for 0 <= x <= 1. Partial sums are lower
    bounds; adding t_K/(1-q) = t_K*(1+x^2) bounds the tail from above. Rounded outward."""
    if x == 0: return F(0)
    r = _down if lower else _up; q = r(x * x / (1 + x * x), p); t = r(x / (1 + x * x), p); s = F(0); k = 0
    while True:
        s += t
        nxt = r(t * F(2 * k + 2, 2 * k + 3) * q, p); k += 1
        if nxt < F(1, 1 << (p + 2)) or k > 4 * p: break
        t = nxt
    return s if lower else _up(s + nxt * (1 + x * x), p)


def atan_bounds(lo, hi, p=PRECISION):
    """Rationals enclosing atan([lo, hi]) for 0 <= lo <= hi (atan is increasing)."""
    need(type(lo) is F and type(hi) is F and 0 <= lo <= hi, 'ATAN_ARGUMENT')
    plo, phi = pi_bounds(p)
    a = _atan_series(lo, True, p) if lo <= 1 else plo / 2 - _atan_series(1 / lo, False, p)
    b = _atan_series(hi, False, p) if hi <= 1 else phi / 2 - _atan_series(1 / hi, True, p)
    return a, b


_PI = {}


def pi_bounds(p=PRECISION):
    """Machin: pi = 16*atan(1/5) - 4*atan(1/239), each atan enclosed by the series above."""
    if p not in _PI:
        a5 = (_atan_series(F(1, 5), True, p), _atan_series(F(1, 5), False, p))
        a239 = (_atan_series(F(1, 239), True, p), _atan_series(F(1, 239), False, p))
        _PI[p] = (16 * a5[0] - 4 * a239[1], 16 * a5[1] - 4 * a239[0])
    return _PI[p]


def _acos_ratio_bounds(t, r2, p):
    """Enclosure of acos(t/r) for rational 0 <= t < r = sqrt(r2), via acos(t/r) = atan(h/t),
    h = sqrt(r2 - t^2)."""
    plo, phi = pi_bounds(p)
    if t == 0: return plo / 2, phi / 2
    hlo, hhi = sqrt_bounds(r2 - t * t, p)
    if hhi <= t: return atan_bounds(hlo / t, hhi / t, p)
    if hlo >= t:
        c = atan_bounds(t / hhi, t / hlo, p); return plo / 2 - c[1], phi / 2 - c[0]
    return atan_bounds(hlo / t, F(1), p)[0], phi / 2 - atan_bounds(t / hhi, F(1), p)[0]


def cap_bounds(t, r2, p=PRECISION):
    """Area of the part of disk(0, r) beyond a line at distance 0 <= t < r from the centre:
    r^2*acos(t/r) - t*sqrt(r^2 - t^2)."""
    need(type(t) is F and type(r2) is F and 0 <= t and t * t < r2, 'CAP_ARGUMENT')
    alo, ahi = _acos_ratio_bounds(t, r2, p); hlo, hhi = sqrt_bounds(r2 - t * t, p)
    return r2 * alo - t * hhi, r2 * ahi - t * hlo


def disk_area_bounds(d, domain, p=PRECISION):
    """Enclosure of |disk intersect domain| when the disk crosses at most one edge of the domain
    rectangle; None otherwise (fail closed, no approximation)."""
    cx, cy, r2 = d; x0, x1, y0, y1 = domain; plo, phi = pi_bounds(p)
    if r2 == 0: return F(0), F(0)
    if _clamp_dist2(domain, d) >= r2: return F(0), F(0)          # disjoint up to measure zero
    signed = (cx - x0, x1 - cx, cy - y0, y1 - cy)
    crossing = [s for s in signed if s < 0 or s * s < r2]
    if not crossing: return r2 * plo, r2 * phi
    if len(crossing) > 1: return None
    s = crossing[0]
    if s >= 0:
        lo, hi = cap_bounds(s, r2, p); return r2 * plo - hi, r2 * phi - lo
    return cap_bounds(-s, r2, p)


def area_bounds(claim, p=PRECISION):
    """Rigorous enclosure of |Lambda_eps intersect domain|, or None if the geometry is not covered
    (matrix outside the oracle, overlapping disks, or a disk crossing more than one edge)."""
    ds = disks(claim)
    if ds is None or not disjoint_union(ds): return None
    q = parse(claim); lo = hi = F(0)
    for d in ds:
        b = disk_area_bounds(d, q.domain, p)
        if b is None: return None
        lo += b[0]; hi += b[1]
    return lo, hi


# ---- uniform ideal grid (reference for R6 numbers) ------------------------------------------

def ideal_cells(claim, depth):
    """Oracle classification of the uniform 2^depth x 2^depth grid, as engine-style cells.
    INSIDE only where the oracle proves it, OUTSIDE only for disjoint boxes; TOUCH, CROSSING
    and UNRESOLVED boxes are UNKNOWN."""
    q = parse(claim); ds = disks(claim); need(ds is not None, 'ORACLE_MODEL_NOT_COVERED')
    need(type(depth) is int and 0 <= depth <= 6, 'ORACLE_DEPTH')
    x0, x1, y0, y1 = q.domain; n = 1 << depth; dx = (x1 - x0) / n; dy = (y1 - y0) / n; exact = disjoint_union(ds); out = []
    for j in range(n):
        for i in range(n):
            box = (x0 + i * dx, x0 + (i + 1) * dx, y0 + j * dy, y0 + (j + 1) * dy); k = classify(box, ds, exact)
            out.append(dict(box=[str(v) for v in box], tag=k if k in ('INSIDE', 'OUTSIDE') else 'UNKNOWN'))
    return out
