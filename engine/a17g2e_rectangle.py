"""A17g2e: rational area enclosure of a disk clipped by an axis-parallel rectangle.

a17g2b_oracle.disk_area_bounds covers a disk that crosses at most one edge of the domain. This
module covers every position of one disk against the rectangle (corners, several edges, disk larger
than the rectangle) and hence every union of disks without positive overlap (CG-F71). Overlapping
disks are the subject of a17g2e_overlap.

Method: the signed corner function G(x, y) = area(disk(0, r) cap [0, x] x [0, y]) with orientation
gives area(disk cap [x0, x1] x [y0, y1]) = G(x1, y1) + G(x0, y0) - G(x1, y0) - G(x0, y1). In one
quadrant G is the rectangle itself if the corner lies in the disk, otherwise the quarter disk
minus the half caps beyond x and beyond y; those two half caps do not overlap, because the corner
is not in the interior of the disk. Caps and pi come from the frozen a17g2b oracle.

A reference for checking engine cells, not a proof kernel of the engine. Exact rationals only.
"""
from fractions import Fraction as F
from math import gcd
import a17g2b_oracle as O
from cg_contract import need, parse

MAX_BITS = 1024          # numerator and denominator of every input number


def rational(v, reason='RATIONAL_ARGUMENT'):
    """int, or Fraction in lowest terms with built-in int parts and positive denominator, as
    Fraction; everything else is refused.

    The type Fraction alone guarantees none of this, because Fraction(x) copies the parts of a foreign
    numbers.Rational x unchecked. Fixed-width integers wrap silently instead of growing, a negative
    denominator reverses comparisons, and Fraction compares for equality part by part, so 2/4 differs
    from 1/2 and 0/5 from 0."""
    need(type(v) is int or type(v) is F and type(v.numerator) is int and type(v.denominator) is int, reason)
    need(max(v.numerator.bit_length(), v.denominator.bit_length()) <= MAX_BITS, 'RATIONAL_RANGE')
    need(v.denominator > 0 and gcd(v.numerator, v.denominator) == 1, 'RATIONAL_NONCANONICAL')
    return F(v)


def rectangle(domain):
    """(x0, x1, y0, y1) as Fractions with x0 < x1 and y0 < y1."""
    need(type(domain) in (list, tuple) and len(domain) == 4, 'RECTANGLE_DOMAIN')
    x0, x1, y0, y1 = (rational(v) for v in domain)
    need(x0 < x1 and y0 < y1, 'RECTANGLE_DOMAIN')
    return x0, x1, y0, y1


def disk(d):
    """(cx, cy, r^2) as Fractions with r^2 >= 0."""
    need(type(d) in (list, tuple) and len(d) == 3, 'DISK_SHAPE')
    cx, cy, r2 = (rational(v) for v in d)
    need(r2 >= 0, 'DISK_RADIUS')
    return cx, cy, r2


def precision(bits):
    need(type(bits) is int and 32 <= bits <= 512, 'PRECISION_BITS')
    return bits


def _separated(d, box):
    """True iff disk and rectangle share no positive area (contact included). Exact, for arguments
    that disk() and rectangle() returned."""
    return O._clamp_dist2(box, d) >= d[2]


def _corner(x, y, r2, bits):
    """Enclosure of G(x, y), the oriented area of disk(0, r) between the origin and (x, y)."""
    a, b = abs(x), abs(y)
    if a == 0 or b == 0: return F(0), F(0)
    if a * a + b * b <= r2:
        lo = hi = a * b
    else:
        plo, phi = O.pi_bounds(bits); lo, hi = r2 * plo / 4, r2 * phi / 4
        for t in (a, b):
            if t * t < r2:
                clo, chi = O.cap_bounds(t, r2, bits); lo -= chi / 2; hi -= clo / 2
    return (lo, hi) if (x < 0) == (y < 0) else (-hi, -lo)


def disk_rectangle(d, domain, bits=O.PRECISION):
    """Rationals lo <= |disk cap rectangle| <= hi for d = (cx, cy, r^2), domain = (x0, x1, y0, y1)."""
    cx, cy, r2 = d = disk(d); box = rectangle(domain); precision(bits)
    if _separated(d, box): return F(0), F(0)
    x0, x1, y0, y1 = box[0] - cx, box[1] - cx, box[2] - cy, box[3] - cy; lo = hi = F(0)
    for x, y in ((x1, y1), (x0, y0)):
        a, b = _corner(x, y, r2, bits); lo += a; hi += b
    for x, y in ((x1, y0), (x0, y1)):
        a, b = _corner(x, y, r2, bits); lo -= b; hi -= a
    lo, hi = max(F(0), lo), min((x1 - x0) * (y1 - y0), hi)
    need(lo <= hi, 'RECTANGLE_ENCLOSURE')
    return lo, hi


def area_bounds(claim, bits=O.PRECISION):
    """Enclosure of |Lambda_eps cap domain|, or None if the matrix is outside the a17g2b oracle or
    two of its disks overlap in positive area."""
    ds = O.disks(claim)
    if ds is None or not O.disjoint_union(ds): return None
    dom = parse(claim).domain; b = [disk_rectangle(d, dom, bits) for d in ds]
    return sum(v[0] for v in b), sum(v[1] for v in b)
