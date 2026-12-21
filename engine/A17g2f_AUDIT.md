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
float literal.

## Attempts to make the reference fail

- **Guards and rounding, one change at a time.** 50 single-line mutants of
  `a17g2f_independent.py` (every `need` replaced by a no-op, every `_dn`/`_up` line swapped,
  every line with both `[0]` and `[1]` swapped), run against the test classes that do not read
  the code hash (`Shipped` would fail trivially): 46 caught, 4 survived.
  - 3 survivors are equivalent: in `sigma_min_le` the swap changes the sign of an imaginary part
    that is only squared, or exchanges two factors.
  - 1 survivor is open: rounding the lower power `plo` up in `_gregory`. A brute-force search over the grids q = 1 to 19
    and rational arguments with 2 x^2 <= 1 found no argument where a bound of the mutant
    becomes invalid. That is no proof of equivalence. The shipped
    code rounds `plo` down, which is the direction the argument in the docstring needs.
- **Findings of that sweep, fixed before the stage was frozen.**
  - The stop test of the series compared a power that is rounded *up* with `< 2^-q`; it can
    never be below one grid unit, so the first run did not terminate in bounded steps. Now
    `<= 2^-q`, with a step limit of 2q + 4 and the precondition 2 x^2 <= 1 that makes the
    limit provable.
  - `gaussian_identity` accepted the terms ((-1, 3),): (-1 + i)^3 = 2 + 2i has argument pi/4
    modulo 2 pi, but 3 atan(-1) is -3 pi/4. The proof needs every n >= 1; now checked.
  - A disk given as a list raised `TypeError` in the duplicate check instead of
    `INDEPENDENT_DISK`.
  - A final order guard in `slices` could not fail once every strip had passed its own guard;
    removed instead of kept untested.
- **Sensitivity.** `test_the_comparison_detects_a_shift_above_the_widths` shifts the oracle cap
  by 2^-180 in both directions: the intersection is empty. Below about 2^-186 the comparison is
  blind.
- **Third sources.** pi against a 50-digit literature value and against 333/106 < pi < 355/113;
  acos, caps and the half-angle steps against `math` floats; the disk radius against the Gram
  matrix at 65 rational points for each of six claims, plus one point on the circle and one 10^-9
  outside it.
- **`slices` on cases with a known answer.** Domain inside a disk (exactly 16), disk outside
  (exactly 0), nested disks (the union is the big disk), a lens (more than one disk, less than
  two), four times a quadrant against the full square.

## Limits

- Agreement is not proof; common-mode errors remain possible (same author, same closed form for
  the segment in `fine`, same parser, same `Fraction`). Knight and Leveson (1986) measured
  correlated failures of independently written versions.
- `slices` has a resolution of about 10^-3 at 4096 strips; it decides the stored verdicts
  because engine intervals are far wider (the narrowest margin in the 126 rows is reported per
  row in the JSON through the interval and the bounds).
- The four newly decided rows rest on `slices` alone. The closed form for a disk crossing
  several edges is not implemented here (the unpushed A17g2e branch addresses that geometry);
  once it is published the two can be compared.
- Models: diagonal and 2x2 Jordan only, as in A17g2b. Companion and Hatano-Nelson models still
  have no oracle.
- One host, deterministic exact arithmetic; the study file is byte-identical on recomputation
  (Python 3.13.18; CI runs 3.12 and 3.13).

## Second input of the same round (NoMoreAsk stage 09 / 11a), read for A18

Not part of this stage; recorded because A18 adapters will meet it.
- The interval formula T_min = T0_min + P_min t_min / C_max is the corner formula for
  P, t >= 0 and C > 0 only. For signed power (cooling) the extremes of P t / C are still at
  corners (the map is multilinear in P, t and monotone in 1/C for C > 0) but at different ones;
  the 16-corner check covers that, the closed formula does not.
- "Result compared with a separately implemented reference" has the same structure as the
  finding above: the comparison is as strong as the two implementations are different.
  Worker rationals against integer arithmetic with gcd is a real difference of representation,
  not of formula.
