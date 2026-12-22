"""A17g2g: certified engine cells against unions of OVERLAPPING disks.

The a17g2b oracle decides a box against a union of disks only when the disks do not overlap in
positive area. With overlap it has a class UNRESOLVED: the box meets the union, lies in no single
disk and has no corner outside. Exactly these boxes are the new case, because the engine can
certify INSIDE there (a witness vector that mixes two eigenvectors), and nothing so far could
confirm or refute such a cell. This module closes that gap for the reference:

  disks        the disk model for direct sums of 1x1 blocks and 2x2 Jordan blocks        (CG-F86)
  cover        exact decision "closed box inside the closed union", by subdivision       (CG-F87)
  classify     complete box classes: INSIDE_ONE, INSIDE_JOINT, OUTSIDE, TOUCH, CROSSING
  audit        every certified cell of one engine result against these classes
  lens_union   closed form of the area of a union whose disks overlap in pairs only      (CG-F87)
  pair_witness a rational vector on two eigenvectors that certifies a box INSIDE         (CG-F88)

What cover proves. COVERED: the box was cut into finitely many boxes, each with all four corners
in one closed disk (disks are convex), so every point of the box is in the union. OPEN: a point
of the box, with rational coordinates, lies outside every closed disk; the complement of the
union is open, so a part of the box with positive area lies outside. Both answers are exact.
The search is breadth first, so it is complete except for contacts of measure zero: if the box is
not covered, the uncovered part is open in the box and a corner of some piece falls into it after
finitely many cuts; if it is covered and none of its points lies on two or more circles without
being interior to a disk, the pieces become small enough. Otherwise the node limit ends the
search with UNDECIDED, which is reported and never counted as confirmed.

lens_union uses inclusion-exclusion with pair terms only, which is exact when no three disks
share positive area. The overlap of two disks is two circular caps on either side of the radical
line, at signed distances t1 = (d^2 + r1^2 - r2^2)/(2d) and d - t1 from the centres. It is
computed twice from primitives that share no code (a17g2b_oracle and a17g2f_independent); the
caller compares the two. It refuses (None) every geometry it does not cover.

pair_witness is a candidate, not engine behaviour. For a diagonal matrix and v = s e_i + t e_j,
|(zI - A) v|^2 = s^2 |z - l_i|^2 + t^2 |z - l_j|^2, so v certifies the disk of all z with
p g_i(z) + (1 - p) g_j(z) <= 0, p = s^2 / (s^2 + t^2), g_k(z) = |z - l_k|^2 - eps^2. That set is
convex, so four corners decide a box, and each corner gives one linear inequality in p. The
delivered generator only finds vectors that live in one block (cg_generate.schur returns the
first non-positive pivot), so it cannot certify a box that lies in the union and in no single
disk. The leaf built here passes cg_verify.check_leaf, the soundness check of a VECTOR leaf; a
whole certificate with such a leaf is still rejected by the fixed classifier policy
(POLICY_MISMATCH), which is a version decision and not touched here.

A reference for checking engine cells. It is not a proof kernel of the engine, changes no ledger
rule and authorizes nothing. Exact rationals only; no floating point.
"""
from collections import deque
from fractions import Fraction as F
from math import isqrt
from cg_contract import need, parse, area
import a17g2b_enclosure as En
import a17g2b_oracle as O
import a17g2f_independent as I
import cg_verify as V

CLASSES = ('INSIDE_ONE', 'INSIDE_JOINT', 'OUTSIDE', 'TOUCH', 'CROSSING', 'UNDECIDED')
COVER_LIMIT = 4096       # boxes examined by one cover or triple decision
MAX_DISKS = 16
KITS = ('oracle', 'independent')
ZERO = (F(0), F(0))


# ---- model ----------------------------------------------------------------------------------

def disks(claim):
    """Disks (cx, cy, r2) whose union is the closed pseudospectrum, or None (fail closed).

    Covered: block diagonal matrices whose blocks, in the given order, are 1x1 (a) or 2x2
    [[a, b], [0, a]] with real b != 0. For M = M1 (+) M2 the singular values of zI - M are those
    of zI - M1 together with those of zI - M2, so sigma_min is the smaller of the two and
    Lambda_eps(M1 (+) M2) = Lambda_eps(M1) u Lambda_eps(M2). A 1x1 block gives disk(a, eps), a
    Jordan block disk(a, r) with r^2 = eps^2 + eps |b| (CG-F57). No permutation is searched."""
    q = parse(claim); a = q.a; n = q.n; e = q.eps
    need(e > 0, 'UNION_EPSILON')
    out = []; rebuilt = [[ZERO] * n for _ in range(n)]; i = 0
    while i < n:
        rebuilt[i][i] = a[i][i]
        if i + 1 < n and a[i][i + 1] != ZERO:
            b = a[i][i + 1]
            if b[1] != 0 or a[i + 1][i + 1] != a[i][i]: return None
            rebuilt[i + 1][i + 1] = a[i][i]; rebuilt[i][i + 1] = b
            out.append((a[i][i][0], a[i][i][1], e * e + e * abs(b[0]))); i += 2
        else:
            out.append((a[i][i][0], a[i][i][1], e * e)); i += 1
    if any(rebuilt[i][j] != a[i][j] for i in range(n) for j in range(n)): return None
    return tuple(sorted(set(out)))


