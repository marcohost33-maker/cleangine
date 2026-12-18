# Cleangine A17g2c — disclosures, deviations and limits
14.12.2026 · RELEASE HOLD

## Scope
A17g2c adds analysis code, one pre-registered study and its documents. It changes no delivered
file, no ledger rule, no planning default, no proof kernel and no authorization. Every engine run
used the delivered A17d/A17f path and was read back with the strict A17g reader; every demand
measurement used the delivered `a15_worker.py` unchanged, with lifted limits only. Statements are
about the synthetic models named in `A17g2c_README.md`; they are single measurements on one host.

## Order of events
| Time (UTC) | Event |
|---|---|
| before 20:31 | code written and tested on training models only (`companion-3` 1x33, `companion-7` 1x33, 1x129, 2x65; demand of `hatano_nelson-8` at work 33 and 65, disclosed in the pre-registration) |
| 20:31 | training phase, 75 rows (`A17g2c_TRAINING.json`) |
| after 20:31 | regressor changed from work to reported probes after looking at the training rows; analysis extended (chained demand, H6, bit limit in H2); tests written |
| 20:36:15 | commit 6e5407c with code, training data and `A17g2c_PREREGISTRATION.json` (digest `acbe2d3685e7...`); the time is the commit time |
| 20:36:17 | push of 6e5407c (GitHub activity API, `before 8df0a4d`, `after 6e5407c`), 4 s before the held-out phase; its CI run 49386803121 started 20:36:23 and ended green 20:38:42, during the held-out phase |
| 20:36:21 to 20:45:20 | held-out phase, one pass, nothing repeated (`A17g2c_HELDOUT.json`) |

The code SHA-256 in the pre-registration equals the one recorded by the held-out phase: the code
did not change between registration and held-out run. The training file records an earlier code
state (before the regressor change); the demand path did not change, and
`test_demand_reproduces_a_training_row` reproduces a stored training row with the final code.

## Changes after review (15.12.2026)
Made after the held-out run and before merge, while the stage is under review (ADR-002, point 5):
- `predict` rejects a margin that is not finite or below 1 (`PREDICT_MARGIN`). Before, a margin of
  0 or below made every upper prediction 0 or negative, so any epoch was admitted. The margin is a
  safety factor on top of the residual envelope; below 1 it would shrink the upper prediction. The
  registered model has margin 1.25 and passes.
- Tests: the margin guard, and the two `FIT_DESIGN` conditions that had no test (at least three
  distinct probe counts; integer probe counts), each violated alone. `test_a17g2b` now asserts the
  status of the midpoint candidate before it reads `agree` (no engine change).


Second review round (17.12.2026), same rule:
- `predict` also rejects a coefficient or a max residual that is not finite (`PREDICT_MODEL`).
  Before, an intercept of `-inf` made the upper prediction 0 and admitted every epoch, the same
  fail-open as a margin of 0; `nan` refused without a reason.
- `predict` returns an infinite prediction where `math.exp` would overflow (exponent above 709),
  so such a model keeps the requested profile (`PREDICTED_OVER_CAP`) instead of raising
  `OverflowError`. Below that bound the arithmetic is unchanged, so every stored prediction stays.
- `fit` requires a positive integer dimension and positive integer meter counts (`FIT_DESIGN`);
  before, 0 ended in a bare `ValueError` from `math.log` and a float count was fitted silently.
- `test_a17g2b`: the decision guard of the midpoint runner is tested with the source runs stubbed.
  Before, the test ran two real 1x9 jobs first; on a loaded host one of them could pass its 15 s wall
  cap and end `HOLD_FAILED`, which raised `MIDPOINT_SOURCE` and failed the test for the wrong reason.
- The order-of-events table now separates commit time and push time.

Consequence for the code binding: `a17g2c_cost.py` no longer has the SHA-256 that the
pre-registration and the held-out file record (`e6e6001151425ace...`, commit 6e5407c). The held-out
results were produced by that recorded state. With the current code, `test_heldout` recomputes all
60 stored predictions and `test_training_and_preregistration` the training envelope; both still
match.

