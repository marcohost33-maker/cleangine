# Cleangine A17g2c — arithmetic cost model per probe and the capped single-epoch rule (14.12.2026)

RELEASE HOLD. Analysis only. Additive stage (docs/ADR-002) on top of A17g2b: no delivered file, no
ledger rule, no planning default, no proof kernel and no authorization changes. Linux/POSIX, Python
standard library.

## Why this stage

A17g2 tested the rule "replace k x w by the single epoch with the same predicted splits" and
rejected it: `hatano_nelson-8` completes with 2x33 and fails with 1x65 (A17g2 NR01). The roadmap
asked for the cause, a cost model per probe and a registered test of a restricted rule.

The cause is a per-role limit (CG-F66). One compute operation reserves `3 * ops` metered arithmetic
calls; each worker role (generate, verify, independent) runs with a meter limit of `ops` calls and
`bits` bits per epoch. With the delivered `a16d_examples/compute.json` that is 2 000 000 calls and
8192 bits per role. A deep single epoch can exceed it; a failed reservation is not refunded.

Questions:

1. Can the metered demand per role be measured exactly before a run, and does it explain which runs
   fail?
2. Can a model fitted on other families predict it well enough to admit a single epoch safely?
3. How much does the admitted single epoch save, and does it give the same partition?

## Method

- **Exact demand** (`a17g2c_cost.demand`, `demand_chain`, CG-M53). The delivered `a15_worker.py`
  runs in its three modes with the limits lifted (20 000 000 calls, 32768 bits), on the claim bytes
  a job would use, chained over epochs exactly as a job chains certificates. The meter count is
  deterministic, so it is the count a capped run reaches. A10 `Meter.charge` raises at call
  `ops + 1`, native kernels receive the remaining budget: a role completes iff its calls are
  `<= ops` and its peak bit bound is `<= bits`.
- **Cost model per probe** (`a17g2c_cost.fit`, `predict`, CG-F64). Per role, least squares of
  log(calls) on 1, log(n), log(p), where p is the generator's reported probe count. The upper
  prediction adds the largest training residual and a fixed margin of 1.25, and is evaluated at
  p = work: the job rejects a probe report above work, so work bounds the probes of an epoch.
  Many training epochs stop early (all `diagonal`, most `jordan` models and `companion` 5 to 7 at
  work 129), which is why probes and not work is the regressor. That choice was made after looking
  at the training rows and before any held-out run; it is disclosed in the pre-registration.
- **Capped rule** (`a17g2c_cost.rule`, CG-F65). Replace k x w by 1 x (1 + 4 splits(k, w)) iff
  every role's upper prediction is within the per-role limit and 1 + 4 splits <= 129; otherwise
  keep k x w.
- **Study** (`a17g2c_study.py`, CG-M54), three phases, each written once:
  - *training*: demand of the A17g2 training families `jordan`, `diagonal`, `companion`
    (15 models, n = 2 to 7) at eps 1/2 and work 9, 17, 33, 65, 129: 75 rows, 0 errors;
  - *register*: fit, rule, held-out design, hypotheses H1 to H6 and disclosures frozen in
    `A17g2c_PREREGISTRATION.json` (digest `acbe2d36...`), committed and pushed in 6e5407c before
    any held-out run;
  - *held-out*: 20 models never used for fitting: `hatano_nelson` (the A17g2 held-out family, n =
    3, 4, 5, 6, 8; some outcomes known, disclosed) and `grcar`, `kahan`, `householder` (same sizes,
    never run before). Per model: demand at work 33, 65, 129, chained demand at 2x17, 2x33, 2x65,
    and real engine runs at 1x33, 1x65, 1x129, 2x17, 2x33, 2x65 through A17d workspace, A17f
    start/step/finalize and `a17g_adaptive.strict_records` (120 runs), seeded order 20261215.

Frozen model (75 training rows; coefficients a, b, c; largest and rms residual of log calls):

| Role | a | b (log n) | c (log probes) | max residual | rms |
|---|---|---|---|---|---|
| generate | 5.546 | 2.599 | 0.855 | 0.344 | 0.127 |
| verify | 1.464 | 4.013 | 0.720 | 1.546 | 0.332 |
| independent | 0.359 | 4.698 | 0.971 | 0.807 | 0.337 |

## Results (pre-registered, held-out)

All numbers are in `A17g2c_HELDOUT.json`; `test_a17g2c.py` recomputes the analysis from the stored
rows. 120 runs, 113 COMPLETE, 7 HOLD_FAILED (all n = 8: `kahan-8` 1x65, 1x129, 2x65;
`hatano_nelson-8` 1x65, 1x129, 2x65; `householder-8` 1x129). 0 demand errors, peak bit bound
<= 1154 of 8192. Wall time of the whole phase 9 minutes.

