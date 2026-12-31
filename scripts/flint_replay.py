"""Check partition certificates again with FLINT ball arithmetic (needs python-flint; ci/optional_references.txt pins it).

The engine proves a cell with a polynomial vector, a Bernstein form or a closed formula, in rational arithmetic. Here nothing
of that is used. With M(z) = zI - A and H(z) = M(z)*M(z) - eps^2 I, and balls that hold the values for all z in a cell at once:

  OUTSIDE   H is eliminated (LDL*, after a change of basis taken from the centre of the cell). If all pivots are positive,
            H(z) is positive definite for every z in the cell, so sigma_min(zI-A) > eps.
  INSIDE    v is close to the last singular vector at the centre. If |M(z)v|^2 - eps^2 |v|^2 is negative, then
            sigma_min(zI-A) < eps for every z in the cell. Any v is allowed, so v itself needs no proof.
            Where the entries of A differ by many powers of ten, no fixed v serves for a part of useful size. Then v(z) = adj(M(z))u
            is tried, with u close to the last left singular vector at the centre. M(z)v(z) = det(M(z))u, so it is enough that
            |det(M(z))|^2 |u|^2 - eps^2 |adj(M(z))u|^2 is negative. Both are polynomials in z.

If neither is seen, the cell is halved, down to a fixed depth. Balls prove "smaller" and "greater", never "equal". So where
sigma_min equals eps exactly at a corner of an INSIDE cell, a small part at that corner stays without a proof here. For such a part
the equality is shown in rational arithmetic, and the cell is counted as "touching", not as proven again. The parts without a proof
have to lie within a thousandth of the sides of the cell from such a point. An OUTSIDE cell with such a corner would be wrong.

An OUTSIDE cell can also come very close: at a corner of some delivered cells sigma_min^2 is only 3e-21 above eps^2. Halving with balls
does not get there. The parts that are left get a sharper argument. On a part with half sides r and s, H(z) is at least the
interpolation of its values at the four corners minus (r^2 + s^2) I, because |z|^2 is the only term that is not linear. So if
H - (r^2 + s^2) I is positive definite at all four corners, H is positive definite on the part. That is the idea of the engine's test
AFFINE, in another implementation and on smaller parts; the cells that need it are counted on their own.

That the paths tile the domain, the digest of the claim, and the bounds L and U are checked
again too, with a reading of the paths written for this file.

    python -B scripts/flint_replay.py        exit code 0: every decided cell was proven again or is a touching one
                                             exit code 1: a contradiction, a gap, a cell that stays undecided, or another
                                                          number of certificates in engine/ than expected
                                             exit code 2: python-flint is missing, nothing was checked

Limits: a second computation of the stated cells, no formal proof. It covers the partition certificates (cg-a9-partition-v1); the
earlier formats in proofs_a7 and proofs_a8 and single cell proofs are not read. It says nothing about cells the certificate leaves
UNKNOWN, and FLINT itself computes on GMP, as the native kernel of the engine does (another build).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent / "engine"
DELIVERED = 7477  # different certificates in engine/; a stage that adds some has to change this number
DEPTH, PARTS = 64, 1024  # of the halving of one cell: how often, and how many parts may be open at a time
BITS = 192  # precision of the balls for ordinary claims
NEAR = Fraction(1, 1000)  # of the sides of a cell: all that may stay without a proof around a point where sigma_min equals eps
CLOSER = 400  # how often the parts that are left of an OUTSIDE cell may be halved for the argument with the four corners
FRESH = [("companion", 4), ("grcar", 4), ("kahan", 4), ("perturbed_jordan", 3), ("hatano_nelson", 3), ("householder", 3)]


def cell(domain, path):
    """Digits 0 and 1 take the lower and the upper half in x, 2 and 3 in y."""
    b = list(domain)
    for digit in map(int, path):
        axis, upper = divmod(digit, 2)
        b[2 * axis + 1 - upper] = (b[2 * axis] + b[2 * axis + 1]) / 2
    return tuple(b)


def tiles(paths):
    """The cells of these paths fill the domain without overlap: each cell is a leaf, or is halved once and both halves are filled."""
    if paths == [""]:
        return True
    first = {p[:1] for p in paths}
    return first in ({"0", "1"}, {"2", "3"}) and all(tiles([p[1:] for p in paths if p[0] == d]) for d in first)


def halves(parts):
    """Every part halved across its longer side."""
    return [cell(x, str(2 * int(x[1] - x[0] < x[3] - x[2]) + i)) for x in parts for i in (0, 1)]


def area(b):
    return (b[1] - b[0]) * (b[3] - b[2])


def claim_of(o):
    a = [[tuple(map(Fraction, x)) for x in row] for row in o["matrix"]]
    eps, b = Fraction(o["epsilon"]), tuple(map(Fraction, o["domain"]))
    if not (a and all(len(row) == len(a) for row in a) and eps >= 0 and len(b) == 4 and b[0] < b[1] and b[2] < b[3]):
        raise ValueError("not a claim: a square matrix, eps >= 0 and a domain with an area are needed")
    return a, eps, b


def precision(a, eps, domain):
    """Bits for the balls: BITS while the numbers of a claim are of similar size. An elimination can lose the ratio of the largest to
    the smallest of them about twice for each row, so claims with a greater ratio get more. Too few bits would only leave cells undecided."""
    size = lambda x: x.numerator.bit_length() - x.denominator.bit_length()
    sizes = [size(abs(x)) for x in [y for row in a for z in row for y in z] + [eps, domain[1] - domain[0], domain[3] - domain[2]] if x]
    return BITS + 2 * len(a) * max(0, max(sizes) - min(sizes) - 40)


class Balls:
    def __init__(self, a, eps, bits=BITS):
        import flint
        flint.ctx.prec = bits
        self.arb, self.acb, self.mat = flint.arb, flint.acb, flint.acb_mat
        self.q = lambda x: flint.arb(flint.fmpq(x.numerator, x.denominator))
        self.n = n = len(a)
        self.exact = a, eps, lambda rows: flint.fmpq_mat([[flint.fmpq(x.numerator, x.denominator) for x in row] for row in rows])
        self.a = self.mat([[self.acb(self.q(re), self.q(im)) for re, im in row] for row in a])
        self.one = self.mat([[self.acb(int(i == j)) for j in range(n)] for i in range(n)])
        self.e2 = self.acb(self.q(eps * eps))

    def eliminate(self, h):
        """LDL* of a hermitian matrix of balls: (True if all pivots are positive, L). L is lower triangular with ones."""
        n = self.n
        h = [[h[i, j] for j in range(n)] for i in range(n)]
        low = [[self.acb(int(i == j)) for j in range(n)] for i in range(n)]
        for k in range(n):
            pivot = h[k][k].real
            if not pivot > 0:
                return False, low
            for i in range(k + 1, n):
                low[i][k] = h[i][k] / pivot
                for j in range(k + 1, i + 1):
                    h[i][j] -= low[i][k] * h[j][k].conjugate()
        return True, low

    def tag(self, b):
        """INSIDE or OUTSIDE if that holds for every point of the closed cell, else None."""
        star = lambda m: m.conjugate().transpose()
        rx, ry = (b[1] - b[0]) / 2, (b[3] - b[2]) / 2
        c = self.acb(self.q((b[0] + b[1]) / 2), self.q((b[2] + b[3]) / 2))
        d = self.acb(self.arb(0, self.q(rx).upper()), self.arb(0, self.q(ry).upper()))  # z = c + d
        m = self.one * c - self.a
        centre = star(m) * m - self.one * self.e2
        positive, low = self.eliminate(centre)
        if not positive:
            v = self.last_vector(centre)
            if v is None:
                return None
            square = lambda x: x.real * x.real + x.imag * x.imag
            w = m * v + v * d
            value = sum((square(w[i, 0]) - self.e2.real * square(v[i, 0]) for i in range(self.n)), self.arb(0))
            return "INSIDE" if value < 0 or self.adjugate(m, d) else None
        # H(z) = M*M - eps^2 I + conj(d) M + d M* + |d|^2 I with M = M(c). Balls grow when they are combined often, so H(z) is
        # first multiplied by P from the left and P* from the right, P close to the inverse of L. P is lower triangular with
        # ones on the diagonal, whatever its other entries are, so it is regular, and it is exact: only d has a radius.
        p = self.mat(low).mid().inv().mid()
        p = self.mat([[p[i, j] if j < i else self.acb(int(i == j)) for j in range(self.n)] for i in range(self.n)])
        half = self.q((rx * rx + ry * ry) / 2)  # |d|^2 lies between 0 and rx^2 + ry^2
        slope = p * m * star(p) * d.conjugate()
        h = p * centre * star(p) + slope + star(slope) + p * star(p) * self.acb(half + self.arb(0, half.upper()))
        return "OUTSIDE" if self.eliminate(h)[0] else None

    def adjugate(self, m, d):
        """True if v(z) = adj(m + dI)u shows sigma_min < eps for every d in the ball (see the top of the file)."""
        n, minus = self.n, -m
        u = self.last_vector(m * m.conjugate().transpose())
        if u is None:
            return False
        det, adj = [self.acb(1)], [u]  # coefficients of the powers of d, highest first, by the recursion of Faddeev and LeVerrier
        matrix = self.one
        for k in range(1, n + 1):
            product = minus * matrix
            det.append(-sum((product[i, i] for i in range(n)), self.acb(0)) / k)
            if k < n:
                matrix = product + self.one * det[-1]
                adj.append(matrix * u)
        value = lambda c: self.horner(c, d)
        square = lambda x: x.real * x.real + x.imag * x.imag
        length = lambda v: sum(map(square, v), self.arb(0))
        return bool(square(value(det)) * length([u[i, 0] for i in range(n)]) - self.e2.real * length([value([a[i, 0] for a in adj]) for i in range(n)]) < 0)

    def horner(self, coefficients, d):
        value = self.acb(0)
        for c in coefficients:
            value = value * d + c
        return value

    def corners(self, b):
        """True if H is positive definite on the closed part b, by its values at the four corners (see the top of the file)."""
        bend = self.acb(self.q((b[1] - b[0]) ** 2 / 4 + (b[3] - b[2]) ** 2 / 4))
        for x in b[:2]:
            for y in b[2:]:
                m = self.one * self.acb(self.q(x), self.q(y)) - self.a
                if not self.eliminate(m.conjugate().transpose() * m - self.one * (self.e2 + bend))[0]:
                    return False
        return True

    def last_vector(self, centre):
        """An exact vector close to the eigenvector of the smallest eigenvalue. Not proven, and no proof is needed."""
        try:
            values, vectors = centre.mid().eig(right=True, algorithm="approx")
        except (ValueError, ZeroDivisionError):
            return None
        k = min(range(self.n), key=lambda i: float(values[i].real.mid()))
        return self.mat([[vectors[i, k].mid()] for i in range(self.n)])

    def equal(self, z):
        """Is sigma_min(zI-A) equal to eps? Exact: H(z) is singular and has no negative eigenvalue. All roots of its characteristic
        polynomial are real, so none is negative exactly if the signs of the coefficients alternate."""
        (a, eps, matrix), n = self.exact, self.n
        m = [[((z[0] if i == j else 0) - a[i][j][0], (z[1] if i == j else 0) - a[i][j][1]) for j in range(n)] for i in range(n)]
        re = [[sum(r[i][0] * r[j][0] + r[i][1] * r[j][1] for r in m) - (eps * eps if i == j else 0) for j in range(n)] for i in range(n)]
        im = [[sum(r[i][0] * r[j][1] - r[i][1] * r[j][0] for r in m) for j in range(n)] for i in range(n)]
        p = matrix([re[i] + [-x for x in im[i]] for i in range(n)] + [im[i] + re[i] for i in range(n)]).charpoly()
        return p[0] == 0 and all((-1) ** k * p[k] >= 0 for k in range(2 * n + 1))

    def replay(self, b, want, depth):
        """"proven", "close" (proven with the four corners), "contradicted", "touching" or "undecided", for the claim that want
        holds on the whole closed cell b."""
        parts = [b]
        for level in range(depth + 1):
            left = []
            for part in parts:
                got = self.tag(part)
                if got is None:
                    left.append(part)
                elif got != want:
                    return "contradicted"
            if not left:
                return "proven"
            if level == depth or len(left) > PARTS:
                break
            parts = halves(left)
        equal = [z for z in {(x, y) for part in left for x in part[:2] for y in part[2:]} if self.equal(z)]
        if want == "OUTSIDE" and equal:
            return "contradicted"
        if want == "OUTSIDE":
            for _ in range(CLOSER):
                left = [part for part in left if not self.corners(part)]
                if not left:
                    return "close"
                if len(left) > PARTS:
                    break
                left = halves(left)
        # Next to a point where sigma_min equals eps, balls fail on neighbouring parts too if the boundary runs along a side.
        near = lambda part, z: all(max(abs(v - z[i]) for v in part[2 * i : 2 * i + 2]) <= NEAR * (b[2 * i + 1] - b[2 * i]) for i in (0, 1))
        return "touching" if all(any(near(part, z) for z in equal) for part in left) else "undecided"


def digest(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check(o, certificate, depth=DEPTH):
    """The figures for a claim and its partition certificate. "good" needs that no decided cell is contradicted or undecided."""
    a, eps, domain = claim_of(o)
    balls = Balls(a, eps, precision(a, eps, domain))
    leaves = [(leaf["path"], leaf["proof"]["tag"], leaf["proof"]["method"]) for leaf in certificate["leaves"]]
    sums, methods, found = Counter(), Counter(), dict(proven=[], close=[], touching=[], undecided=[], contradicted=[])
    for path, tag, method in leaves:
        b = cell(domain, path)
        sums[tag] += area(b)
        if tag != "UNKNOWN":
            result = balls.replay(b, tag, depth)
            found[result].append(path)
            methods[method] += result in ("proven", "close")
    bounds = [str(sums["INSIDE"] + Fraction(0)), str(sums["INSIDE"] + sums["UNKNOWN"] + Fraction(0))]
    tiled = tiles([path for path, _, _ in leaves])
    good = tiled and not found["contradicted"] and not found["undecided"] and bounds == certificate["interval"] and digest(o) == certificate["claim_sha256"]
    proven = {k: v for k, v in methods.items() if v}
    return dict(size=len(a), proven=proven, **{k: v for k, v in found.items() if k != "proven"}, tiles=tiled, bounds=bounds, good=good)


def parts_of(x):
    if isinstance(x, dict):
        yield x
    if isinstance(x, (dict, list)):
        for y in x.values() if isinstance(x, dict) else x:
            yield from parts_of(y)


def delivered(engine=ENGINE):
    """[(file, claim, certificate)]: every different partition certificate in any JSON file of the engine, compressed or not, with
    its claim, which may be in another file: the digest in the certificate finds it."""
    claims, found = {}, {}
    for path in [p for kind in ("json", "jsonl", "jsonl.gz") for p in sorted(engine.rglob(f"*.{kind}"))]:
        text = (gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()).decode()
        for x in parts_of(json.loads(text) if path.suffix == ".json" else [json.loads(line) for line in text.splitlines() if line.strip()]):
            if {"matrix", "epsilon", "domain"} <= x.keys():
                claims.setdefault(digest(x), x)
            elif x.get("schema") == "cg-a9-partition-v1" and "leaves" in x:
                found.setdefault(digest(x), (str(path.relative_to(engine)), x))
    return [(name, claims[c["claim_sha256"]], c) for name, c in found.values()]


def fresh():
    """New certificates from the engine that go deeper."""
    if str(ENGINE) not in sys.path:
        sys.path.append(str(ENGINE))
    import a9_search
    from families import make
    for name, n in FRESH:
        o = dict(make(name, n)["claim"], depth=5, budget=48)
        yield f"new: {name} {n}", o, a9_search.generate(o, 65)[0]


def run(x):
    return x[0], check(*x[1:])


def main():
    try:
        import flint
    except ImportError:
        print("python-flint is not installed; nothing was checked")
        return 2
    print(f"python-flint {flint.__version__}, FLINT {flint.__FLINT_VERSION__}")
    old = delivered()
    good, methods, files, close, touching = len(old) == DELIVERED, Counter(), Counter(), 0, 0
    if not good:
        print(f"FAILED {len(old)} delivered certificates instead of {DELIVERED}")
    with ProcessPoolExecutor() as pool:
        for name, r in pool.map(run, [*old, *fresh()], chunksize=8):
            good &= r["good"]
            methods.update(r["proven"])
            close += len(r["close"])
            touching += len(r["touching"])
            files[name] += 1
            if not r["good"]:
                print("FAILED", name, json.dumps(r))
    print(*(f"{n:4} {name}" for name, n in files.items()), sep="\n")
    print(f"{files.total()} certificates, {methods.total()} decided cells proven again, by method of the engine: {dict(methods)}")
    print(f"{close} OUTSIDE cells of them come so close to eps that the values at the corners were needed")
    print(f"{touching} INSIDE cells proven up to a part at a corner where sigma_min equals eps exactly")
    print("PASS" if good else "FAILED")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