## Disclosures
1. **Known outcomes.** `hatano_nelson` was the A17g2 held-out family. Its A17g2 outcomes up to 2x33
   and 1x66 were known, among them `hatano_nelson-8` failing at 1x65 and completing at 1x33, and
   the generate demand of `hatano_nelson-8` at work 33 and 65. `grcar`, `kahan` and `householder`
   were never run before. The `companion-7` 2x65 failure was seen while testing the code.
2. **Model choice after training.** The regressor (probes instead of work) was chosen after seeing
   the training rows, before any held-out run; the margin 1.25 and the max-residual envelope were in
   the code before training. Stated in the pre-registration (`model_choice`).
3. **Failure reason.** The authority records a failed compute operation only as `Invalid`. That the
   7 failures are arithmetic-limit failures is inferred from H2 (demand over the limit in exactly
   these runs), not read from a stored reason. The A15 job keeps the detailed reason in its own job
   file, which the A17 path does not retain.
4. **Savings are descriptive.** Metered calls, wall time and reservations saved by the rule were
   not registered hypotheses; they are computed from the stored rows after the run.

## Negative result: H4 rejected
The registered calibration criterion (per role, at least 95 % of the 60 held-out demand rows at or
below the upper prediction) fails for verify: 56 of 60. Exceedances: `kahan-3` at work 129 (+19 %)
and 65 (+3 %), `hatano_nelson-3` at 65 (+19 %), `grcar-3` at 65 (+1 %). Generate and independent
pass with 60 of 60. The verify and independent costs grow with n much more slowly in the held-out
families than in the companion family that dominates the fit (median ratio measured/central for
independent 2.02 at n = 3, 0.35 at n = 8). The upper envelope uses in-sample residuals of one set
of families; under a change of family the residuals are not exchangeable, so no coverage level
can be claimed (see below).

## Placement against known methods (web research, 14.12.2026)
- Fitting counts of executed operations as power laws of input features is the approach of
  trend-prof (Goldsmith, Aiken, Wilkerson, FSE 2007,
  https://web.stanford.edu/class/archive/cs/cs295/cs295.1086/papers/trend-prof.pdf). Here the
  count is the A10 meter itself, which is what the limit acts on, so no proxy is needed.
- Predicting the cost of an algorithm run from instance features is an empirical performance model
  (Hutter, Xu, Hoos, Leyton-Brown, Artificial Intelligence 2014, https://arxiv.org/abs/1211.0906).
  Their evaluation on unseen instances and configurations corresponds to the held-out families here.
- Admitting an action only when a conservative upper bound fits the budget is the gate used with
  conformal margins in recent work. Split conformal prediction gives coverage >= 1 - alpha under
  exchangeability; under covariate shift a weighted variant is needed (Tibshirani, Barber, Candes,
  Ramdas, NeurIPS 2019, https://arxiv.org/abs/1904.06019). A new family is such a shift, which is
  consistent with H4 failing for verify while the in-sample envelope covers every training row.
- Consequence for the next stage: calibrate the margin on residuals of families not used for the
  fit (leave one family out), use the leaf count as regressor for verify and independent, and test
  the result on new families again before any coverage statement.

## Why safety did not depend on calibration
A wrongly admitted single epoch would fail closed: HOLD_FAILED, no certificate, a lost reservation.
It could not produce a wrong cell. In this study the admitted single epochs never failed (H1), and
verify, where calibration fails, never exceeded 43 % of its limit.

## Limits
- One run per cell, one host (4 CPUs, Python 3.13.18), synthetic models, one domain, eps 1/2.
- CPU and wall time are not modelled. The per-role RLIMIT_CPU of 4 s and the 15 s operation
  deadline did not bind in any run here; on a slower host they might bind before the arithmetic
  limit.
- The model is valid for n <= 8 and work <= 129 (argument guard), with n = 8 an extrapolation.
- The rule is not wired into planning (`a17g_adaptive` planning defaults unchanged). Wiring it in
  would change what a plan is allowed to choose and needs its own design review.
- No Lean/FLINT, no Windows, no authorization. Earlier gates unchanged.