def _check(ds):
    need(type(ds) is tuple and 1 <= len(ds) <= MAX_DISKS and len(set(ds)) == len(ds), 'UNION_DISKS')
    for d in ds: need(type(d) is tuple and len(d) == 3 and all(type(v) is F for v in d) and d[2] > 0, 'UNION_DISK')


def _box(box):
    need(type(box) is tuple and len(box) == 4 and all(type(v) is F for v in box) and box[0] < box[1] and box[2] < box[3], 'UNION_BOX')
    return box


# ---- exact geometry -------------------------------------------------------------------------

def _in(x, y, d): return (x - d[0]) ** 2 + (y - d[1]) ** 2 <= d[2]


def _gap(box, d):
    """Squared distance from the centre to the box, minus r^2: > 0 disjoint, = 0 touching."""
    dx = max(box[0] - d[0], F(0), d[0] - box[1]); dy = max(box[2] - d[1], F(0), d[1] - box[3])
    return dx * dx + dy * dy - d[2]


def _corners(b): return ((b[0], b[2]), (b[0], b[3]), (b[1], b[2]), (b[1], b[3]))


def _in_one(box, ds):
    c = _corners(box)
    return any(all(_in(x, y, d) for x, y in c) for d in ds)


def _halves(b):
    if b[1] - b[0] >= b[3] - b[2]:
        m = (b[0] + b[1]) / 2; return (b[0], m, b[2], b[3]), (m, b[1], b[2], b[3])
    m = (b[2] + b[3]) / 2; return (b[0], b[1], b[2], m), (b[0], b[1], m, b[3])


def cover(box, ds, limit=COVER_LIMIT):
    """Is the closed box inside the closed union of the disks?
    ('COVERED', pieces), ('OPEN', (x, y)) with a point of the box outside every disk, or
    ('UNDECIDED', None) when `limit` boxes were examined without a decision."""
    _box(box); _check(ds); need(type(limit) is int and 1 <= limit <= 1 << 20, 'UNION_LIMIT')
    queue = deque([box]); pieces = seen = 0
    while queue:
        b = queue.popleft(); seen += 1
        if seen > limit: return 'UNDECIDED', None
        for x, y in _corners(b):
            if not any(_in(x, y, d) for d in ds): return 'OPEN', (x, y)
        if _in_one(b, ds): pieces += 1
        else: queue.extend(_halves(b))
    return 'COVERED', pieces


def classify(box, ds, limit=COVER_LIMIT):
    """Class of the closed box against the closed union S of the disks.
    INSIDE_ONE    in one disk
    INSIDE_JOINT  in S, in no single disk
    OUTSIDE       disjoint from S
    TOUCH         meets S in measure zero only
    CROSSING      positive area inside S and positive area outside
    UNDECIDED     positive area inside; the cover search ended at its limit"""
    _box(box); _check(ds)
    if _in_one(box, ds): return 'INSIDE_ONE'
    gaps = [_gap(box, d) for d in ds]
    if all(g > 0 for g in gaps): return 'OUTSIDE'
    if all(g >= 0 for g in gaps): return 'TOUCH'
    v = cover(box, ds, limit)[0]
    return 'INSIDE_JOINT' if v == 'COVERED' else 'CROSSING' if v == 'OPEN' else 'UNDECIDED'


# ---- audit of certified engine cells --------------------------------------------------------

