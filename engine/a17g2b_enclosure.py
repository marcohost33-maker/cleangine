"""A17g2b independent nested-set enclosure on stored engine cells.

A second implementation of what a17g_adaptive.evaluate and compare_rounds compute when every
source has the same matrix and domain, written without their code. It differs on purpose:

  * coordinate compression over all box edges instead of the uniform dyadic raster of
    a17c_sweep.grid (works for any rectangular tiling, not only dyadic trees),
  * the order of epsilon instead of the a17e perturbation test a17g_adaptive.inclusion,
  * areas summed from exact rectangle products instead of bit counts times a unit.

Rule (one matrix A, closed sets): eps1 <= eps2 implies Lambda_eps1(A) subset Lambda_eps2(A).
INSIDE at eps1 therefore holds at every eps >= eps1, OUTSIDE at eps2 at every eps <= eps2.
The result is conditional on the stored classifications; it checks no certificate.
"""
from bisect import bisect_left
from fractions import Fraction as F
from cg_contract import need, parse, area

TAGS = ('INSIDE', 'OUTSIDE', 'UNKNOWN')
MAX_OBSERVATIONS = 12


def _boxes(claim, cells):
    q = parse(claim); dom = q.domain; out = []
    need(type(cells) is list and len(cells) >= 1, 'ENCLOSURE_CELLS')
    for c in cells:
        need(type(c) is dict and c.get('tag') in TAGS and type(c.get('box')) is list and len(c['box']) == 4
             and all(type(v) is str for v in c['box']), 'ENCLOSURE_CELL')
        b = tuple(F(v) for v in c['box'])
        need(dom[0] <= b[0] < b[1] <= dom[1] and dom[2] <= b[2] < b[3] <= dom[3], 'ENCLOSURE_CELL_DOMAIN')
        out.append((b, c['tag']))
    return q, out


def _axes(domain, boxes):
    xs = sorted({domain[0], domain[1], *(v for b, _ in boxes for v in b[:2])})
    ys = sorted({domain[2], domain[3], *(v for b, _ in boxes for v in b[2:])})
    return xs, ys


def _labels(boxes, xs, ys):
    """Tag of every elementary rectangle of the compressed grid; fails on overlap and gaps."""
    g = [[None] * (len(ys) - 1) for _ in range(len(xs) - 1)]
    for b, t in boxes:
        i0, i1, j0, j1 = bisect_left(xs, b[0]), bisect_left(xs, b[1]), bisect_left(ys, b[2]), bisect_left(ys, b[3])
        need(xs[i0] == b[0] and xs[i1] == b[1] and ys[j0] == b[2] and ys[j1] == b[3], 'ENCLOSURE_AXIS')
        for i in range(i0, i1):
            col = g[i]
            for j in range(j0, j1):
                need(col[j] is None, 'ENCLOSURE_OVERLAP'); col[j] = t
    need(all(v is not None for col in g for v in col), 'ENCLOSURE_GAP')
    return g


def partition(claim, cells):
    """True if the cells tile the claim domain exactly; raises otherwise."""
    q, boxes = _boxes(claim, cells); xs, ys = _axes(q.domain, boxes); _labels(boxes, xs, ys)
    return True


def combine(observations, target):
    """Enclosure [L, U] of |Lambda_target(A) intersect domain| from stored results of one matrix.

    observations: list of (claim, cells); every claim has the same matrix and domain.
    Raises on a different model, a broken tiling, or two results that contradict nesting."""
    need(type(observations) in (list, tuple) and 1 <= len(observations) <= MAX_OBSERVATIONS, 'ENCLOSURE_COUNT')
    t = F(target) if type(target) in (str, int) else target
    need(type(t) is F and t >= 0, 'ENCLOSURE_TARGET')
    parsed = [_boxes(c, cells) for c, cells in observations]
    q0 = parsed[0][0]
    need(all(q.a == q0.a and q.domain == q0.domain for q, _ in parsed), 'ENCLOSURE_DIFFERENT_MODEL')
    xs, ys = _axes(q0.domain, [b for _, boxes in parsed for b in boxes])
    grids = [_labels(boxes, xs, ys) for _, boxes in parsed]; eps = [q.eps for q, _ in parsed]
    cols, rows = len(xs) - 1, len(ys) - 1
    for a in range(len(grids)):
        for b in range(len(grids)):
            if eps[a] <= eps[b]:
                need(not any(grids[a][i][j] == 'INSIDE' and grids[b][i][j] == 'OUTSIDE'
                             for i in range(cols) for j in range(rows)), 'ENCLOSURE_NESTING_CONTRADICTION')
    up = [k for k in range(len(grids)) if eps[k] <= t]; down = [k for k in range(len(grids)) if eps[k] >= t]
    inside = outside = F(0)
    for i in range(cols):
        w = xs[i + 1] - xs[i]
        for j in range(rows):
            a = w * (ys[j + 1] - ys[j])
            # disjoint: an INSIDE at eps_k <= t and an OUTSIDE at eps_m >= t were rejected above
            inside += a * any(grids[k][i][j] == 'INSIDE' for k in up); outside += a * any(grids[k][i][j] == 'OUTSIDE' for k in down)
    total = area(q0.domain)
    return dict(interval=[str(inside), str(total - outside)], width=str(total - outside - inside),
                inside_from=sorted(str(eps[k]) for k in up), outside_from=sorted(str(eps[k]) for k in down))


def round_gain(sources, candidate, target=None):
    """Before/after enclosure at the candidate epsilon, as a17g_adaptive.compare_rounds reports it."""
    t = parse(candidate[0]).eps if target is None else target
    before = combine(list(sources), t); after = combine(list(sources) + [candidate], t)
    l, u = map(F, before['interval']); L, U = map(F, after['interval'])
    need(l <= L <= U <= u, 'ENCLOSURE_NONMONOTONE')
    return dict(before=before['interval'], after=after['interval'], observed_width_reduction=str((u - l) - (U - L)))
