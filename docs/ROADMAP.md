# Roadmap

Status: 2026-12-25 · RELEASE HOLD

This file tracks the priorities of the project report *Cleangine Gesamtbericht Rev05*
(2026-12-14) against what the repository actually contains. A line is "done" only if the
evidence is in the repository and CI runs it. Local tests do not lift a release gate.

Legend: **done** (evidence in the repository), **partial**, **open**.

## P0 - conditions for any release

| Item | Exit criterion (Rev05) | Status | Evidence / what is missing |
| --- | --- | --- | --- |
| Repository hardening | external manifest pin and additive check; strict failure classification; rebuild comparison of the native libraries; security settings before publication | **done** | pinned manifest and inventory (`scripts/check_manifest.py`, `ci/engine_manifest.sha256`); additive stage manifests (ADR-002, `ci/stage_manifests.sha256`); exact final-line classification of host-bound tests (`scripts/run_suite.py`); native rebuild job in CI; `SECURITY.md`. The rebuild toolchain comes from a pinned Debian snapshot (pull request #2). |
| A17g3 project authority | persistent project-wide resource contract; atomic single-use activation; no refund of failed reservations; external freshness bound | **partial**, built and accepted | Stage A17g3b (`engine/A17g3b_README.md`, `engine/A17g3b_AUDIT.md`): project ledger with fixed limits, one workspace per decision, one start per case, no refund, a git branch on another machine as anchor. Checked by an exhaustive model and by faults at every step of the real code. `docs/ADR-006_single-use-activation.md` was accepted on 2026-12-25 with three answers. Open: its fourth question (attempt or finished result), a run against a hosted git service, a power failure. It binds the clients of the ledger only; `initialize` of A17g still forks. A17g3 is the first version, merged before its corrections; a case can begin twice there, so it is superseded (`engine/test_a17g3b_erratum.py`). |
| Formal and runtime | Lean/Lake and FLINT installed and run; independent toolchain pin; process-tree cap; original R30; physical failure tests | **partial** | Done, scoped: Lean 4.37.1 with Mathlib 4.37.1, both fixed by signed store paths, accepts the five lemmas of A14 unchanged and 21 more theorems (`formal/README.md`, `.github/workflows/formal.yml`); FLINT 3.6.0, fixed by hash, agrees on the corpus of A11 and confirms the decided cells of all 399 delivered partition certificates in the format of A9 by another argument, 18 of them up to a corner on the boundary (`scripts/flint_replay.py`, job `references` in CI). Open: Lake itself, a proof that the code computes what the theorems speak of, the native kernel, `original_R30` (source missing), `physical_power_failure`, `global_resource_limits`. The gates in `engine/A17g_RELEASE_GATES.json` are unchanged. |

## P1 - science and usability

| Item | Exit criterion (Rev05) | Status | Evidence / what is missing |
| --- | --- | --- | --- |
| Repeat the midpoint experiment | same candidate with 17 probes; width reduction measured and documented whatever the outcome | **done** | Stage A17g2: width reduction 0 at 9 probes, 9 at 17, 27/2 at 33, 117/8 at 65, each as predicted. The zero gain of A17g was a depth effect. `engine/A17g2_MEASUREMENTS.json` (section `midpoint`). |
| A17g2 empirical optimization | factorial design with equal-probe controls; held-out model family; measured consumption; rule fixed in advance | **done** (scoped) | Pre-registration `engine/A17g2_PREREGISTRATION.json` committed before the runs; 320 profile runs on 20 models. Equal predicted splits give identical partitions; a second epoch costs measured time and reservation without changing the result. The registered single-epoch rule was **rejected** by one held-out counterexample (arithmetic cap per operation). `engine/A17g2_README.md`, `engine/A17g2_AUDIT.md`. One run per cell, one host, synthetic models. |
| Transfer-aware planning | prototype of the coverage objective; comparison against the prefix rule and an exhaustive reference on coupled series | **done** (prototype, negative result) | `engine/a17g2_coverage.py`, tests in `engine/test_a17g2.py`, comparison in `engine/A17g2_MEASUREMENTS.json` (section `coverage`). Better than the width rule with an ideal classifier (15 of 15), **not** with the engine at 33 probes (below the reference in 22 of 60). Not wired into the authenticated decision path. |
| Independent reference for certified cells (review round R6) | exact reference applied to real engine cells; recombination checked by a second implementation; recorded measurements read back with stated scopes | **done** (scoped) | Stage A17g2b: union-of-disks oracle with rigorous area enclosure, 120 engine runs on the diagonal and 2x2 Jordan models with 0 violations; engine interval equals the best interval on its own leaves in 120 of 120 runs (no certification slack); independent recombination equals `compare_rounds` on the midpoint; per-role measurements read back bound to `snapshot_sha256`. R6 reaudit with corrections in `engine/A17g2b_AUDIT.md`. Companion and Hatano-Nelson models have no oracle yet. |
| Arithmetic cost model per probe (follows from the rejected A17g2 rule) | demand per role measured through the ledger path; model as a function of dimension; registered test of a restricted rule | **done** (scoped; calibration rejected) | Stage A17g2c: the per-role limit of 2 000 000 metered calls per epoch decides completion in 120 of 120 held-out runs (exact demand, 171 of 171 epochs equal to the engine meter). Pre-registration pushed before the held-out runs (6e5407c). Capped rule: 44 single epochs admitted on four new families, 0 failed, 44 of 44 same partition, 0.68 of the metered calls, 44 of 55 feasible single epochs used. Calibration hypothesis H4 **rejected** for verify (56 of 60): the n exponents come from the companion family. Not wired into planning. `engine/A17g2c_README.md`, `engine/A17g2c_AUDIT.md`. |
| Calibrated cost model and second registered test (follows from A17g2c) | margin from families not used for the fit; new pre-registered test on families never run | **done** (scoped; usefulness narrow) | Stage A17g2d: pooled fit over seven families with a leave-one-family-out envelope, registration pushed before the held-out runs (8b6035d). On perturbed_jordan, frank, lesp, dense (never run in this frame): 40 single epochs admitted, 0 failed; calibration 60 of 60 per role (A17g2c model on the same rows: verify 54 of 60); usefulness 40 of 53, one case above the threshold. Leaf count as regressor examined and not adopted. CPU and wall time still not modelled; failure cause still not retained by the engine. `engine/A17g2d_README.md`, `engine/A17g2d_AUDIT.md`. |
| Review findings on A17g2b/A17g2c (PR #4) | each finding classified and remedied without editing frozen files | **done** | Truncated area bounds: machine-checked erratum, 126 of 126 verdicts unchanged (`engine/A17g2d_ERRATUM_A17g2b.json`). CodeQL file-mode alerts: dismissed with reason (owner action in the code-scanning UI). Method: `docs/ADR-003_corrections-to-frozen-stages.md`. |
| Area reference beyond disjoint disks (follows from A17g2b) | rational area bounds for clipped and overlapping disks; stored rows without bounds decided; engine study on overlapping disks | **done** (scoped) | Stage A17g2e: disk against rectangle in every position, unions of overlapping disks by adaptive strips; the 4 `NOT_SUPPORTED` rows of A17g2b are `CONTAINED`, 122 of 122 existing bounds are reproduced (126 rows, 30 distinct geometries). Both routes use the same frozen pi and cap enclosures and return identical rationals on these rows; this checks the decomposition, not the primitives (A17g2f checks them without shared code). Same matrices as A17g2b. The engine study on overlapping disks is stage A17g2g: 42 registered runs (33 distinct partitions) on seven direct sums, 0 violations, 42 of 42 intervals contain the enclosed area. `engine/A17g2e_README.md`, `engine/A17g2e_AUDIT.md`, `engine/A17g2g_README.md`. |
| Independence of the area reference (review 2026-12-21) | the bounds are checked by a computation that shares no pi, arctangent or cap code with the oracle; rows without a verdict decided | **done** (scoped; agreement, not proof) | Stage A17g2f: second arctangent identity proved in Gaussian integers, alternating series with exact partial sums, half-angle reduction, closed form for a disk in any position (half-planes and corner quadrants), and a pi-free strip quadrature. Oracle and reference meet in 122 of 122 rows (widths 2^-186, 2^-236); erratum confirmed without the oracle; 126 of 126 rows decided by both methods, 0 violated; the four `jordan-b16` rows at eps 3/4 CONTAINED, inside the bounds of the R2 review (another author, integer subdivision). Smallest margin of a verdict 0.196. Not done: formal proof of the oracle functions; closed form for unions where three disks share area or a disk leaves the domain (pairwise overlap: A17g2g); oracle beyond diagonal and 2x2 Jordan. `engine/A17g2f_README.md`, `engine/A17g2f_AUDIT.md`. |
| Certification slack (follows from A17g2g) | decidable cells left UNKNOWN measured and explained; a decision on a second classifier version; a registered comparison | **done** (scoped; not the default) | Stage A17g2h, ADR-005 accepted for the partition certificate. Registered comparison on 96 claims of eight new matrix families at equal probes: interval width -23.6 %, 0 claims wider, metered generate calls -7 %, CPU time of all roles +6 %; every remaining open leaf has an exact proof that no constant vector certifies it. No gain where half the diagonal of the cells exceeds eps. Both delivered verifiers unchanged. Open: offering it in jobs and workspaces (owner decision). `engine/A17g2h_README.md`, `engine/A17g2h_AUDIT.md`. |
| A17h unified studio | matrix, partition, workspace, evidence and planning in one interface; end-to-end tests including keyboard and recovery | **open** | The consoles of A17 and A17b/c/f stay separate. Their delivered smoke tests run in CI on a virtual screen (`scripts/run_ui_smoke.py`, job `consoles`); keyboard, contrast and screen reader are not tested. |

## P2

| Item | Exit criterion (Rev05) | Status | Evidence / what is missing |
| --- | --- | --- | --- |
| A18 adapters | typed contracts, reference fixtures and target tests in the consuming projects | **open** | No adapter in this repository. |
| Register maintenance | merge formulas F22/F31, mark F42 as implemented; consolidate the control register to eleven topics | **done** (scoped) | Additive corrections for F31 and F42 and the new entries F55-F60, M42-M47 in `engine/A17g2_FORMULAS_METHODS.tsv`; F61-F63 and M48-M52 in `engine/A17g2b_FORMULAS_METHODS.tsv`; F64-F66 and M53-M54 in `engine/A17g2c_FORMULAS_METHODS.tsv`; F67-F70 and M55-M57 in `engine/A17g2d_FORMULAS_METHODS.tsv`; F71-F72 and M58 in `engine/A17g2e_FORMULAS_METHODS.tsv` (F73-F80 and M59-M60 stay unused); F81-F85 and M61-M63 in `engine/A17g2f_FORMULAS_METHODS.tsv`; F86-F90 and M64-M70 in `engine/A17g2g_FORMULAS_METHODS.tsv`; F91-F94 and M71-M74 in `engine/A17g2h_FORMULAS_METHODS.tsv`; F95-F97 and M75-M79 in `engine/A17g3_FORMULAS_METHODS.tsv`; M80-M83 and M85 in `engine/A17g3b_FORMULAS_METHODS.tsv`. What was in the report only is in `docs/registers/CG_FORMULAS_METHODS_REST.tsv` (18 formulas, 19 methods, and since then M84 and M86), each entry with its code and its check; F31 stays retired. `docs/registers/CG_CONTROL_TOPICS.tsv` groups the 28 controls into eleven topics; the texts are in `engine/CG_COMPLIANCE.tsv` (C01-C12) and, word for word from the later reports, in `docs/registers/CG_CONTROLS_C13_C28.tsv`. `scripts/tests/test_registers.py` keeps ids unique and references alive, and tries ten of the formulas on small exact cases. That showed a missing condition: the difference bounds of F40 hold as printed in the report only if A is a subset of B. The code has always made that distinction; the register now does too. M29 runs in a CI job of its own; M41, a rule for reports, is checked on the delivered sweep. |

## Proposed order of the next stages

1. **A17g3b: first real use**, not A17g3. The design is accepted (`docs/ADR-006_single-use-activation.md`), but the stage is connected
   to nothing. Next: a repository for the anchor with a rule against forced updates and deletion, and one
   small project run against it. After that, new workspaces should be created through the ledger only.
2. **Planning decision on the capped single epoch** (after A17g2d). The calibrated model was safe,
   calibrated and (narrowly) useful on two rounds of unseen families: 84 admitted single epochs, 0
   failed. Proposal: `docs/ADR-004_capped-single-epoch-in-planning.md` (the capped profile as an
   additional Pareto candidate bound into the decision digest, only inside the measured domain).
   Needs the owner's decision before code. Alongside: CPU and wall time beside the arithmetic
   count, and retaining the failure cause in the ledger (an engine change, so a design question
   of its own).
3. **Resolution model for the coverage objective.** Separate INSIDE and OUTSIDE rates estimated
   from the sources, a new pre-registration, series with stored cells. A17g2b found no
   certification slack on its models: the unknown area is CROSSING and TOUCH area of the
   leaves, so the model has to describe where the search splits, not how sharp a certificate is.
   A17g2g and A17g2h limit that statement: the delivered search leaves slack (20 % of its width on the
   A17g2h claims, estimated). With the vectors of A17g2h it holds again: the open cells cross the
   boundary (95 % of the open area; 1.5 % is slack, 4 % undecided). The model should therefore be built on the A17g2h search, and choosing
   where to split is now the only lever left for the interval width.
   The A17g2b oracle and stored cells are the reference for that test. Only if that test is
   passed: a decision schema that carries the objective and its assumptions, replayed byte for
   byte before initialization, as A17g does for the width rule (after 1).
4. **Offering the A17g2h search in jobs and workspaces** (owner decision). It needs a new job profile
   that binds the digests of the new generator files; the old profile and its archived jobs stay as they
   are. Not part of A17g3b (ADR-006, decision 3).
5. **Formal and runtime gates.** Lean and FLINT run now. Next in Lean: that the coefficients the code computes are the Bernstein
   coefficients of the margin, and Sylvester's criterion for the native kernel. The R30 source and hardware tests still wait for others.
6. **A17h**, then **A18**.

## What this roadmap does not claim

- No production release, no legal qualification, no security isolation.
- "done" refers to the exit criterion as written above, in the scope named in the stage
  documents. It does not close a gate in `engine/A17g_RELEASE_GATES.json`.
