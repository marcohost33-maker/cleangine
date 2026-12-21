"""A17g2e: rational area enclosure of a union of disks, overlaps allowed, clipped by a rectangle.

Method (CG-F72): cut the rectangle into vertical strips. Over one strip [a, b] the vertical section
of a disk is widest at the x nearest to its centre and narrowest at the farthest one. The section
at the farthest x (root rounded down) lies in every section over the strip; the section at the
nearest x (root rounded up) contains every section. Both inclusions survive the union over all
disks and the clipping, so (b - a) times the two union lengths encloses the area over the strip,
however the disks overlap. The strip with the largest gap is bisected next (CG-M58).

The enclosure holds after every step; the budget only decides how narrow it gets. The width
shrinks slowly (square-root behaviour at the vertical tangents), so for disks without positive
overlap a17g2e_rectangle is far sharper.

A reference for checking engine cells, not a proof kernel of the engine. Exact rationals only.
"""
from fractions import Fraction as F
import heapq
import a17g2b_oracle as O
import a17g2e_rectangle as R
from cg_contract import need, parse

MAX_DISKS = 64
MAX_LEAVES = 32768


def _union_length(sections, bottom, top):
    """Length of the union of the intervals `sections`, clipped to [bottom, top]."""
    end = bottom; total = F(0)
    for l, h in sorted((max(l, bottom), min(h, top)) for l, h in sections):
        if h > l and h > end: total += h - max(l, end); end = h
    return total


def _strip(ds, a, b, bottom, top, bits):
    """Enclosure of the area over the strip a <= x <= b."""
    inner, outer = [], []
    for cx, cy, r2 in ds:
        near = max(a - cx, cx - b, F(0)); far = max(abs(a - cx), abs(b - cx))
        if near * near >= r2: continue              # no section of positive length over the open strip
        h = O.sqrt_bounds(r2 - near * near, bits)[1]; outer.append((cy - h, cy + h))
        if far * far < r2:
            h = O.sqrt_bounds(r2 - far * far, bits)[0]; inner.append((cy - h, cy + h))
    return (b - a) * _union_length(inner, bottom, top), (b - a) * _union_length(outer, bottom, top)


def _support(ds, box, bits):
    """The rectangle cut down to the bounding box of the given disks (radii rounded up). Every disk
    in ds must share positive area with the rectangle; then the result has positive area too."""
    r = {r2: O.sqrt_bounds(r2, bits)[1] for _, _, r2 in ds}
    return (max(box[0], min(x - r[q] for x, _, q in ds)), min(box[1], max(x + r[q] for x, _, q in ds)),
            max(box[2], min(y - r[q] for _, y, q in ds)), min(box[3], max(y + r[q] for _, y, q in ds)))


def enclose(disks, domain, *, target_width=F(1, 100), max_leaves=4096, bits=64, clip_support=False):
    """Rationals lower <= |union of disks cap rectangle| <= upper, for disks (cx, cy, r^2).

    status TARGET_REACHED: upper - lower <= target_width. BUDGET_EXHAUSTED: max_leaves strips were
    not enough; the bounds are valid, only wider. At most 2 * max_leaves - 1 strips are evaluated.
    That bounds the number of steps, not CPU time or memory.

    clip_support drops disks that share no positive area with the rectangle and starts from the
    bounding box of the others. It helps when the disks fill a small part of the domain. The cuts
    then lie elsewhere, so at equal budget the result can also be slightly wider."""
    need(type(disks) in (list, tuple) and len(disks) <= MAX_DISKS, 'OVERLAP_DISKS')
    ds = sorted(set(map(R.disk, disks))); box = R.rectangle(domain)
    target = R.rational(target_width); need(target > 0, 'OVERLAP_TARGET')
    need(type(max_leaves) is int and 1 <= max_leaves <= MAX_LEAVES, 'OVERLAP_BUDGET')
    need(type(clip_support) is bool, 'OVERLAP_CLIP_OPTION'); R.precision(bits)
    if clip_support:
        ds = [d for d in ds if not R._separated(d, box)]
        if ds: box = _support(ds, box, bits)
    x0, x1, y0, y1 = box

    def cell(a, b):
        lo, hi = _strip(ds, a, b, y0, y1, bits)
        need(0 <= lo <= hi <= (b - a) * (y1 - y0), 'OVERLAP_STRIP_INVARIANT')
        return lo - hi, a, b, lo, hi                # heap order: largest gap first, then leftmost

    heap = [cell(x0, x1)]; lo, hi = heap[0][3:]
    while hi - lo > target and len(heap) < max_leaves:
        _, a, b, l, h = heapq.heappop(heap); m = (a + b) / 2; parts = cell(a, m), cell(m, b)
        nl, nh = (sum(p[k] for p in parts) for k in (3, 4))
        need(l <= nl <= nh <= h, 'OVERLAP_REFINEMENT_INVARIANT')
        lo += nl - l; hi += nh - h
        for p in parts: heapq.heappush(heap, p)
    return dict(status='TARGET_REACHED' if hi - lo <= target else 'BUDGET_EXHAUSTED',
                lower=lo, upper=hi, width=hi - lo, target=target, leaves=len(heap),
                strip_evaluations=2 * len(heap) - 1, precision_bits=bits)


def claim_enclosure(claim, **options):
    """enclose() for the closed pseudospectrum of a claim whose matrix the a17g2b oracle covers
    (diagonal, or 2x2 Jordan form); any other matrix gives status NOT_SUPPORTED and no bounds."""
    ds = O.disks(claim)
    if ds is None: return dict(status='NOT_SUPPORTED')
    return enclose(ds, parse(claim).domain, **options)
