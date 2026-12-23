"""A17g2h, post hoc: what are the cells that the better vectors leave UNKNOWN?

z -> sigma_min(z I - A) is 1-Lipschitz, so one value at the centre of a piece bounds it on the piece.
Every UNKNOWN leaf is bisected until one of three answers holds:
  CROSSING   two points of the cell lie clearly on different sides of eps: only splitting helps
  INSIDE     the whole cell lies in the pseudospectrum: slack, a certificate is missing
  OUTSIDE    the whole cell lies outside: slack, a certificate is missing
UNDECIDED is the answer when LIMIT values were not enough, or when the pieces lie on both sides but no
two values differ from eps clearly.

These are floating-point estimates with a margin, not certificates. They describe where the remaining
width comes from and decide nothing. Not registered; written after the held-out runs had started.
"""
from pathlib import Path
import argparse, json
import a17g2h_study as T
import a17g2h_vector as X
from cg_contract import F, area, parse, sha

LIMIT = 400; MARGIN = 1e-6
ANSWERS = ('CROSSING', 'INSIDE', 'OUTSIDE', 'UNDECIDED')


def sigma(a, x, y):
    """Smallest singular value of (x + iy) I - A in floating point, A as rows of (re, im)."""
    n = len(a); r = [[(x if i == j else 0.0) - a[i][j][0] for j in range(n)] for i in range(n)]; s = [[(y if i == j else 0.0) - a[i][j][1] for j in range(n)] for i in range(n)]
    hr = [[0.0] * n for _ in range(n)]; hi = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            for k in range(n): hr[i][j] += r[k][i] * r[k][j] + s[k][i] * s[k][j]; hi[i][j] += r[k][i] * s[k][j] - s[k][i] * r[k][j]
    v = X.eigen(hr, hi)[0][0]; return X.sqrt(v) if v > 0 else 0.0


def locate(a, eps, box, limit=LIMIT):
    """(answer, number of values)."""
    n = 0; low = high = False

    def value(x, y):
        nonlocal n, low, high
        n += 1; v = sigma(a, x, y); low = low or v < eps * (1 - MARGIN); high = high or v > eps * (1 + MARGIN); return v

    for x in box[:2]:
        for y in box[2:]:
            value(x, y)
            if low and high: return 'CROSSING', n
    todo = [box]; inside = outside = False                                           # sides proved for whole pieces
    while todo:
        if n >= limit: return 'UNDECIDED', n
        x, u, y, w = todo.pop(0); p, q = (x + u) / 2, (y + w) / 2; v = value(p, q); h = X.sqrt((u - p) * (u - p) + (w - q) * (w - q))
        if low and high: return 'CROSSING', n
        if v + h <= eps: inside = True; continue
        if v - h >= eps: outside = True; continue
        todo += [(x, p, y, q), (p, u, y, q), (x, p, q, w), (p, u, q, w)]
    inside, outside = inside or low, outside or high; return ('UNDECIDED' if inside and outside else 'OUTSIDE' if outside else 'INSIDE'), n


def describe(rows, mode):
    """Number and area of the UNKNOWN leaves by answer, per n and in total."""
    out = {}
    for r in rows:
        if r['runs'][mode]['status'] != 'VERIFIED': continue
        q = parse(r['claim']); a = [[(float(x), float(y)) for x, y in v] for v in q.a]; e = float(q.eps)
        for b, t in T.cells(q, r['runs'][mode]['certificate']):
            if t != 'UNKNOWN': continue
            k = locate(a, e, tuple(map(float, b)))[0]
            for g in ('all', 'n=' + str(r['n'])): c = out.setdefault(g, {x: dict(cells=0, area=F(0)) for x in ANSWERS})[k]; c['cells'] += 1; c['area'] += area(b)
    return {g: {k: dict(cells=c['cells'], area=str(c['area'])) for k, c in v.items()} for g, v in sorted(out.items())}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--rows', type=Path, required=True); p.add_argument('--out', type=Path, required=True); a = p.parse_args(argv)
    rows = T.load_rows([a.rows])[1]
    body = dict(schema='cg-a17g2h-rest-v1', release='HOLD', status='POST_HOC_FLOATING_POINT_ESTIMATE', rows=dict(file=a.rows.name, sha256=sha(a.rows.read_bytes())), limit=LIMIT, margin=MARGIN, modes={m: describe(rows, m) for m in ('delivered', 'search')})
    with a.out.open('x') as f: f.write(json.dumps(body, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__': main()