def audit(claim, cells, limit=COVER_LIMIT):
    """Every certified cell of one engine result against the complete classes.

    violations         an INSIDE cell that is not INSIDE_ONE or INSIDE_JOINT (UNDECIDED apart), or
                       an OUTSIDE cell that shares positive area with the union
    boundary_contacts  OUTSIDE cells that meet the union in measure zero
    undecided          INSIDE cells whose cover search ended at its limit (neither confirmed nor refuted)
    certified          number and area of the INSIDE cells by class; INSIDE_JOINT is the case the
                       a17g2b oracle could not decide
    unknown_by_class   area of the UNKNOWN cells by class; INSIDE_ONE, INSIDE_JOINT and OUTSIDE there
                       are cells a sharper certificate could have decided on the same leaves
    classes            the class of every cell, in the order of `cells`"""
    q = parse(claim); ds = disks(claim); need(ds is not None, 'UNION_MODEL_NOT_COVERED')
    En.partition(claim, cells); total = area(q.domain)
    tagged = {t: F(0) for t in En.TAGS}; unknown = {c: F(0) for c in CLASSES}; ideal = {c: F(0) for c in CLASSES}
    certified = {c: dict(cells=0, area=F(0)) for c in ('INSIDE_ONE', 'INSIDE_JOINT')}
    violations = []; contacts = []; undecided = []; classes = []
    for i, c in enumerate(cells):
        box = tuple(F(v) for v in c['box']); k = classify(box, ds, limit); a = area(box); classes.append(k)
        tagged[c['tag']] += a; ideal[k] += a
        if c['tag'] == 'INSIDE':
            if k in certified: certified[k]['cells'] += 1; certified[k]['area'] += a
            elif k == 'UNDECIDED': undecided.append(i)
            else: violations.append(dict(index=i, box=c['box'], tag='INSIDE', oracle=k))
        elif c['tag'] == 'OUTSIDE':
            if k == 'TOUCH': contacts.append(dict(index=i, box=c['box']))
            elif k != 'OUTSIDE': violations.append(dict(index=i, box=c['box'], tag='OUTSIDE', oracle=k))
        else: unknown[k] += a
    lo, hi = tagged['INSIDE'], total - tagged['OUTSIDE']
    best = ideal['INSIDE_ONE'] + ideal['INSIDE_JOINT'], total - ideal['OUTSIDE']
    return dict(scope='UNION_REFERENCE_NOT_A_PROOF', disks=[[str(v) for v in d] for d in ds], overlapping=not O.disjoint_union(ds),
                violations=violations, boundary_contacts=contacts, undecided=undecided,
                certified={k: dict(cells=v['cells'], area=str(v['area'])) for k, v in certified.items()},
                interval=[str(lo), str(hi)], width=str(hi - lo),
                ideal_interval=[str(best[0]), str(best[1])], ideal_width=str(best[1] - best[0]),
                ideal_complete=ideal['UNDECIDED'] == 0, classes=classes,
                unknown_by_class={k: str(v) for k, v in unknown.items()})


# ---- pair witness (candidate certificate, diagonal matrices) ---------------------------------

def pair_weights(box, a, b):
    """All p in [0, 1] with p g_a + (1 - p) g_b <= 0 at the four corners, g(z) = |z - c|^2 - r^2,
    for two disks of one radius: (lo, hi), or None if there is none."""
    _box(box); _check((a, b)); need(a[2] == b[2], 'UNION_PAIR_RADIUS')
    lo, hi = F(0), F(1)
    for x, y in _corners(box):
        ga = (x - a[0]) ** 2 + (y - a[1]) ** 2 - a[2]; gb = (x - b[0]) ** 2 + (y - b[1]) ** 2 - b[2]; s = ga - gb
        if s == 0:
            if gb > 0: return None
        elif s > 0: hi = min(hi, -gb / s)
        else: lo = max(lo, -gb / s)
    return (lo, hi) if lo <= hi else None


def _simplest_square(lo, hi, steps=4096):
    """The first t >= 0 on the Stern-Brocot tree with lo <= t^2 <= hi, or None after `steps`."""
    a, b, c, d = 0, 1, 1, 0
    for _ in range(steps):
        t = F(a + c, b + d)
        if t * t < lo: a, b = t.numerator, t.denominator
        elif t * t > hi: c, d = t.numerator, t.denominator
        else: return t
    return None


def pair_witness(claim, box):
    """A VECTOR leaf on two eigenvectors of a diagonal matrix that certifies the box INSIDE, with
    the pair and the admissible weights; None if no pair has one. Checked by cg_verify.check_leaf
    before it is returned."""
    q = parse(claim); _box(box); n = q.n; e2 = q.eps * q.eps
    need(all(q.a[i][j] == ZERO for i in range(n) for j in range(n) if i != j), 'UNION_NOT_DIAGONAL')
    for i in range(n):
        for j in range(i + 1, n):
            if q.a[i][i] == q.a[j][j]: continue
            w = pair_weights(box, (*q.a[i][i], e2), (*q.a[j][j], e2))
            if w is None: continue
            lo, hi = w
            if hi == 1: s, t = F(1), F(0)
            elif lo == 0: s, t = F(0), F(1)
            else:
                s = _simplest_square(lo / (1 - lo), hi / (1 - hi)); t = F(1)
                if s is None: continue
            v = [['0', '0'] for _ in range(n)]; v[i] = [str(s), '0']; v[j] = [str(t), '0']
            leaf = dict(tag='INSIDE', method='VECTOR', witness=v)
            need(V.check_leaf(q, box, leaf) == 'INSIDE', 'UNION_WITNESS_REJECTED')
            return dict(leaf=leaf, pair=[i, j], weights=[str(lo), str(hi)])
    return None


