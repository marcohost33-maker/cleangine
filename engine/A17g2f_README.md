# A17g2f: an independent reference for the area bounds

Status: analysis only, additive (docs/ADR-002), RELEASE HOLD. No engine run, no measurement
repeated, no frozen file changed. It closes no gate of `A17g_RELEASE_GATES.json`.

## Why

A17g2b decides `lo <= |Lambda_eps(A) ∩ domain| <= hi` for engine intervals with
`a17g2b_oracle.area_bounds`. A17g2d corrected how those bounds are printed. Both stand on two
functions, `pi_bounds` and `cap_bounds`. The review round of 2026-12-21 pointed out that a
second computation which calls the same two functions returns identical fractions (122 of 122
rows) and therefore checks only how the area is decomposed. Nothing so far checked the two
functions themselves, and four stored rows (`jordan-b16` at eps 3/4: one disk, centre (-1, 0),
r^2 = 201/16, crossing three edges of [-3, 3]^2) had no area verdict at all.

## What this stage adds

`a17g2f_independent.py` computes the same area twice, sharing with the oracle only exact
rational arithmetic, `cg_contract.parse` and `math.isqrt` (a test reads its imports):

| | oracle (A17g2b) | `fine` | `slices` |
|---|---|---|---|
| pi | Machin, 16 atan(1/5) - 4 atan(1/239) | 6 atan(1/8) + 2 atan(1/57) + atan(1/239), identity proved in Gaussian integers | not used |
| atan | Euler's positive series, tail bound | Gregory's alternating series: exact partial sums, one outward rounding | not used |
| acos(t/r) | atan(h/t), pi/2 - atan(t/h) | 2 atan(h/(r+t)), three half-angle steps | not used |
| sqrt | floor of an integer root | the same, but every enclosure is squared and checked | checked the same way |
| area of one disk in the domain | disk minus the cap of the one crossed edge | disk minus four half-planes plus four corner quadrants (any position) | vertical strips, monotone half-chords |
| geometry covered | separated disks, at most one edge crossed | separated disks, any position | any finite union of disks |
| width | about 2^-186 | about 2^-236 | about 10^-3 (4096 strips) |

The corner quadrant beyond a corner at signed distances (d1, d2) from the centre is
(h1 + h2)/2 - pi r^2/4 + d1 d2 when the corner lies inside the disk, where h1, h2 are the
half-plane pieces (CG-F85). The disk model itself (radius eps for a diagonal matrix,
r^2 = eps^2 + eps|b| for the 2x2 Jordan block) is re-derived and tested point by point against
the Gram matrix of zI - A, including the case eps > |b| in which no hole can occur.

## Result (`A17g2f_INDEPENDENT.json`)

| Check | Result |
|---|---|
| pi: oracle enclosure meets independent enclosure | yes (widths 2^-186 and 2^-237) |
| circular caps on a fixed grid of 40 (t, r^2) | 40 of 40 meet |
| rows the oracle covers: oracle meets `fine` | 122 of 122 |
| corrected bounds of the A17g2d erratum meet `fine` | 122 of 122 |
| upper bound printed by A17g2b lies below `fine` (the A17g2d defect, without the oracle) | 122 of 122 |
| verdict from `fine` | 126 of 126 decided, 0 violated, equal to the stored verdict in 122 of 122 |
| verdict from `slices` (no pi) | 126 of 126 decided, 0 violated, equal to the stored verdict in 122 of 122 |
| rows without a verdict so far (`/audit/47`, `/57`, `/61`, `/70`) | 4 of 4 CONTAINED by both; area 30.33246127091363154596717108962(6..7) |
| bounds of another author for that geometry (review R2, integer subdivision) | [3974805/131072, 31813317/1048576] contains `fine` |
| smallest distance of a `fine` enclosure from the end of an engine interval | 0.196 (`/audit/1`); `slices` resolves about 0.001 |

## What it does and does not show

Two rigorous enclosures of one number must intersect. Had one of them been wrong by more than
the sum of the widths (about 2^-186), the intersection would have been empty; a test shifts the
oracle by 2^-180 and sees exactly that. So an error of that size in `pi_bounds`, `cap_bounds` or
the closed form is ruled out **unless both implementations share it**. That condition is the
limit: both were written by the same author in the same language on the same exact-rational
type, read the claim through the same parser, and on the 122 rows the oracle covers the two
decompositions coincide (the corner terms vanish). Independently written programs fail on the
same inputs more often than independence predicts (Knight and Leveson 1986). `slices` removes
pi and the closed form; the bounds of the R2 review come from another author and another
method. The result is agreement of independent implementations, recorded as
`INDEPENDENT_IMPLEMENTATION_AGREEMENT_NOT_A_PROOF`. A proof of the oracle functions would be a
formal one (gate `lean`, not run).

## Reproduce

```sh
cd engine
python -B a17g2f_study.py --check        # recomputes and compares with the shipped file, ~20 s
python -B ../scripts/run_suite.py -k a17g2f
```

`python -B a17g2f_study.py` without `--check` writes the file and refuses if it exists.

## Naming

The stage is called A17g2f because a stage A17g2e (overlap area) exists as an unpushed local
branch (handoff 2026-12-21; its head was not retrievable on GitHub in the R2 review). Register
numbers CG-F71 to CG-F80 and CG-M58 to CG-M60 are left free for it; this stage uses CG-F81 to
CG-F85 and CG-M61 to CG-M63.
