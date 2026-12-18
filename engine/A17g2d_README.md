# Cleangine A17g2d — calibrated cost model, second pre-registered test, erratum for A17g2b (17.12.2026)

RELEASE HOLD. Analysis only. Additive stage (docs/ADR-002) on top of A17g2c: no delivered file, no
ledger rule, no planning default, no proof kernel and no authorization changes. Linux/POSIX, Python
standard library. Corrections to earlier stages follow docs/ADR-003.

## Why this stage

1. **A17g2c left its calibration hypothesis rejected.** The capped single-epoch rule was safe
   (44 admitted, 0 failed) and useful (44 of 55), but its upper prediction covered the verify role
   in only 56 of 60 held-out rows (threshold 95 %). The roadmap asked for a margin calibrated on
   families the fit has not seen, and for a new pre-registered test on families never run.
2. **Review of A17g2b found printed area bounds that do not enclose the area**
   (`a17g2b_oracle.py`, line 130). The verdicts are exact; the two decimal strings stored with each
   verdict are truncated toward zero, so the stored upper end lies below the area.

## Part 1: erratum for the A17g2b area bounds (class R, ADR-003)

`a17g2b_oracle.py` is frozen and its hash is part of `A17g2b_MEASUREMENTS.json`. It is not edited.

- `a17g2d_bounds.dec_down`, `dec_up`, `report` (CG-F67): lower end rounded down, upper end
  rounded up to 30 decimals; the returned strings are checked to enclose the exact rationals
  before they leave the function.
- `a17g2d_bounds.erratum` (CG-M55) recomputes every stored row with the frozen oracle and shows,
  per row, that the stored strings are exactly the truncations of the exact ends (the defect is
  reproduced, not asserted), that the verdict is unchanged, and the corrected bounds.

Result (`A17g2d_ERRATUM_A17g2b.json`, recomputed by `test_a17g2d.Erratum`):

| Rows with an area verdict | with bounds | stored = truncation | verdict unchanged | stored pair encloses | proven not to enclose | corrected pair encloses |
|---|---|---|---|---|---|---|
| 126 (120 audit, 6 midpoint) | 122 (4 NOT_SUPPORTED) | 126 | 126 | 0 | 122 | 122 |

Example: `diagonal-2` at eps 1/2, area pi/2: stored `[1.570796326794896619231321691639,
1.570796326794896619231321691639]`, corrected `[...691639, ...691640]`. The statements in
`A17g2b_README.md` (area enclosed between rationals, 116 CONTAINED, 4 NOT_SUPPORTED) stay true.
The two JSON strings per row were wrong; they are superseded by the erratum.

## Part 2: calibrated cost model and second held-out test

### Model (CG-F69)

Same form, regressor, prediction point, margin and rule as A17g2c (`a17g2c_cost`, unchanged and
imported): per role, log calls = a + b log n + c log p, upper = central · exp(q) · 1.25 at p = work,
replace k x w by 1 x (1 + 4 splits) iff every role's upper is <= 2 000 000 calls.

Changed:

- **Rows:** all 135 stored demand rows of the seven measured families (A17g2c training and
  held-out), not three families.
- **Envelope q:** per role the largest residual that any family shows against a fit that has not
  seen it (leave one family out), never below the in-sample envelope. An in-sample residual says
  how well a fit describes families it has seen; the rule needs the deviation of a family it has
  not seen. With seven hand-picked families this is an empirical envelope, not a coverage
  guarantee: the jackknife+ bound of Barber et al. (worst case 1 - 2 alpha) needs exchangeable
  units, and families chosen by hand are not exchangeable.

Frozen model (`A17g2d_PREREGISTRATION.json`, digest `4b721483...`):

| Role | a | b (log n) | c (log probes) | in-sample max | LOFO max (family) | q used |
|---|---|---|---|---|---|---|
| generate | 5.549 | 2.554 | 0.858 | 0.424 | 0.513 (companion) | 0.513 |
| verify | 1.181 | 4.139 | 0.846 | 1.683 | 1.804 (kahan) | 1.804 |
| independent | 0.886 | 4.283 | 0.944 | 1.057 | 1.076 (kahan) | 1.076 |

