"""A17g2g, post-hoc addition: what a VECTOR certificate can reach, cell by cell.

Written after the held-out runs were analysed. It needs no engine run and tests no registered
hypothesis; it explains the slack those runs left. For one box it asks whether ANY vector
certifies the box INSIDE and gives an exact witness with either answer (or UNDECIDED):

  VECTOR  a rational vector, accepted by cg_verify.check_leaf
  NONE    a rational point p of the box at which cg_verify.point_pd proves that no vector exists

One vector, one disk (CG-F89). For |v| = 1 and c = v*Av,
    |(zI - A)v|^2 = |z - c|^2 + (|Av|^2 - |c|^2),
so v certifies exactly the closed disk with centre c in the numerical range of A and squared
radius eps^2 - (|Av|^2 - |v*Av|^2) <= eps^2.

The obstruction (CG-F90). Put weights w_k >= 0, sum 1, on the corners z_k, p = sum w_k z_k. Then
    sum_k w_k |(z_k I - A)v|^2 = |(pI - A)v|^2 + s(p),   s(p) = (px-x0)(x1-px) + (py-y0)(y1-py),
because a coordinate with only two values has a variance fixed by its mean. If v certifies the box,
the left side is <= eps^2. Hence sigma_min(pI - A)^2 + s(p) > eps^2 at one p of the box excludes
every vector; at the centre s is the squared half-diagonal.

Nothing is lost (CG-F90, converse). The four corner forms are combinations of the identity and the
three Hermitian forms Re A, Im A, A*A, whose joint numerical range is convex for n >= 3 (Au-Yeung
and Poon 1979). By minimax a vector exists iff no p excludes it. For n = 2 the same holds when A is
normal (the range is a segment); for other n = 2 matrices only the two exact answers count. The
converse is cited, not proved here, and no answer below depends on it: it only says that UNDECIDED
is a failure of the search or a case of equality, not a third kind of box.

Floating point proposes, exact arithmetic decides: a bad proposal can only cost an answer.
"""
import argparse, json, random
from fractions import Fraction as F
from math import sqrt
from pathlib import Path
from cg_contract import need, parse, area, canonical, sha
import a17g2g_union as U
import cg_generate as Gn
import cg_verify as V

SCHEMA = 'cg-a17g2g-ceiling-v1'
DENOMINATORS = (1, 2, 4, 8, 16, 64, 1 << 10, 1 << 20, 1 << 32)
GOLDEN = (sqrt(5) - 1) / 2
SEARCH = 36              # golden-section steps per axis
PIECES = 256
SEED, MATRICES = 20261222, 80
SLACK = ('INSIDE_ONE', 'INSIDE_JOINT', 'OUTSIDE')


# ---- exact side -----------------------------------------------------------------------------

def spread(box, p):
    """Variance of the corners under any weights with mean p."""
    return (p[0] - box[0]) * (box[1] - p[0]) + (p[1] - box[2]) * (box[3] - p[1])


def excludes(q, box, p):
    """Does the point p of the box prove that no vector certifies the box? Exact."""
    need(type(p) is tuple and len(p) == 2 and all(type(x) is F for x in p) and box[0] <= p[0] <= box[1] and box[2] <= p[1] <= box[3], 'CEILING_POINT')
    return V.point_pd(q, p, -spread(box, p))


def certifies(q, box, v):
    """The VECTOR leaf of the rational vector v if the delivered leaf check accepts it, else None."""
    if all(x == 0 for z in v for x in z): return None
    leaf = dict(tag='INSIDE', method='VECTOR', witness=[[str(x) for x in z] for z in v])
    try: V.check_leaf(q, box, leaf)
    except ValueError as e:
        if str(e) != 'FALSE_VECTOR': raise
        return None
    return leaf


# ---- proposals, floating point --------------------------------------------------------------

def _eigen(h):
    """Eigenvalues ascending and vectors of a small Hermitian matrix, cyclic complex Jacobi."""
    n = len(h); a = [r[:] for r in h]; u = [[complex(i == j) for j in range(n)] for i in range(n)]
    size = sqrt(sum(abs(x) ** 2 for r in a for x in r))                      # thresholds relative to the matrix
    for _ in range(30):
        if sqrt(sum(abs(a[i][j]) ** 2 for i in range(n) for j in range(i))) <= 1e-15 * size: break
        for i in range(n):
            for j in range(i + 1, n):
                m = abs(a[i][j])
                if m <= 1e-18 * size: continue
                f = a[i][j] / m; k = (a[j][j].real - a[i][i].real) / (2 * m)
                t = (1 if k >= 0 else -1) / (abs(k) + sqrt(k * k + 1)); c = 1 / sqrt(t * t + 1); s = t * c
                for r in (a, u):
                    for row in r: x, y = row[i], row[j]; row[i], row[j] = c * x - s * f.conjugate() * y, s * x + c * f.conjugate() * y
                x, y = a[i], a[j]
                a[i], a[j] = [c * g - s * f * e for g, e in zip(x, y)], [s * g + c * f * e for g, e in zip(x, y)]
    o = sorted(range(n), key=lambda i: a[i][i].real)
    return [a[i][i].real for i in o], [[u[k][i] for k in range(n)] for i in o]