# ---- closed form for pairwise overlap -------------------------------------------------------

def _apart(a, b):
    """The two disks share no positive area: d >= r1 + r2."""
    s = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 - a[2] - b[2]
    return s >= 0 and s * s >= 4 * a[2] * b[2]


def _within(a, b):
    """Disk a lies in disk b: d + r_a <= r_b."""
    s = a[2] + b[2] - (a[0] - b[0]) ** 2 - (a[1] - b[1]) ** 2
    return a[2] <= b[2] and s >= 0 and s * s >= 4 * a[2] * b[2]


def common_area_zero(a, b, c, limit=COVER_LIMIT):
    """Do three disks share no positive area? True: proved (every box of a subdivision of a
    bounding box meets one of them in measure zero at most). False: a box lies in all three.
    None: undecided at the limit (for example three circles through one point)."""
    ds = (a, b, c); _check(ds); need(type(limit) is int and 1 <= limit <= 1 << 20, 'UNION_LIMIT')
    s = min(ds, key=lambda d: d[2]); r = I.root(s[2], 32)[1]
    queue = deque([(s[0] - r, s[0] + r, s[1] - r, s[1] + r)]); seen = 0
    while queue:
        b = queue.popleft(); seen += 1
        if seen > limit: return None
        if any(_gap(b, d) >= 0 for d in ds): continue
        if all(_in(x, y, d) for d in ds for x, y in _corners(b)): return False
        queue.extend(_halves(b))
    return True


def _rational_root(x):
    """The exact square root of a non-negative rational, or None if it is irrational."""
    p, q = isqrt(x.numerator), isqrt(x.denominator)
    return F(p, q) if p * p == x.numerator and q * q == x.denominator else None


def _kit(name, bits):
    """(pi enclosure, signed half-plane area H(t, r2)) from one of two unrelated code bases.
    H(t, r2) encloses |disk(0, r) n {u > t}| for -r < t < r."""
    need(name in KITS, 'UNION_KIT')
    if name == 'independent':
        p = I.pi_enclosure(bits); return p, lambda t, r2: I.half_plane(t, r2, p, bits)
    p = O.pi_bounds(bits)
    def h(t, r2):
        if t >= 0: return O.cap_bounds(t, r2, bits)
        c = O.cap_bounds(-t, r2, bits); return r2 * p[0] - c[1], r2 * p[1] - c[0]
    return p, h


def lens(a, b, kit='independent', bits=200):
    """Enclosure of |disk a n disk b| for two disks whose circles cross properly and whose centre
    distance is rational; None otherwise."""
    d2 = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
    if _apart(a, b) or _within(a, b) or _within(b, a): return None
    d = _rational_root(d2)
    if d is None: return None
    _, h = _kit(kit, bits); t1 = (d2 + a[2] - b[2]) / (2 * d); t2 = d - t1
    need(t1 * t1 < a[2] and t2 * t2 < b[2], 'UNION_LENS_GEOMETRY')
    u, v = h(t1, a[2]), h(t2, b[2])
    return u[0] + v[0], u[1] + v[1]


def lens_union(ds, domain, kit='independent', bits=200, limit=COVER_LIMIT):
    """Enclosure (lo, hi) of |union of the disks n domain|, or None if the geometry is not covered.
    Covered: after dropping disks that lie in another disk, every disk lies in the domain, every
    overlapping pair has a rational centre distance, and no three disks share positive area."""
    _check(ds); dom = _box(domain); need(type(bits) is int and 64 <= bits <= 512, 'UNION_BITS')
    keep = tuple(d for d in ds if not any(e != d and _within(d, e) for e in ds))
    for cx, cy, r2 in keep:
        for s in (cx - dom[0], dom[1] - cx, cy - dom[2], dom[3] - cy):
            if s < 0 or s * s < r2: return None
    pairs = [(i, j) for i in range(len(keep)) for j in range(i + 1, len(keep)) if not _apart(keep[i], keep[j])]
    near = {i: {j for p in pairs for j in p if i in p and j != i} for i in range(len(keep))}
    for i, j in pairs:
        for k in sorted(near[i] & near[j]):
            if k > j and common_area_zero(keep[i], keep[j], keep[k], limit) is not True: return None
    p, _ = _kit(kit, bits); lo = sum((d[2] for d in keep), F(0)) * p[0]; hi = sum((d[2] for d in keep), F(0)) * p[1]
    for i, j in pairs:
        v = lens(keep[i], keep[j], kit, bits)
        if v is None: return None
        lo -= v[1]; hi -= v[0]
    need(0 <= lo <= hi, 'UNION_LENS_ORDER')
    return lo, hi
