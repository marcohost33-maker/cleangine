# Cleangine A17g2d — disclosures, deviations, review findings and limits
17.12.2026 · RELEASE HOLD

## Scope
A17g2d adds analysis code, one erratum, one pre-registered study and its documents. It changes no
delivered file, no ledger rule, no planning default, no proof kernel and no authorization. Every
engine run used the delivered A17d/A17f path, read back with the strict A17g reader; every demand
measurement used the delivered `a15_worker.py` with lifted limits only. Statements are about the
synthetic models named in `A17g2d_README.md`; they are single measurements on one host.

## Order of events
| Time (UTC, 17.12.2026) | Event |
|---|---|
| before 23:14 | code written; tested on stored A17g2c rows, synthetic rows and one 3x3 pilot matrix that is not a held-out model |
| 23:14 | erratum and exploration written (`A17g2d_ERRATUM_A17g2b.json`, `A17g2d_EXPLORATION.json`); stored rows only |
| 23:14 to about 23:17 | guard-removal check of the new modules (incident below); registration text extended by the disclosure; registration regenerated |
| 23:18:45 | commit 8b6035d with code, erratum, exploration and `A17g2d_PREREGISTRATION.json` (digest `4b721483dbd7...`) |
| 23:18:47 | push of 8b6035d (GitHub activity API: `branch_creation`, `after 8b6035d`) |
| 23:18:52 to 23:30:30 | held-out phase, one pass, nothing repeated, no other job on the machine (`A17g2d_HELDOUT.json`) |

The code SHA-256 recorded by the held-out phase equals the registered one for all five files
(`a17g2d_cost.py`, `a17g2d_study.py`, `a17g2d_families.py`, `a17g2c_cost.py`, `a17g2c_study.py`);
the held-out phase refuses to start otherwise (`HELDOUT_CODE_CHANGED`) and refuses any model list
other than the registered one (`HELDOUT_MODELS`).

## Incident before registration
A guard-removal check replaces each `need(...)` of the new modules in turn by a no-op and runs
`test_a17g2d`. With `HELDOUT_CODE_CHANGED` removed, the test that feeds a forged registration to
`main` started the registered held-out loop in a child process. The check was stopped by hand
after less than three minutes. The child's output went to a pipe that was never printed or read,
it writes its result file only at the end, and nothing was written (verified: no output file, no
temporary workspace left). The killed check did not restore the mutated line; it was restored by
hand and verified (no mutant left in any module, hash recomputed). The test was then changed so
that the job functions raise at once if the loop is reached; with that, both loop guards are
killed by the check without starting a job. The incident is part of the registered disclosure. No
demand or run result of a held-out model was seen before the registration.

## Deviations from the registration
None in the registered model, design, hypotheses or analysis code. One correction of the pre-registration exploration was made after review (next section). The documents
(`A17g2d_README.md`, this file, the registers) were written after the held-out phase.

Choices made before registration after looking at stored data, all disclosed in the registration
and kept on record in `A17g2d_EXPLORATION.json`: the pooled rows, the leave-one-family-out
envelope, and not adopting the leaf-count regressor, the n >= 3 fit and a generate-only test. The
margin (1.25), the rule and the H1 to H6 thresholds were taken over from A17g2c unchanged; in
particular the H3 threshold was not lowered although the exploration had shown the design at it.

## Changes after the held-out run (review of PR #5, 18.12.2026)
Made while the stage is under review (ADR-002, point 5), classified by ADR-003:

| Finding | Class | Remedy | Effect |
|---|---|---|---|
| `a17g2d_study.leaves_at` returns 1 + 3 splits; `a9_search.generate` keeps one of the two axis splits, so a split adds one leaf and the bound is 1 + splits (automated review, P2) | A (exploration of stored rows) | `a17g2d_posthoc.py`, `A17g2d_EXPLORATION_CORRECTION.json`; the registered file is not edited (its hash is in the registration and in the held-out file) | The registered exploration and its reading were wrong about the leaf regressor ("far fewer", 89 admissions). Corrected: equivalent (112 against 110, same coverage; post hoc on the held-out rows identical). The model choice did not depend on it being worse; it was frozen before the held-out runs and is unchanged. No hypothesis reads the exploration. |

The bound is checked on all 195 stored demand rows (none above 1 + splits, 142 at it) and on one
real generator run (`test_real_generator_adds_one_leaf_per_split`).

## Review findings carried over from PR #4 (A17g2b, A17g2c), classified by ADR-003
| Finding | Class | Remedy | Status |
|---|---|---|---|
| `a17g2b_oracle.py:130` area bounds truncated, do not enclose (automated review, P2) | R (report) | erratum `A17g2d_ERRATUM_A17g2b.json`; `a17g2d_bounds.report` for new code | corrected; 126 of 126 verdicts unchanged |
| `a17g2b_study.py:217` file mode 0o644 (CodeQL `py/overly-permissive-file`) | S (static alert) | dismissed: public, non-secret study output; umask only narrows; `O_EXCL` blocks writing through an existing path | reason recorded here and in ADR-003; the alert itself must be dismissed by the owner (this session has no access to code-scanning alerts) |
| `a17g2c_study.py:253` same | S | same; the file is named by hash in `A17g2c_PREREGISTRATION.json`, an edit would orphan that registration | same |

New code writes study outputs with `open(path, 'x')` and sets no mode.

## Findings of the self-review of this stage
- **H3 passed by one case** (40 of 53, threshold 39.75). The threshold was fixed before and is
  reported as met, but the margin of usefulness is thin; a calibrated model buys coverage with
  admissions (40 against 44 for the A17g2c model on the same cases).
- **Generate headroom is small** (largest measured/upper 0.86). The verify and independent
  envelopes are wide (0.69, 0.80) and only decide at n = 8, where generate refuses as well.
- **Failure reasons are not retained by the engine.** The ledger stores `Invalid` for every
  failed compute operation; the cause (call limit, bit limit, CPU, memory) is inferred from the
  measured demand. All 10 failures had measured demand over the call limit in some role and epoch
  (H2), so the inference holds here, but a run that fails for another reason would not be told
  apart. Needs an engine change; gate `failure_reason_retained` stays OPEN.
- **Normalisation is a distribution shift by design.** frank, lesp and dense are scaled to a
  Gershgorin radius <= 2; earlier families were shifted left by their Gershgorin bound. This makes
  the test harder, not easier; it also means the results are about these normalised matrices.

## Checks run
- `test_a17g2d`: every `need` in the four new modules removed one at a time; each removal fails
  at least one test (20 guards, including the two of `a17g2d_posthoc.py`).
- Erratum recomputed from the stored file by the test suite; exploration recomputed with a
  tolerance of 1e-6 for floats; registration rebuilt from the stored rows and compared field by
  field; held-out analysis recomputed from the stored rows.
- Full suite and manifest check: see the repository README (normal and `-O`).

## Limits
One run per cell; one host; synthetic models; eps 1/2; n <= 8; work <= 129; arithmetic and bit
limits only. Nothing here is a production qualification. Planning defaults are unchanged.
