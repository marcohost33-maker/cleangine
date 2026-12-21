# Cleangine A17g2e — area reference for clipped and overlapping disks (21.12.2026)

RELEASE HOLD. Analysis only. Additive stage (docs/ADR-002) on top of A17g2d: no delivered file, no
ledger rule, no planning default, no proof kernel and no authorization changes. Python standard
library only.

## Why this stage

The A17g2b oracle knows the closed pseudospectrum of diagonal and 2x2 Jordan matrices exactly: a
union of disks. Its rigorous **area** covers only part of these geometries. It gives no bounds

1. when a disk crosses more than one edge of the domain (4 of the 126 stored rows with an area
   verdict carry `NOT_SUPPORTED` for this reason), and
2. when two disks overlap in positive area, because the sum of the disk areas would count the
   overlap twice.

This stage closes both gaps for the same matrices. It adds no matrix family.

## What it adds

| Module | Geometry | Bounds |
|---|---|---|
| `a17g2e_rectangle.py` (CG-F71) | one disk in any position against the rectangle; unions without positive overlap | from the frozen cap and pi enclosures; width below 10^-45 in the tested range |
| `a17g2e_overlap.py` (CG-F72, CG-M58) | up to 64 disks, overlaps allowed | from adaptive vertical strips; width set by target and budget, 10^-2 rather than 10^-45 |
| `a17g2e_archive.py` | the stored A17g2b rows | `A17g2e_RECTANGLES_A17g2b.json` |

Both return exact rationals `lower <= area <= upper`. Two statuses exist for strips:
`TARGET_REACHED` and `BUDGET_EXHAUSTED`. The bounds are valid in both; only the width differs. A
matrix outside the oracle gives `NOT_SUPPORTED` and no bounds.

Why the strip bounds hold: over a strip the vertical section of a disk is narrowest at the x farthest
from its centre and widest at the nearest x. The narrow section, root rounded down, lies in every
section over the strip; the wide one, root rounded up, contains every section. Union and clipping
keep both inclusions, so the overlap pattern does not matter.

**Inputs.** Coordinates, squared radii and `target_width` are `int`, or `Fraction` in lowest terms with
positive denominator whose parts are built-in `int`, at most 1024 bits each. Everything else is refused with a
reason: `bool`, `float` (NaN and infinity included), strings, fixed-width integers of other libraries, and a
`Fraction` that carries such integers, a negative or zero denominator, or a common factor. The type `Fraction`
alone does not exclude these: `Fraction(x)` copies the parts of a foreign `numbers.Rational` unchecked. Products
of 64-bit parts wrap silently, and 1/-1 compares greater than 0. `a17g2e_archive.evaluate` accepts the stored
interval ends and bounds only as canonical strings. A disk is a `list` or `tuple` of three such numbers, the
domain one of four, and `enclose` takes a `list` or `tuple` of at most 64 disks; subclasses are refused too.

## Result on the stored A17g2b rows

`A17g2e_RECTANGLES_A17g2b.json` is a pure function of `A17g2b_MEASUREMENTS.json` and
`A17g2d_ERRATUM_A17g2b.json` and is recomputed by a test. No engine run was repeated.

| Rows with an area verdict | distinct (matrix, domain, epsilon) | existing bounds reproduced | verdicts added |
|---|---|---|---|
| 126 | 30 | 122 of 122 | 4 of 4 `CONTAINED` |

Both routes use the same frozen pi and cap enclosures and return identical rationals on these 122 rows; this
checks the decomposition, not the primitives. In 102 of the 122 rows every disk lies inside the domain, and
both routes reduce to pi r^2. The file counts these rows as `bounds_confirmed`; read it in this sense. The
primitives are compared with a separate closed form in `test_a17g2e.py`, and with the closed form of stage
A17g2f, which shares no transcendental code with the oracle (69 random geometries, see the audit).

The 126 rows are 30 geometries, not 126 independent confirmations. The four added rows are one
geometry (`jordan-b16`, epsilon 3/4) with four engine intervals: area in
[30.332461270913631545967171089626, 30.332461270913631545967171089627].

## The option `clip_support`

It drops disks that share no positive area with the domain and starts from the bounding box of the
others. Without the option neither step happens. Two unit disks at distance 1, domain
[-w, w] x [-2, 2], 128 leaves:

| w | width without | width with |
|---|---|---|
| 2 | 0.0785511 | 0.0777142 |
| 10 | 0.0870503 | 0.0777142 |
| 100 | 0.0919364 | 0.0777142 |
| 1000 | 0.1015203 | 0.0777142 |

It is off by default and **not always better**: the cuts then lie elsewhere, and at equal budget the
result can be wider. `test_support_window` holds one such case (one disk, 7 % wider).

## What this stage does not show

- No area for matrices whose pseudospectrum is not a union of disks (companion, Hatano-Nelson and
  every other non-normal family remain without an oracle).
- The engine was not run on overlapping models. The strip enclosure is a reference that is ready for
  such a study; there is no such study here.
- The budget bounds the number of strips, not CPU time or memory. No running times are claimed.
- It is not wired into the engine, the ledger or planning.

## Files

| File | Content |
|---|---|
| `a17g2e_rectangle.py`, `a17g2e_overlap.py` | the two enclosures |
| `a17g2e_archive.py`, `A17g2e_RECTANGLES_A17g2b.json` | stored rows re-evaluated |
| `test_a17g2e.py` | 27 tests, with an independent closed-form reference and a comparison with stage A17g2f |
| `A17g2e_AUDIT.md` | checks run, changes made to the first version, limits |
| `A17g2e_PR_NR.tsv`, `A17g2e_FORMULAS_METHODS.tsv`, `A17g2e_RELEASE_GATES.json` | registers |

Example (inside `engine/`):

```python
from fractions import Fraction as F
from a17g2e_overlap import enclose
r = enclose([(0, 0, 1), (1, 0, 1)], (-2, 3, -2, 2), target_width=F(1, 100))   # (cx, cy, r^2), (x0, x1, y0, y1)
# r['status'] == 'TARGET_REACHED'; r['lower'] <= 4*pi/3 + sqrt(3)/2 <= r['upper']
```

Reproduce the stored file. The script refuses to overwrite an existing file, so write to a new path and
compare:

```sh
out="$(mktemp -d)/rectangles.json"
python a17g2e_archive.py --out "$out" && cmp "$out" A17g2e_RECTANGLES_A17g2b.json && echo identical
```

Attribution: Coworker Research / Coworkerz. Apache-2.0.
