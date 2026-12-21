# A17g2f audit and falsification notes

## Claim under test

"The area bounds of A17g2b/A17g2d have been checked by a second computation." Falsified as
stated on 2026-12-21: the second computation called `pi_bounds` and `cap_bounds` of the oracle
and reproduced its fractions exactly. Identity of results from shared code is no evidence about
that code.

## What was done instead

Two further computations in `a17g2f_independent.py`; see the README for the differences. A test
(`Independence`) parses the module and fails if it imports anything but `heapq`,
`fractions.Fraction`, `math.isqrt`, `cg_contract.need` and `cg_contract.parse`, or contains a
float literal. A third, by another author, enters as fixed bounds (`a17g2f_study.EXTERNAL`).

## Two rounds of review of this stage

First version (commit 4bbb1da, PR #6), then a critical re-review the same day. The re-review
found and fixed:

- **`fine` left out four rows it could decide.** It refused every disk that crosses more than
  one edge, although the four `jordan-b16` rows need nothing but caps: their corners lie outside
  the disk. `fine` now handles a disk in any position by inclusion-exclusion over the four
  half-planes beyond the edges and the four quadrants beyond the corners (opposite half-planes
  are disjoint, so the series stops there). The four rows are now decided at 2^-236 instead of
  10^-3, and the strip method has a closed form to be compared with.
- **A rounding argument nobody could prove.** The series rounded every term; one mutant
  (rounding a lower power up) survived every test, and an exhaustive search found no input that
  broke it, so it was neither killed nor shown equivalent. The partial sums are now exact and
  only the returned sum is rounded, outward, once. What remains to argue is the alternating
  series bracket and one rounding direction, both tested directly.
- **A wrong number in this file.** The Gram-matrix test was described as 102 points per model
  and then as 65; it was 72 points for six claims. It is now 74 points for seven claims (the new
  claim has eps > |b|, the points include z = 0), and the count is asserted in the test.
- **A check that was too strong.** A first draft of a new test required the strip enclosure to
  contain the `fine` enclosure; two rigorous enclosures need only intersect (a domain inside the
  disk gives exactly 36 from strips and a narrow interval around 36 from `fine`).
- **Robustness of the verdicts was not stated.** Each CONTAINED row now carries the distance of
  the `fine` enclosure from the nearer end of the engine interval; the smallest is 0.196
  (`/audit/1`), two orders above the strip resolution.

## Attempts to make the reference fail

- **Mutation sweep, second version.** Single-line mutants of `a17g2f_independent.py`: every
  `need` replaced by a no-op, every `_dn`/`_up` swapped, every `[0]`/`[1]` swapped, every
  comparison operator moved by one (`<` / `<=`, `>` / `>=`) and every `+` / `-` exchanged, one
  at a time, run against every test class except `Shipped`, which binds the code hash and
  would therefore fail on any mutant. Docstrings are not mutated.
  Result: 162 mutants, 141 caught, 21 survived. Of the 21:
  - 6 change only an inline comment.
  - 14 are equivalent, each for a stated reason: swapping the factors of a symmetric product
    or the sign of a term that is only squared (`sigma_min_le`, 3); `trace >= 0` for
    `trace > 0` where `det > 0` already excludes a zero trace (1); `>=`/`>` at a branch end
    where both branches give the same exact value (`half_plane` at d = 0, `quadrant` at
    d2 = 0) (2); `<`/`<=` that only add or merge intervals of length zero, or add an existing
    element to a set (`_union_length`, `_strip`, `slices`) (8).
  - 1 is a different but valid algorithm: `t < grid` for `t <= grid` stops the series one term
    later when a term equals the grid unit exactly; the result is still a bound of the
    requested kind.
  The first sweep of the re-review (before the new tests) left 29; the tests added for it check
  complex Gram matrices, the branch ends of `half_plane` and `quadrant`, a disk outside on each
  side, verdicts touching an interval end, strip counts on exact cases, separation off the axis
  and the additivity of widths under a deliberately wide pi (3 <= pi <= 4), where any term taken
  from the wrong end changes the width.
- **Sensitivity.** `test_the_comparison_detects_a_shift_above_the_widths` shifts the oracle cap
  by 2^-180 in both directions: the intersection is empty. Below about 2^-186 the comparison is
  blind.
- **Third sources.** pi against a 50-digit literature value and against 333/106 < pi < 355/113;
  acos, caps and the half-angle steps against `math` floats; the corner term for eleven sign
  patterns against a midpoint rule; the disk model against the Gram matrix; the area of the four
  new rows against the bounds of the R2 review.
- **Cases with a known answer.** Domain inside a disk (the area of the rectangle, from both
  methods), a quarter disk, a half disk, a band through the centre (2 (sqrt 3 + 2 pi/3)), a disk
  outside, nested disks, a lens, four quadrants against the full square.

## Limits

- Agreement is not proof; common-mode errors remain possible (same author, same parser, same
  `Fraction`; on the 122 rows of the oracle the decompositions coincide). Knight and Leveson
  (1986) measured correlated failures of independently written versions.
- `slices` has a resolution of about 10^-3 at 4096 strips.
- Overlapping disks have no closed form here (`fine` returns None, `slices` covers them). No
  stored row has overlapping disks. The unpublished stage A17g2e addresses that geometry; once
  it is published it can be compared with `slices`.
- Models: diagonal and 2x2 Jordan only, as in A17g2b. Companion and Hatano-Nelson models still
  have no oracle.
- One host for the study file (Python 3.13.18); CI runs the tests on 3.12 and 3.13.

## Second input of the same round (NoMoreAsk stage 09 / 11a), read for A18

Not part of this stage; recorded because A18 adapters will meet it.
- The interval formula T_min = T0_min + P_min t_min / C_max is the corner formula for
  P, t >= 0 and C > 0 only. For signed power (cooling) the extremes of P t / C are still at
  corners (the map is multilinear in P, t and monotone in 1/C for C > 0) but at different ones;
  the corner check covers that, the closed formula does not.
- "Result compared with a separately implemented reference" has the same structure as the
  finding above: the comparison is as strong as the two implementations are different.