### Exploration before registration (stored rows only, `A17g2d_EXPLORATION.json`)

A nested check scored each stored family against a model built without it. At margin 1.25 the
pooled fit with either envelope kept every row of every left-out family within its upper
prediction; with three families (A17g2c) it had not. Not adopted, with the numbers kept on record:

- **leaf count as regressor** (proposed after A17g2c): equivalent, no gain. The registered
  exploration reported 89 of 130 admissions against 110; that was an artefact of a wrong leaf
  bound in `a17g2d_study.leaves_at` (1 + 3 splits instead of 1 + splits, CG-F70), found in review.
  Corrected (`A17g2d_EXPLORATION_CORRECTION.json`, class A of ADR-003): 112 against 110 with the
  same coverage, and post hoc on the held-out rows identical results (60 of 60 per role, 40 of 53
  admitted, 0 failed). Not adopting it cost nothing measurable;
- **fit restricted to n >= 3**: 62 instead of 60 of 80 admissions at n >= 3, no gain in coverage;
- **generate-only feasibility test**: generate has the largest call count in all 135 stored rows,
  but testing only generate admits one more stored case.

The exploration also showed the risk that was then registered unchanged: the chosen design
admitted exactly 60 of 80 (75 %) feasible stored cases with n >= 3, at the H3 threshold.

### Held-out design

Four families no A17g2 study had run, 20 models, eps 1/2, domain [-3, 3]², depth 6, budget 64
(`a17g2d_families.py`, CG-F68):

- `perturbed_jordan` (delivered fixture, unchanged; n = 3, 4, 5, 6, 8),
- `frank` (upper Hessenberg, determinant 1), `lesp` (tridiagonal with sensitive eigenvalues),
  `dense` (complex integer entries from a fixed 64-bit LCG), each normalised exactly to
  (A - cI)/s with s the smallest power of two that puts every Gershgorin disk into |z| <= 2.

Per model: exact demand at work 33, 65, 129; chained demand at 2x17, 2x33, 2x65; real engine
runs at 1x33, 1x65, 1x129, 2x17, 2x33, 2x65 through the delivered path (A17d workspace, A17f
start/step/finalize, `strict_records`), 120 runs, seeded order 20261217, one pass. Hypotheses H1 to
H6 with the A17g2c text, code and thresholds; H7 (generate dominates) and H8 (comparison with the
frozen A17g2c model on the same rows) added.

Registration commit 8b6035d, pushed 23:18:47Z (GitHub activity API); held-out phase 23:18:52Z to
23:30:30Z; code hashes in `A17g2d_HELDOUT.json` equal those registered.

## Results (pre-registered, held-out)

120 runs: 110 COMPLETE, 10 HOLD_FAILED, all at n = 8 (`perturbed_jordan-8` 1x129; `frank-8`,
`dense-8` 1x65, 1x129, 2x65; `lesp-8` 1x65, 1x129, 2x65). 0 demand errors; peak bit bound 914 of
8192.

| Hypothesis | Criterion | Result | Verdict |
|---|---|---|---|
| H1 safety | every admitted single epoch completes | 40 admitted, 0 failed | **supported** |
| H2 mechanism | complete iff every role in every epoch within calls and bits | 120 of 120 runs agree | **supported** |
| H3 usefulness | >= 75 % of feasible single epochs admitted | 40 of 53 = 75.5 % | **supported, narrowly** |
| H4 calibration | each role: measured <= upper in >= 95 % of rows | generate, verify, independent 60 of 60 | **supported** |
| H5 descriptive | admitted single epoch gives the two-epoch partition | 40 of 40; 53 of 53 comparable pairs | as A17g2 H1 |
| H6 measurement identity | engine meter = lifted-limit demand | 167 of 167 committed epochs | **supported** |
| H7 dominance | generate has the largest calls in every row | 60 of 60 | **supported** |
| H8 comparison | frozen A17g2c model on the same rows | verify 54 of 60, independent 59 of 60, generate 60 of 60 within its upper; 44 admitted, 0 failed | descriptive |

Reading:

