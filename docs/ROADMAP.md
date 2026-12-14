# Roadmap

Status: 2026-12-14 · RELEASE HOLD

This file tracks the priorities of the project report *Cleangine Gesamtbericht Rev05*
(2026-12-14) against what the repository actually contains. A line is "done" only if the
evidence is in the repository and CI runs it. Local tests do not lift a release gate.

Legend: **done** (evidence in the repository), **partial**, **open**.

## P0 - conditions for any release

| Item | Exit criterion (Rev05) | Status | Evidence / what is missing |
| --- | --- | --- | --- |
| Repository hardening | external manifest pin and additive check; strict failure classification; rebuild comparison of the native libraries; security settings before publication | **done**, one part in review | pinned manifest and inventory (`scripts/check_manifest.py`, `ci/engine_manifest.sha256`); additive stage manifests (ADR-002, `ci/stage_manifests.sha256`); exact final-line classification of host-bound tests (`scripts/run_suite.py`); native rebuild job in CI; `SECURITY.md`. The Debian snapshot pin of the rebuild toolchain is a separate open pull request. |
| A17g3 project authority | persistent project-wide resource contract; atomic single-use activation; no refund of failed reservations; external freshness bound | **open** | Not started. A17g admits a plan per workspace; a decision can still be initialized into several destinations. Needs a design decision (ADR) on the anchor for freshness before code. |
| Formal and runtime | Lean/Lake and FLINT installed and run; independent toolchain pin; process-tree cap; original R30; physical failure tests | **open** | Gates `lean`, `lake`, `flint`, `original_R30`, `physical_power_failure`, `global_resource_limits` in `engine/A17g_RELEASE_GATES.json` are unchanged. Needs infrastructure the CI runner does not have (toolchains, the R30 source, hardware). |

## P1 - science and usability

| Item | Exit criterion (Rev05) | Status | Evidence / what is missing |
| --- | --- | --- | --- |
| Repeat the midpoint experiment | same candidate with 17 probes; width reduction measured and documented whatever the outcome | **partial** (runs in progress) | Stage A17g2, `engine/A17g2_MEASUREMENTS.json` (section `midpoint`), `engine/A17g2_README.md`. |
| A17g2 empirical optimization | factorial design with equal-probe controls; held-out model family; measured consumption; rule fixed in advance | **partial** (runs in progress) | Pre-registration `engine/A17g2_PREREGISTRATION.json` committed before the runs; runner `engine/a17g2_study.py`; results and limits in `engine/A17g2_README.md` and `engine/A17g2_AUDIT.md`. One run per cell, one host, synthetic models. |
| Transfer-aware planning | prototype of the coverage objective; comparison against the prefix rule and an exhaustive reference on coupled series | **partial** (comparison runs in progress) | `engine/a17g2_coverage.py`, tests in `engine/test_a17g2.py`, comparison in `engine/A17g2_MEASUREMENTS.json` (section `coverage`). Not wired into the authenticated decision path. |
| A17h unified studio | matrix, partition, workspace, evidence and planning in one interface; end-to-end tests including keyboard and recovery | **open** | The A17b/c/f consoles stay separate. |

## P2

| Item | Exit criterion (Rev05) | Status | Evidence / what is missing |
| --- | --- | --- | --- |
| A18 adapters | typed contracts, reference fixtures and target tests in the consuming projects | **open** | No adapter in this repository. |
| Register maintenance | merge formulas F22/F31, mark F42 as implemented; consolidate the control register to eleven topics | **partial** | Additive corrections for F31 and F42 and the new entries F55-F58, M45-M46 in `engine/A17g2_FORMULAS_METHODS.tsv`. The consolidated register F01-F54 / M01-M44 exists in the report only; the repository holds F01-F30, F43-F46, M01-M20, M33-M34. Bringing the full register into the repository is open. |

## Proposed order of the next stages

1. **A17g3 design (ADR first).** The single-use activation and the project-wide contract change
   what a decision is allowed to do. That is an authority change, so the design is reviewed
   before code: state machine, what anchors freshness, how a lost response is reconciled, and
   the failure model that the tests must cover.
2. **Adopt the A17g2 profile rule in planning defaults** (only if the review accepts the study):
   single-epoch profiles with `work = 1 (mod 4)`. This changes defaults, not a ledger rule.
3. **Coverage objective behind the authenticated path** (after 1): a decision schema that
   carries the objective and its model assumptions, replayed byte for byte before
   initialization, as A17g does for the width rule.
4. **Formal and runtime gates** as soon as the toolchains and the R30 source are available.
5. **A17h**, then **A18**.

## What this roadmap does not claim

- No production release, no legal qualification, no security isolation.
- "done" refers to the exit criterion as written above, in the scope named in the stage
  documents. It does not close a gate in `engine/A17g_RELEASE_GATES.json`.
