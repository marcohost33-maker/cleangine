# Cleangine A17g2 — audit, falsification and limits
14.12.2026 · RELEASE HOLD

## Scope
A17g2 adds analysis code, one study and its documents. It changes no delivered file, no ledger
rule, no proof kernel and no authorization. Every engine run used the delivered A17d/A17f path and
was read back with the strict A17g reader. The statements below are about 20 synthetic benchmark
models on one domain; they are measurements and exact computations, not proofs about the engine
in general.

## What was fixed before the runs
`A17g2_PREREGISTRATION.json` (digest 34594c62...9bc57) was committed and pushed before the first
confirmatory run: hypotheses H1 to H6, effect sizes, the decision rule with its acceptance and
rejection criteria, the held-out family, the run order, the bootstrap, and the handling of failed
runs. `test_preregistration_is_frozen` binds the file to the code and to the digest.

## Disclosures and deviations
1. An exploratory probe (4 preset models, 8 profiles) and a reading of `a9_search.py` preceded
   the plan. The hypotheses were formed afterwards. Four training models coincide with probed
   presets; their results are replication. This is stated in the plan itself.
2. Two smoke runs of `jordan-b8` (1x9, 2x9) tested the runner before the study. Both cells were
   part of the probe.
3. The exact-geometry series (level a) was computed once during development with the epsilon
   label as tie-break id. The registered tie-break (claim digest) was used for the reported
   numbers. With the label the digest-ordered prefix happened to coincide with the greedy batch.
4. While the held-out profile phase ran, the new test module was executed twice on another CPU
   core and two commits were made. The study process was pinned to its own core. An influence on
   single timings cannot be excluded; partitions and intervals are unaffected.
5. The midpoint predictions were derived from the probe of the same model at epsilon 1/2. They
   test whether the transferred regions nest as expected, not an independent forecast.
6. The cells of the level-b series were not stored. Per-candidate results of that level can be
   recomputed at kernel level only (`a17g2_posthoc.py`, 30 of 30 registered rows reproduced for
   the 2x2 models). A later runner should keep the cells.
7. No run was repeated or replaced inside the registered tables.

## Findings against the hypotheses
- **H1, H2, H3**: no counterexample in 318 completed runs. The epoch structure changes a result
  only through the rounding in CG-F55. Equal probe totals can still differ (2x11 against 1x22).
- **H4**: supported at both levels. The effect is overhead driven: a second epoch repeats the
  fixed cost of a compute and a query operation. The ratio therefore falls as the arithmetic
  grows (training 2.03, held-out 1.75; for `hatano_nelson-8` 2x17 against 1x33 it is 1.75, 2x9
  against 1x17 it is 1.46). It must not be read as "two epochs cost twice as much" in general.
- **H5**: deviations occur only where the search saturates (`diagonal-1`: 13 leaves,
  `diagonal-3`: 16 leaves at 16 predicted splits).
- **Rule R**: rejected by the registered criterion (1 counterexample in 25). The rule as written
  claimed too much. A restricted reading, single epoch while the per-operation caps hold, is a
  post hoc statement and needs its own test.
- **H6a**: supported. **H6b**: not supported, below the reference in 22 of 60 cases.

## Post hoc diagnostics (exploratory, not registered)
- **Failed held-out runs.** `hatano_nelson-8` with 1x65 was run once more outside the tables: the
  same `HOLD_FAILED`, the compute event carries `Invalid`. `a15_job.py` with `--work 65` on the
  same claim reports `ArithmeticLimit: ARITHMETIC_OP_LIMIT`; with `--work 33` the generate stage
  uses 1 440 574 of 2 000 000 metered calls. The search kernel alone completes 65 probes in 1.5 s
  CPU with the interval of 2x33. So the failure is the arithmetic cap of one operation, not time.