- **The A17g2c calibration failure replicated on fresh families, and the calibrated envelope
  removed it.** The frozen A17g2c model lies below the measured verify demand in 6 of 60 rows (up
  to 1.29 times its upper prediction; all four families at n = 3); the calibrated model covers 60
  of 60 in every role, with the largest measured/upper ratio 0.86 (generate, `dense-8` at 65),
  0.69 (verify) and 0.80 (independent).
- **Calibration cost admissions.** The calibrated model admitted 40 single epochs, A17g2c's 44 on
  the same cases; the four extra ones (n = 5, work 129) completed. 13 feasible single epochs were
  refused (n = 5, 6 at work 129; n = 8 at 33 and 65). H3 passed by one case.
- **The generate headroom is small.** On the new families the measured generate demand is a
  median 1.21 times the central prediction (0.84 on the A17g2c families); the envelope still
  covered it with ratio 0.86. A new family 1.17 times worse than `dense-8` would break H4 for
  generate.
- **Combined over both held-out rounds** (eight families, 40 models): 84 admitted single epochs,
  0 failed. If admitted epochs were independent draws from one distribution, a one-sided 95 %
  Clopper-Pearson bound on the failure rate would be 3.5 %; they are not independent draws (fixed
  families, sizes and work levels), so this is a scale, not a guarantee.
- **Savings of an admitted single epoch:** median 0.76 (max 0.95) of the metered calls of its
  two-epoch request (A17g2c: 0.70).

## What this stage does not show

- The rule is still **not wired into planning**. That needs a design decision (ADR) on binding
  the model digest into the decision schema; this stage gives the evidence for it.
- One run per cell, one host (Python 3.13.18, 4 CPUs), synthetic models, eps 1/2, n <= 8.
- CPU and wall time are not modelled; the CPU limit of 4 s per role did not bind here.
- The engine ledger stores a failed operation's result as the exception class only (`Invalid`), so
  why a run failed is inferred from the measured demand (H2), not read from the ledger. The gate
  `failure_reason_retained` stays OPEN; closing it needs an engine change, not an analysis stage.
- A third model fitted after seeing these results would have to be tested on further unseen
  families (ADR-003, rule 4).

## Files

| File | Content |
|---|---|
| `a17g2d_bounds.py` | enclosing decimal report, containment with outward-rounded bounds, erratum builder |
| `a17g2d_families.py` | held-out families and exact normalisation |
| `a17g2d_cost.py` | pooled fit with leave-one-family-out envelope (reads and writes the A17g2c model schema) |
| `a17g2d_study.py` | phases erratum, explore, register, held-out; analysis H1 to H8 |
| `test_a17g2d.py` | 35 tests; every guard has a test that fails when the guard is removed |
| `A17g2d_ERRATUM_A17g2b.json` | erratum for the 126 stored A17g2b area verdicts |
| `A17g2d_EXPLORATION.json` | post hoc nested check on stored rows, rejected variants included |
| `A17g2d_EXPLORATION_CORRECTION.json`, `a17g2d_posthoc.py` | corrected leaf bound; leaf variants re-evaluated; post hoc held-out check (descriptive) |
| `A17g2d_PREREGISTRATION.json` | frozen model, design, hypotheses, disclosure (digest `4b721483...`) |
| `A17g2d_HELDOUT.json` | 60 demand rows, 60 chains, 120 runs, analysis |
| `A17g2d_AUDIT.md` | order of events, disclosures, deviations, review findings and their classes |
| `A17g2d_PR_NR.tsv`, `A17g2d_RELEASE_GATES.json`, `A17g2d_FORMULAS_METHODS.tsv` | registers |

Reproduce (inside `engine/`, each output is written once and refuses to overwrite):

```
python a17g2d_study.py erratum  --out A17g2d_ERRATUM_A17g2b.json
python a17g2d_study.py explore  --out A17g2d_EXPLORATION.json
python a17g2d_study.py register --out A17g2d_PREREGISTRATION.json
python a17g2d_study.py heldout  --prereg A17g2d_PREREGISTRATION.json --out A17g2d_HELDOUT.json
python a17g2d_posthoc.py --out A17g2d_EXPLORATION_CORRECTION.json
```

Run the held-out phase alone on the machine: the CPU limit per role is 4 s, and parallel load
can turn a feasible epoch into HOLD_FAILED.

Attribution: Coworker Research / Coworkerz. Apache-2.0.