def _model(q, box):
    """p -> spectrum of (pI - A)*(pI - A) + s(p) I, whose smallest eigenvalue is concave in p."""
    a = [[complex(float(x), float(y)) for x, y in row] for row in q.a]; n = q.n; b = [float(x) for x in box]
    def at(x, y):
        z = complex(x, y); m = [[(z if i == j else 0) - a[i][j] for j in range(n)] for i in range(n)]; s = spread(b, (x, y))
        return _eigen([[sum(m[k][i].conjugate() * m[k][j] for k in range(n)) + (s if i == j else 0) for j in range(n)] for i in range(n)])
    def worst(v):
        t = sum(abs(x) ** 2 for x in v)
        return max(sum(abs(complex(*z) * v[i] - sum(a[i][j] * v[j] for j in range(n))) ** 2 for i in range(n)) for z in U._corners(b)) / t
    return b, at, worst


def _golden(f, lo, hi):
    x, y = hi - GOLDEN * (hi - lo), lo + GOLDEN * (hi - lo); fx, fy = f(x), f(y)
    for _ in range(SEARCH):
        if fx >= fy: hi, y, fy = y, x, fx; x = hi - GOLDEN * (hi - lo); fx = f(x)
        else: lo, x, fx = x, y, fy; y = lo + GOLDEN * (hi - lo); fy = f(y)
    return (lo + hi) / 2


def _mixtures(e, steps=16):
    """Vectors of the span of the two lowest eigenvectors, by weight and phase."""
    phases = (1, -1, 1j, -1j); yield e[0]
    if len(e) == 1: return
    for k in range(1, steps + 1):
        s, c = sqrt(k / steps), sqrt(1 - k / steps)
        for f in phases: yield [c * x + s * f * y for x, y in zip(e[0], e[1])]


def _cluster(e, worst, tol=1e-4):
    """The best vector of the span of all eigenvectors whose value is within tol of the lowest (relative
    to the largest): steps in random directions with a fixed seed, because the worst corner has kinks
    at which steps along the axes get stuck. Needed where eigenvalues meet, for example at the common
    point of three circles."""
    top = [v for l, v in zip(*e) if l - e[0][0] <= tol * abs(e[0][-1])]; k = len(top)
    if k < 2: return None
    g = random.Random(0)
    mix = lambda w: [sum(c * v[i] for c, v in zip(w, top)) for i in range(len(top[0]))]; f = lambda w: worst(mix(w))
    w = [1.0] + [0.0] * (k - 1); best = f(w); step = 0.5
    while step > 1e-7:
        new = min(([x + step * complex(g.gauss(0, 1), g.gauss(0, 1)) for x in w] for _ in range(8 * k)), key=f)
        if f(new) < best * (1 - 1e-12): w, best = new, f(new)
        else: step /= 2
    return mix(w)


def _rationals(v):
    m = max(v, key=abs); w = [x / m for x in v]
    for d in DENOMINATORS: yield [(F(x.real).limit_denominator(d), F(x.imag).limit_denominator(d)) for x in w]


def _first(q, box, v): return next((leaf for leaf in (certifies(q, box, w) for w in _rationals(v)) if leaf is not None), None)


# ---- decision -------------------------------------------------------------------------------

def decide(claim, box):
    """('VECTOR', leaf), ('NONE', point) or ('UNDECIDED', None) for one closed box."""
    q = parse(claim); U._box(box); mid = ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2)
    if excludes(q, box, mid): return 'NONE', mid
    b, at, worst = _model(q, box); low = lambda x, y: at(x, y)[0][0]
    row = lambda x: _golden(lambda y: low(x, y), b[2], b[3]); x = _golden(lambda x: low(x, row(x)), b[0], b[1]); y = row(x)
    for d in DENOMINATORS[4:]:
        p = tuple(min(max(F(t).limit_denominator(d), lo), hi) for t, lo, hi in ((x, box[0], box[1]), (y, box[2], box[3])))
        if excludes(q, box, p): return 'NONE', p
    e = at(x, y); leaf = _first(q, box, min(_mixtures(e[1]), key=worst))
    if leaf is None:
        v = _cluster(e, worst); leaf = None if v is None else _first(q, box, v)
    return ('UNDECIDED', None) if leaf is None else ('VECTOR', leaf)


def centre(claim, box):
    """The cheap proposals, without a search over p: the lowest eigenvector at the centre of the box,
    then the best mixture of the two lowest. ('EIGENVECTOR' | 'MIXTURE', leaf) or (None, None)."""
    q = parse(claim); U._box(box); b, at, worst = _model(q, box); e = at((b[0] + b[1]) / 2, (b[2] + b[3]) / 2)[1]
    for name, v in (('EIGENVECTOR', e[0]), ('MIXTURE', min(_mixtures(e), key=worst))):
        leaf = _first(q, box, v)
        if leaf is not None: return name, leaf
    return None, None


