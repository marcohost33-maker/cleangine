# A17g2j audit and falsification notes

## Claims under test

1. "Choosing where to split is the only lever left for the interval width" (roadmap, after A17g2h). **Confirmed in part.** Planning the
   splits takes 16.9 % off the width. Of the rest at most 15.3 % can still be gained inside the present contract, by any means, summed over
   these claims; for a single claim the bound leaves up to 50 % open.
2. "The planned search is never wider than the greedy one." **Falsified in round 1**, by one of 160 claims at 33 probes. After the
   correction not falsified on 160 new claims. It stays an observation.
3. "Every search of this repository ends." **Falsified in round 2.** See the correction to A17g2h below.
4. "The optimal partition needs the exact classification of all boxes." Falsified: 3368 probes for 160 claims, 21 per claim, where
   all boxes would be up to 769 per claim.
5. "The greedy search is far from the best partition." True with few probes, not in general: in the frames shifted and coarse the planned
   search gains 3.5 % and 1.9 %.

## Round 1: why H2 fell

`sparse-2-coarse` is a diagonal 2x2 matrix with two small disks in a large domain. The guess looked at nine points of a box. In large boxes
all nine lay outside while a disk lay between them, so the plan hoped for OUTSIDE, and 28 of 33 probes were refused. Two
corrections, both in the guess only:

- For diagonal and Jordan matrices the closed formulas of the classifier are asked directly; they cost a few operations.
- For all others the guess now evaluates the two OUTSIDE tests themselves in floating point, and a tie at the boundary is settled exactly.

On the 240 claims known by then the corrected search was never wider. That is no evidence, because the correction was made with them in view;
therefore round 2 with other families (ADR-003, decision 4).

## Round 2: why nothing was decided

For `hanowa-8-wide` the runs `greedy`, `plan`, `plan_small` and `plan_tiny` ended at the time limit of 120 s. By the registered rules a claim
without an answer decides nothing, so all hypotheses became inconclusive, although on the other 159 claims the planned search was never
wider. The rule was not softened afterwards. The present code answers the claim (`A17g2j_REVISIT.json`).

## A correction to A17g2h (ADR-003, class M, no stored value affected)

`a17g2h_vector.polish` improves a vector by steps along other vectors and halves the step only when no step helps. The vector is not
normalised: it can grow without end along one direction while the value approaches a limit it never reaches. For one box of
`hanowa-8-wide` it still makes progress of one unit in the eleventh digit after 20 000 rounds. The search then runs until a time limit stops it.

- Affected: `a17g2h_search.generate` and `upgrade`, the vector proposal only. No certificate can be wrong: every leaf passes the exact test,
  and a run that is stopped writes nothing.
- Not affected: the stored results of A17g2h, where all 96 claims were read.
- Remedy: `a17g2j_vector` runs the same code with at most 400 rounds; the longest descent on a sample of 40 known claims took 146. The files of A17g2h stay
  as they are (ADR-002). **Use the search of this stage instead of `a17g2h_run.py`**, or keep the time limit.
- Tests: `test_the_old_descent_does_not_end`, `test_same_descent_where_the_old_one_ends`, `test_only_the_descent_differs`.

## An independent second computation

`scripts/flint_replay.py` proves the decided cells again in ball arithmetic with other arguments. It now also reads the compressed rows of this
stage: 2577 different delivered certificates, 28 385 decided cells with 6 new certificates, 0 contradictions. On the first pass 25 OUTSIDE cells
in 10 certificates were left open. They are not wrong: at a corner of `hilbert-8-narrow` sigma_min^2 lies only 3e-21 above eps^2, and halving
does not get there. An argument with the values at the four corners closes them; those cells are counted on their own.

## Errors made and corrected while building the stage

- **Impossible INSIDE boxes were probed.** The first version was wider than greedy at 33 probes on exploration claims. The guess now
  uses a necessary condition for every vector of the bank.
- **The bound skipped points exactly on the boundary**, where the floating-point sign is 0. It now asks the exact side. For the unit disk the bound
  then equals the width.
- **Two exploration runs were discarded** because the code changed afterwards. Only the last one is stored, and its header names the code of round 1.
- **Round 2 was first put together while one shard was still running** (159 lines). That file and its evaluation were deleted and made again from the
  complete shards. No run was repeated.
- **A guard of the second computation had no test**: without it the corner argument could have confirmed a wrong INSIDE claim. The code was right; now
  `test_corners_never_speak_for_inside`.

## Not registered

- The corner argument of `flint_replay.py`, the breakdown by frame and family beyond H7, and all numbers of `A17g2j_REVISIT.json`.
- Frames, sizes and thresholds were chosen after the exploration on families of earlier stages. The threshold runs with 17 probes were added to H2
  before round 2.
- After round 1 the rows of earlier rounds were compressed (`.jsonl.gz`). The registration of round 2 names the uncompressed files; their digests are those of
  the content (`test_registrations_name_what_was_known`).

## How much each test could have failed

H1 can only fail through a defect of a verifier, the bound or the evaluation, because nothing unverified is returned; the part "not
below the bound" compares two programs that share the arithmetic of `a14_checker` and nothing of the search. H2 was open and failed once. H3 to H7 were
open, with wide margins after the exploration, except H6 (15.3 % against 25 %).

## Mutation sweep

Operator, boundary, constant and guard mutants, run with the tests of the module.

| module | mutants | survivors | what survives |
|---|---|---|---|
| `a17g2j_plan.py` | 339 | 55 | tolerances and tie rules of the floating-point guess, limits of the loops, order of equal plans, one guard behind another |
| `a17g2j_search.py`, `a17g2j_vector.py` | 56 | 9 | counters of the telemetry, the number 400, equal-value ties, a self-check behind the plan |
| `a17g2j_bound.py` | 177 | 27 | size limits, choice of the points that are tried, telemetry; **none in the soundness part of `check`** |
| `a17g2j_run.py` | 41 | 24 | timing fields, limits, messages |

**Correction after an independent review (2026-12-28).** The table was read too kindly. In `bound.check` the call of the independent checker had no test that failed
without it: a certificate with its interval shrunk to the bound would then have passed as `optimal`. The code was right, the test was missing; now
`test_the_certificate_is_verified`. In `run` the survivors were not only timing fields and messages, but also the binding of both receipts and the check of the
transition, and in the worker the limits of the operating system; now `test_every_guard_of_a_run` and `test_the_worker_limits_itself_first`. Each of the six guards was removed once, and its
test failed.

The same review computed 16 bounds of round 3 again with its own elimination and its own program (all equal) and ran 400 random claims through search, verifiers
and bound without a rejection. A known limit: `bound --check` accepts a point more than once, so a file with the allowed 4096 points per side can take about
a minute.

`plan`, `search` and `vector` were swept in their final form, `bound` and `run` once, before some tests were added (they have not changed since).

## Attribution

Planning on optimistic estimates and evaluating only what the plan uses is known for shortest paths as lazy search (Dellin and Srinivasa 2016;
Haghtalab et al. 2017). Optimal dyadic partitions by dynamic programming are known from classification trees (Scott and Nowak 2003; Hush and
Porter 2010). Exclusion regions for pseudospectra go back to Koutis and Gallopoulos. For a planned certified partition of a pseudospectrum, or a lower bound for all such
partitions, the search found nothing; that is a statement about a search of titles and summaries, not about the literature.