| Hypothesis | Registered criterion | Result | Verdict |
|---|---|---|---|
| H1 safety | 0 failures among single epochs predicted feasible | 44 predicted feasible, 0 failed | **supported** |
| H2 mechanism | run completes iff calls <= limit and bits <= limit in every role and epoch | 120 of 120 runs agree (single and two-epoch) | **supported** |
| H3 usefulness | >= 75 % of the feasible single epochs admitted | 44 of 55 (80 %) | **supported** |
| H4 calibration | per role, demand <= upper in >= 95 % of 60 rows | generate 60/60, independent 60/60, verify **56/60** | **rejected** |
| H5 descriptive | median ratio measured/central; partitions | generate 0.84, verify 1.77, independent 0.60; admitted single epoch has the partition of its pair in 44 of 44 (55 of 55 comparable pairs) | — |
| H6 identity | engine meter = lifted measurement in every committed epoch | 171 of 171 | **supported** |

**What the rule decided.** Of 60 requested two-epoch profiles the rule replaced 44 by the single
epoch (0 of them failed) and kept 16. In 11 kept cases the single epoch would have completed
(missed saving); in 2 kept cases (`hatano_nelson-8` and `kahan-8` at 2x65) both profiles fail, so
nothing could be saved. The chosen profile completes in 58 of 60 cases, the requested one also in
58 of 60.

**Saving (descriptive, not registered).** Over the 44 replaced pairs: metered calls 21 751 199
instead of 32 073 672 (factor 0.68, per pair 0.50 to 0.89), runner wall time 62 s instead of 119 s
(0.52), 44 instead of 88 compute operations and reservations.

**Why H4 fails.** The verify demand of the n = 3 models of `kahan`, `hatano_nelson` and `grcar` is
above its upper prediction (by 1 % to 19 %). By dimension, the median ratio measured/central of
verify falls from 4.98 (n = 3) to 0.99 (n = 8), of independent from 2.02 to 0.35: the n exponents
fitted mostly on the companion family (4.0 and 4.7) are too steep for these families. Generate is
calibrated within 0.74 to 0.90 at every n. Verify never came near its limit (largest 43 % of it),
so H4 does not change any decision here; it is still a registered hypothesis and stays rejected.

**Why the rule is conservative.** The 11 missed single epochs are 7 at n = 8, where independent
is extrapolated beyond the training range n <= 7 (upper 2.09 M at work 33, measured 0.14 M to
0.48 M), and 4 at n = 6 with work 129, where the generate upper is 3.03 M and the measured demand
0.27 M to 1.56 M.

**The A17g2 counterexample explained.** `hatano_nelson-8` at work 65: generate demand 2 645 496 >
2 000 000. A two-epoch profile fails the same way: `companion-7` at 2x65 (training family, seen
while testing the code) in its second epoch with independent demand 2 082 033, and
`hatano_nelson-8`, `kahan-8` at 2x65 already in their first epoch, which is the single epoch 1 x 65
(40 of 40 chained first epochs equal the single-epoch rows).

## Files

| File | Content |
|---|---|
| `a17g2c_cost.py` | exact demand through the delivered worker, fit, prediction, feasibility, rule |
| `a17g2c_study.py` | phases training, register, held-out; analysis H1 to H6; refuses to overwrite |
| `test_a17g2c.py` | 22 tests; every new guard fails a test when removed (margin guard and two `FIT_DESIGN` conditions covered after review, see `A17g2c_AUDIT.md`) |
| `A17g2c_TRAINING.json` | 75 training demand rows |
| `A17g2c_PREREGISTRATION.json` | frozen model, rule, design, hypotheses, disclosures, digest |
| `A17g2c_HELDOUT.json` | 60 demand rows, 60 chains, 120 engine runs, predictions, analysis |
| `A17g2c_AUDIT.md`, `A17g2c_PR_NR.tsv`, `A17g2c_RELEASE_GATES.json`, `A17g2c_FORMULAS_METHODS.tsv` | disclosures, results, gates, register |
| `A17g2c_SHA256SUMS` | stage manifest, pinned in `ci/stage_manifests.sha256` |

## Reproduction

```
python3 -B -m unittest -q test_a17g2c                                       # about 3 s, also with -O
python3 -B a17g2c_study.py training --out /abs/training.json                # about 1 minute
python3 -B a17g2c_study.py register --training /abs/training.json --out /abs/prereg.json
python3 -B a17g2c_study.py heldout --prereg /abs/prereg.json --out /abs/heldout.json   # about 10 minutes
```

Meter counts, probe counts, partitions and decisions are deterministic; times are not. A new run is
a new file; the runner refuses to overwrite one.

## Limits

Empirical model, one run per cell, one host (4 CPUs, Python 3.13.18), synthetic models, one
domain, eps 1/2. No coverage guarantee under a change of family. CPU time and wall time are not
modelled; on this host the arithmetic limit binds first. The rule is **not** wired into planning:
planning defaults are unchanged. The gates of `A17g_RELEASE_GATES.json`, `A17g2_RELEASE_GATES.json`
and `A17g2b_RELEASE_GATES.json` are unchanged.
