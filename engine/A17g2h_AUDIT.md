# A17g2h audit and falsification notes

## Claims under test

1. "At most 3.8 % of the width can be gained" (ADR-005, consequences). **Falsified.** The number was
   measured on direct sums at given leaves. On 96 general claims the gain is 23.6 %, on the 48
   exploration claims 21.2 %.
2. "The hard part is the verifier" (ADR-005). **Falsified for the partition certificate**, which every
   study uses: its receipt claims soundness only, and both verifiers accept any leaf that passes the
   exact check. It stays true for the map certificate.
3. "Better vectors help everywhere." **Falsified in the first trial**: 0 gain on 54 claims in the frame
   of the earlier studies. The reason became CG-F94.
4. "Metered calls are deterministic" (written in the first version of this study, and in
   `A17g2c_README.md`). **Falsified**, see below.
5. "The new search costs more metered calls." Falsified in total (-7 %), true for single claims (up to
   +7.4 %). CPU time rises.

## A correction to A17g2c (ADR-003, class R)

`A17g2c_README.md` says that meter counts are deterministic. For the generate role this is not exact.
The count of the **delivered** worker depends on the hash seed of the interpreter: with
`PYTHONHASHSEED=0` three runs give 142 184 calls, with seed 3 it is 142 188. In 108 stored runs repeated
once on each of two Python versions the generate count moved by at most 0.02 %; verify and independent counts did
not move. Certificates never changed.

Effect on decisions: none. The rule of A17g2c and A17g2d compares demand with 2 000 000 calls. The stored
demand closest to that limit is 1 975 439, 1.2 % away, sixty times the observed spread. A demand within
0.02 % of the limit could complete in one run and fail in the next.

## Errors made and corrected while building the stage

- **Floats handed to Fraction.** The first version used `limit_denominator` on floats. Under the meter
  of the workers this raises `NONEXACT_OPERAND`. Rounding now uses powers of two and integers.
- **Two soundness-relevant mutants of the exclusion survived the first tests**: slack 0 and a zero pivot
  treated as an exclusion. The code was right, nothing tested it. Now `test_equality_is_no_exclusion`.
- **Triplicate rows.** The first evaluation dropped a claim that occurred twice and took it back at the
  third occurrence. Fixed before the registration.
- **Wrong side in the post-hoc analysis** (found in review). `a17g2h_rest.locate` called a cell INSIDE when every
  value lay within the margin just above eps, although the bound had proved it OUTSIDE. The side now comes from
  the bound. The stored analysis was computed again and is byte-identical: no stored cell was affected.
- **The exploration was repeated** after the last text change in the study module, so that its header
  names the registered code. The certificates did not change.

## Not registered

- `a17g2h_rest.py` was written after the held-out runs had started and tried on exploration rows first.
- The LAPACK check and the paired CPU runs were made after the evaluation, with scripts that are not in
  the repository.
- Ad hoc trials before the exploration used families of earlier stages (grcar, kahan, companion,
  hatano_nelson, householder, frank, lesp, dense, perturbed_jordan). The frames and the thresholds of
  H4 and H6 were chosen after seeing them. No held-out family was run before the registration.

## How much each test could have failed

H2 holds by construction. H1 can only fail through a defect of a verifier or of the evaluation, because
nothing unverified is returned. H5 for n >= 3 is expected from the convexity theorem, up to rounding.
H3, H4 and H6 were open. H4 has a wide margin because the exploration had already shown 21 %.

H5 uses the exclusion of this stage to judge this stage. The tests therefore compare it with a second
implementation from the definition (leading minors of the real form of sigma_min(zI - A)^2) and with
`a17g2g_ceiling.decide`.

## Mutation sweep

Operator, boundary and guard mutants, run with the tests of the module. First sweep before, second sweep
after the tests that the first one led to.

| module | mutants | survivors, first | survivors, second | what survives |
|---|---|---|---|---|
| `a17g2h_vector.py` | 329 | 59 | 55 | comments and docstrings, equal-value ties, tolerances and stopping rules of the floating-point part, start values that are overwritten; none in the exact test or the exact exclusion |
| `a17g2h_search.py` | 37 | 7 | 4 | the size limit, and a budget guard behind an earlier one |
| `a17g2h_run.py` | 36 | 15 | 9 | docstrings, timing fields, a guard that the binding before it already covers |
| `a17g2h_study.py` | 155 | 40 | 23 | texts, constants of the held-out models (bound by the digest of the registration), one parent binding, which has a test since |
| `a17g2h_rest.py` | 50 | 12 | not repeated | docstrings, margins, ties |

The second sweep of the study module first reported 0 survivors. That was no result: one test compares the digest of
the file with the registration, so it fails for every change, also in a comment. The number above was taken without
that test, after a change of text only had been shown to survive.

## Attribution

The rule to check first what a receipt claims, and the paired, alternating timing follow the method
registers of Coworker Research / Coworkerz. "Propose numerically, accept exactly" is standard for sums of
squares (Peyrl and Parrilo 2008). The convexity of the joint range of three Hermitian forms for n >= 3 is
due to Au-Yeung and Poon (1979).
