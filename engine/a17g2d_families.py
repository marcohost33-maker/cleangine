"""A17g2d held-out families: explicit exact matrices that no A17g2 study has run.

  perturbed_jordan  the delivered fixture families.make('perturbed_jordan', n), unchanged
  frank             upper Hessenberg, a[i][j] = n + 1 - max(i, j) for j >= i - 1 (1-based), else 0;
                    determinant 1 (checked in the tests)
  lesp              tridiagonal, diagonal -(2i + 3), superdiagonal i + 1, subdiagonal 1/(i + 1)
                    for i = 1..n (1-based)
  dense             complex entries with integer real and imaginary parts in -4..4 from a fixed
                    64-bit linear congruential generator (constants below); no library generator,
                    so the matrices do not depend on the Python version

frank and lesp follow the usual test-matrix definitions; the entries written here are what the
study uses, whatever a library calls them. frank, lesp and dense are normalised exactly:

    A' = (A - c I) / s,   c = floor(trace(A) / n) per real and imaginary part,
    s = smallest power of two >= 1 with  max_i (|a_ii - c| + sum_{j != i} |a_ij|) <= 2 s,

where |x + iy| is bounded by |x| + |y|. Every Gershgorin disk of A' then lies in |z| <= 2, so
the spectrum lies inside the study domain [-3, 3]^2 and no model is trivially OUTSIDE (CG-F68).
A power of two keeps integer entries dyadic.
"""
from fractions import Fraction as F
import copy
import a17g2_design as Dn
import families
from cg_contract import need

FAMILIES = ('perturbed_jordan', 'frank', 'lesp', 'dense')
SIZES = (3, 4, 5, 6, 8)
LCG_A, LCG_C, LCG_M = 6364136223846793005, 1442695040888963407, 1 << 64
DENSE_SEED = 20261217


def frank(n):
    return [[(F(n - max(i, j)) if j >= i - 1 else F(0), F(0)) for j in range(n)] for i in range(n)]


def lesp(n):
    def cell(i, j):
        if i == j: return F(-(2 * i + 5))
        if j == i + 1: return F(i + 2)
        if j == i - 1: return F(1, i + 1)
        return F(0)
    return [[(cell(i, j), F(0)) for j in range(n)] for i in range(n)]


def dense(n, seed=DENSE_SEED):
    """Row-major, real part then imaginary part; value = (state >> 33) mod 9 - 4."""
    x = (seed + n) % LCG_M; out = []
    for _ in range(n):
        row = []
        for _ in range(n):
            x = (LCG_A * x + LCG_C) % LCG_M; re = (x >> 33) % 9 - 4
            x = (LCG_A * x + LCG_C) % LCG_M; im = (x >> 33) % 9 - 4
            row.append((F(re), F(im)))
        out.append(row)
    return out


def gershgorin_radius(a):
    """max_i (|a_ii| + sum_{j != i} |a_ij|) with |x + iy| bounded by |x| + |y|: every
    Gershgorin disk, hence every eigenvalue, lies in the closed disk of this radius."""
    return max(sum(abs(x) + abs(y) for x, y in row) for row in a)


def normalise(a):
    n = len(a); need(n >= 1 and all(len(r) == n and all(type(x) is F and type(y) is F for x, y in r) for r in a), 'FAMILY_MATRIX')
    cr = F(sum(a[i][i][0] for i in range(n)) // n); ci = F(sum(a[i][i][1] for i in range(n)) // n)
    b = [[(x - cr, y - ci) if i == j else (x, y) for j, (x, y) in enumerate(row)] for i, row in enumerate(a)]
    r = gershgorin_radius(b); s = F(1)
    while r > 2 * s: s *= 2
    out = [[(x / s, y / s) for x, y in row] for row in b]
    need(gershgorin_radius(out) <= 2, 'FAMILY_NOT_NORMALISED')
    return out


def matrix(family, n):
    """Claim matrix (strings) of one held-out model."""
    need(family in FAMILIES and type(n) is int and 2 <= n <= 8, 'FAMILY')
    if family == 'perturbed_jordan': return copy.deepcopy(families.make(family, n)['claim']['matrix'])
    a = normalise(dict(frank=frank, lesp=lesp, dense=dense)[family](n))
    return [[[str(x), str(y)] for x, y in row] for row in a]


def models(names=FAMILIES, sizes=SIZES):
    """(label, claim) in the A17g2 claim frame: domain [-3, 3]^2, depth 6, budget 64."""
    return [(f'{f}-{n}', Dn._claim(matrix(f, n))) for f in names for n in sizes]