- **Coverage series.** `A17g2_POSTHOC.json`: at 33 probes 435/503 (86 %) of the newly resolved
  area of the 2x2 models is OUTSIDE area. OUTSIDE transfers to smaller epsilon only, so a large
  epsilon covers the candidates below it and the median has no advantage. Best single candidate:
  3/8 in five series, 11/16 in three, 5/8 in one, 1/2 in none; one series gains nothing at all.
  At 65 probes the picture is mixed. A simple replacement rule does not follow from these data.

## Assumption audit
| Assumption | Status |
|---|---|
| Four probes per split attempt, one root probe per fresh epoch, cache per epoch | read from the code, confirmed by 318 runs and by the kernel test |
| Partition is a deterministic function of claim and predicted splits | confirmed in the registered scope (H1; 20 of 20 repeated cells identical) |
| A single epoch completes wherever several epochs do | **refuted** (arithmetic cap) |
| Cells are independent and labelings uniform under the inclusion order | model assumption; adequate with an ideal classifier, **not** with the engine at 33 probes |
| A sampled candidate resolves its cells (rho = 1) | **refuted** for the engine; INSIDE is resolved far less often than OUTSIDE |
| Wall time of one run measures consumption | single measurements; dominated by fixed process and ledger overhead for small models |

## Threats to validity
One host, one run per cell, no repeated timing. Families and models were chosen by the authors
of the plan; the held-out family is one family. One domain, one epsilon for the profile phases.
The bootstrap has 5 to 15 units. The exact-geometry level covers Jordan blocks only. All four
reservation fields are planning ceilings; consumption is observed as time only, the ledger does
not expose consumed probes or arithmetic calls per case.

## Regression and drift
The A17g manifest and its pin are unchanged; `scripts/check_manifest.py` verifies both and the
stage manifest. The full suite was run in normal and optimized mode after the stage was added
(result in the pull request). No delivered API changed; `a17g_adaptive.decide` and `initialize`
still use the width rule.

## Sources
- G. L. Nemhauser, L. A. Wolsey, M. L. Fisher, An analysis of approximations for maximizing
  submodular set functions I, Mathematical Programming 14 (1978) 265-294,
  DOI 10.1007/BF01588971 — greedy bound used in CG-F59.
- D. Golovin, A. Krause, Adaptive submodularity: theory and applications in active learning and
  stochastic optimization, JAIR 42 (2011) 427-486, DOI 10.1613/jair.3278 — adaptive variant;
  relevant once batches are chosen round by round. Not implemented here.
- S. Khuller, A. Moss, J. Naor, The budgeted maximum coverage problem, Information Processing
  Letters 70 (1999) 39-45; M. Sviridenko, A note on maximizing a submodular set function subject
  to a knapsack constraint, Operations Research Letters 32 (2004) 41-43 — needed for
  non-uniform costs (mixed profiles). DOIs not verified in this stage; not implemented.
- N. Linial, M. Saks, Searching ordered structures, Journal of Algorithms 6 (1985) 86-103 —
  central elements of partial orders; background for the median choice on a chain.
- L. N. Trefethen, M. Embree, Spectra and Pseudospectra, Princeton University Press 2005 —
  definitions; the Jordan disk CG-F57 is derived in `a17g2_coverage.py` and tested.
- B. A. Nosek et al., The preregistration revolution, PNAS 115 (2018) 2600-2606,
  DOI 10.1073/pnas.1708274114 — separation of confirmatory and exploratory analysis.
- Project report Cleangine Gesamtbericht Rev05 (2026-12-14), chapters 7, 8 and 11 — questions
  and counterexample that this stage tests.
No directly comparable published method for certified inclusion and exclusion regions of
pseudospectra with batch planning was found; absence of a finding is not proof of novelty.

## Open
Cost model for metered arithmetic per probe; resolution model with separate INSIDE and OUTSIDE
rates and a new registered test before any change of the decision path; mixed profiles and
non-uniform costs; repeated timings on a quiet host; storing series cells; A17g3 project
authority; all open gates of `A17g_RELEASE_GATES.json`. No production release.