def pieces(claim, box, limit=PIECES):
    """Number of boxes after bisecting (longer side first) until the delivered classifier decides
    every piece with one tag, as (tag, count); None at the limit or when the tags differ."""
    q = parse(claim); U._box(box); todo = [box]; n = seen = 0; tag = None
    while todo:
        b = todo.pop(); seen += 1
        if seen > limit: return None
        t = Gn.classify(q, b)['tag']
        if t == 'UNKNOWN': todo.extend(U._halves(b)); continue
        if tag not in (None, t): return None
        tag = t; n += 1
    return tag, n


# ---- application to the stored held-out partitions ------------------------------------------

def analysed(rows): return [r for r in rows if r['status'] == 'COMPLETE' and 'analysis_error' not in r]


def distinct(rows):
    """One row per (model, domain, partition) of the analysed runs: a larger profile often returns the
    same cells. Runs that did not complete or were not analysed carry no cells to count."""
    seen = {}
    for r in analysed(rows): seen.setdefault((r['model'], tuple(r['domain']), sha(canonical(r['cells']))), r)
    return list(seen.values())


def analyse(rows):
    """Every slack cell of the distinct partitions, each box of a model once."""
    out = {}
    for r in distinct(rows):
        for c, k in zip(r['cells'], r['audit']['classes']):
            key = r['model'], tuple(c['box'])
            if c['tag'] != 'UNKNOWN' or k not in SLACK or key in out: continue
            box = tuple(F(x) for x in c['box']); got = pieces(r['claim'], box)
            row = dict(model=r['model'], domain=r['domain'], box=c['box'], area=str(area(box)), oracle=k, pieces=None if got is None else list(got))
            if k != 'OUTSIDE':
                a, w = decide(r['claim'], box); row['answer'] = a
                if a == 'VECTOR': row['leaf'] = w; row['centre'] = centre(r['claim'], box)[0]
                if a == 'NONE': row['point'] = [str(x) for x in w]
            out[key] = row
    return list(out.values())


def summary(cells):
    s = {}
    for c in cells:
        t = s.setdefault(c['model'], {}).setdefault(c['oracle'] + ':' + c.get('answer', 'NOT_APPLICABLE'), dict(cells=0, area=F(0), pieces=[]))
        t['cells'] += 1; t['area'] += F(c['area']); t['pieces'].append(None if c['pieces'] is None else c['pieces'][1])
    return {m: {k: dict(cells=t['cells'], area=str(t['area']), pieces=sorted(t['pieces'], key=lambda n: (n is None, n))) for k, t in v.items()} for m, v in s.items()}


def dense(seed, matrices, boxes=6):
    """Random dense complex matrices (n = 3, 4; no reference exists): how often does the delivered
    classifier leave a box UNKNOWN that a vector certifies? Boxes are drawn, not engine leaves."""
    g = random.Random(seed); count = {}; f = lambda k, d: F(g.randint(-k, k), d)
    for _ in range(matrices):
        n = g.choice((3, 4)); m = [[[str(f(8, 8)), str(f(8, 8))] for _ in range(n)] for _ in range(n)]
        c = dict(schema='cg-a3-claim-v1', matrix=m, epsilon='1', domain=['-4', '4', '-4', '4'], depth=6, budget=64, target_unknown='1/3')
        for _ in range(boxes):
            w = F(1, g.choice((1, 2, 4, 8))); x, y = f(32, 16), f(32, 16); b = (x, x + w, y, y + w); t = Gn.classify(parse(c), b)['tag']; a = decide(c, b)[0]
            need(not (t == 'INSIDE' and a == 'NONE' or t == 'OUTSIDE' and a == 'VECTOR'), 'CEILING_CONTRADICTION')
            k = f'{t}:{a}' + (f':{centre(c, b)[0]}' if (t, a) == ('UNKNOWN', 'VECTOR') else ''); count[k] = count.get(k, 0) + 1
    return dict(seed=seed, matrices=matrices, boxes=matrices * boxes, count=dict(sorted(count.items())))


def main():
    a = argparse.ArgumentParser(description='Vector ceiling of the stored held-out slack cells (post-hoc)')
    a.add_argument('--heldout', type=Path, required=True); a.add_argument('--out', type=Path, required=True); a = a.parse_args()
    raw = a.heldout.read_bytes(); x = json.loads(raw); need(x['part'] == 'heldout', 'CEILING_INPUT'); cells = analyse(x['rows'])
    r = dict(schema=SCHEMA, status='POST_HOC_EXPLANATION_NOT_A_REGISTERED_RESULT', release='HOLD', heldout_sha256=sha(raw),
             runs=len(x['rows']), skipped_runs=len(x['rows']) - len(analysed(x['rows'])), distinct_partitions=len(distinct(x['rows'])), cells=cells, summary=summary(cells), dense=dense(SEED, MATRICES))
    with a.out.open('x') as f: f.write(json.dumps(r, indent=1, sort_keys=True) + '\n')
    print(json.dumps(r['summary'], indent=1))


if __name__ == '__main__': main()
