"""Check partition certificates again with FLINT ball arithmetic (needs python-flint; ci/optional_references.txt pins it).

The engine proves a cell with a polynomial vector, a Bernstein form or a closed formula, in rational arithmetic. Here nothing
of that is used. With M(z) = zI - A and H(z) = M(z)*M(z) - eps^2 I, and balls that hold the values for all z in a cell at once:

  OUTSIDE   H is eliminated (LDL*, after a change of basis taken from the centre of the cell). If all pivots are positive,
            H(z) is positive definite for every z in the cell, so sigma_min(zI-A) > eps.
  INSIDE    v is close to the last singular vector at the centre. If |M(z)v|^2 - eps^2 |v|^2 is negative, then
            sigma_min(zI-A) < eps for every z in the cell. Any v is allowed, so v itself needs no proof.

If neither is seen, the cell is halved, down to a fixed depth. A right claim may stay undecided here (for instance where
sigma_min equals eps on the edge of a cell), but it must never be contradicted. That the paths tile the domain, the digest of
the claim, and the bounds L and U are checked again too, with a reading of the paths written for this file.

    python -B scripts/flint_replay.py        exit code 0: every decided cell of every certificate was proven again
                                             exit code 1: a contradiction, a gap, or a cell that stays undecided
                                             exit code 2: python-flint is missing, nothing was checked

Limits: a second computation of the stated cells, no formal proof. It says nothing about cells the certificate leaves
UNKNOWN, and FLINT itself computes on GMP, as the native kernel of the engine does (another build).
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent / "engine"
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


def area(b):
    return (b[1] - b[0]) * (b[3] - b[2])


def claim_of(o):
    pair = lambda x: tuple(map(Fraction, x))
    return [[pair(x) for x in row] for row in o["matrix"]], Fraction(o["epsilon"]), tuple(map(Fraction, o["domain"]))


class Balls:
    def __init__(self, a, eps):
        import flint
        flint.ctx.prec = 192
        self.arb, self.acb, self.mat = flint.arb, flint.acb, flint.acb_mat
        self.q = lambda x: flint.arb(flint.fmpq(x.numerator, x.denominator))
        self.n = n = len(a)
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
            return "INSIDE" if value < 0 else None
        # H(z) = M*M - eps^2 I + conj(d) M + d M* + |d|^2 I with M = M(c). Balls grow when they are combined often, so H(z) is
        # first multiplied by P from the left and P* from the right, P close to the inverse of L. P is lower triangular with
        # ones on the diagonal, whatever its other entries are, so it is regular, and it is exact: only d has a radius.
        p = self.mat(low).mid().inv().mid()
        p = self.mat([[p[i, j] if j < i else self.acb(int(i == j)) for j in range(self.n)] for i in range(self.n)])
        half = self.q((rx * rx + ry * ry) / 2)  # |d|^2 lies between 0 and rx^2 + ry^2
        slope = p * m * star(p) * d.conjugate()
        h = p * centre * star(p) + slope + star(slope) + p * star(p) * self.acb(half + self.arb(0, half.upper()))
        return "OUTSIDE" if self.eliminate(h)[0] else None

    def last_vector(self, centre):
        """An exact vector close to the eigenvector of the smallest eigenvalue. Not proven, and no proof is needed."""
        try:
            values, vectors = centre.mid().eig(right=True, algorithm="approx")
        except (ValueError, ZeroDivisionError):
            return None
        k = min(range(self.n), key=lambda i: float(values[i].real.mid()))
        return self.mat([[vectors[i, k].mid()] for i in range(self.n)])

    def replay(self, b, want, depth):
        """(area on which the balls prove want, True if they prove the opposite somewhere)."""
        got = self.tag(b)
        if got == want:
            return area(b), False
        if got:
            return Fraction(0), True
        if depth == 0:
            return Fraction(0), False
        axis = 0 if b[1] - b[0] >= b[3] - b[2] else 1
        parts = [self.replay(cell(b, str(2 * axis + i)), want, depth - 1) for i in (0, 1)]
        return sum(p[0] for p in parts), any(p[1] for p in parts)


def digest(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check(o, certificate, depth=10):
    """The figures for a claim and its partition certificate. "good" needs every decided cell proven again, completely."""
    a, eps, domain = claim_of(o)
    balls = Balls(a, eps)
    leaves = [(leaf["path"], leaf["proof"]["tag"], leaf["proof"]["method"]) for leaf in certificate["leaves"]]
    sums, methods = Counter(), Counter()
    wrong, open_ = [], []
    for path, tag, method in leaves:
        b = cell(domain, path)
        sums[tag] += area(b)
        if tag == "UNKNOWN":
            continue
        methods[method] += 1
        done, contradiction = balls.replay(b, tag, depth)
        if contradiction:
            wrong.append(path)
        elif done != area(b):
            open_.append(path)
    bounds = [str(sums["INSIDE"] + Fraction(0)), str(sums["INSIDE"] + sums["UNKNOWN"] + Fraction(0))]
    tiled = tiles([path for path, _, _ in leaves])
    good = tiled and not wrong and not open_ and bounds == certificate["interval"] and digest(o) == certificate["claim_sha256"]
    return dict(size=len(a), decided=dict(methods), contradicted=wrong, undecided=open_, tiles=tiled, bounds=bounds, good=good)


def certificates():
    """(name, claim, certificate): all that are delivered in the format of A9, and new ones from the engine that go deeper."""
    for path in sorted((ENGINE / "proofs_a9").glob("*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        # A checkpoint is an earlier epoch and does not repeat the claim; it is in the file of the last epoch.
        last = path.with_name(path.name.replace("-checkpoint", ""))
        yield f"proofs_a9/{path.name}", json.loads(last.read_text(encoding="utf-8"))["claim"], d["certificate"]
    example = ENGINE / "a14_examples"
    yield "a14_examples/certificate.json", *(json.loads((example / n).read_text(encoding="utf-8")) for n in ("claim.json", "certificate.json"))
    if str(ENGINE) not in sys.path:
        sys.path.append(str(ENGINE))
    import a9_search
    from families import make
    for name, n in FRESH:
        o = dict(make(name, n)["claim"], depth=5, budget=48)
        yield f"new: {name} {n}", o, a9_search.generate(o, 65)[0]


def main():
    try:
        import flint
    except ImportError:
        print("python-flint is not installed; nothing was checked")
        return 2
    print(f"python-flint {flint.__version__}, FLINT {flint.__FLINT_VERSION__}")
    good, methods, count = True, Counter(), 0
    for name, o, certificate in certificates():
        r = check(o, certificate)
        good &= r["good"]
        methods.update(r["decided"])
        count += 1
        print("ok    " if r["good"] else "FAILED", name, json.dumps(r))
    print(f"{count} certificates, decided cells proven again by method of the engine: {dict(methods)}" if good else "FAILED")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
