# Cleangine

**Exact-arithmetic certificates for matrix pseudospectra** · research software · **RELEASE HOLD**

[![ci](https://github.com/marcohost33-maker/cleangine/actions/workflows/ci.yml/badge.svg)](https://github.com/marcohost33-maker/cleangine/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache--2.0-blue)
![python](https://img.shields.io/badge/python-3.12%2B%20stdlib%20only-informational)
![platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-lightgrey)

Cleangine classifies cells of a rectangular domain as **INSIDE**, **OUTSIDE** or **UNKNOWN** with respect to the
closed 2-norm pseudospectrum `Λε(A) = { z : σmin(zI − A) ≤ ε }` of a small exact rational matrix and turns
that cover into **rigorous lower and upper bounds for its area**. Every certificate is re-checked by an
independent exact verifier. Nothing uses floating point where a proof depends on it.

- **Proof kernels:** Gram/Bareiss positive-definiteness, fixed and polynomial witnesses, matrix Bernstein
  bounds, coupled Bernstein margins with dyadic de Casteljau subdivision, exact Jordan-disk references.
- **Optimal refinement:** fixed-policy Pareto dynamic programming over dyadic partitions (leaves vs. unknown area).
- **Provenance:** canonical digests, an HMAC-authenticated append-only workspace ledger, reservation before
  work, recovery at operation boundaries, and byte-for-byte replay of plans and reports.
- **Transfer and planning (A17e to A17g):** exact perturbation transfer `‖A − B‖₂ ≤ εB − εA ⇒ ΛεA(A) ⊆ ΛεB(B)`,
  monotone interval narrowing across rounds, and an adaptive planner that keeps the exact Pareto front of
  (total uncertainty width; four reserved costs) for uniform batch profiles.
- **Studio:** Tk desktop front ends (A17b/c/f) for workspace, plans and results.

The formula register is in [`engine/CG_FORMULAS.tsv`](engine/CG_FORMULAS.tsv) (CG-F01 ... CG-F30), methods in
[`engine/CG_METHODS.tsv`](engine/CG_METHODS.tsv).

## Status

`engine/` is the A17g delivery of 14.12.2026, imported byte-identical (`engine/SHA256SUMS`, 693 entries).
Release gates from [`engine/A17g_RELEASE_GATES.json`](engine/A17g_RELEASE_GATES.json):

| Gate | State |
|---|---|
| local math tests, historical regression, detached dual replay | PASS (scoped) |
| strict completed-source profile binding (A17g) | PASS (scoped, A17g only) |
| adaptive Pareto planner | PASS (scoped, uniform profiles, opportunity proxy) |
| original R30 source | BLOCKED (source unavailable) |
| Lean / Lake / FLINT formal and native qualification | not run |
| Windows, physical power-failure testing | not run |
| independent monotonic anchor, global resource limits, key isolation/encryption | open |
| licence/SBOM/build attestation, target integrations, unified GUI | open |

**No production release.** Results are mathematical statements about synthetic benchmark matrices.
"PASS (scoped)" means: passed within the stated assumptions, nothing more.

## Quickstart

Linux or macOS, Python 3.12+, no third-party packages:

```sh
git clone https://github.com/marcohost33-maker/cleangine.git
cd cleangine/engine
sha256sum -c SHA256SUMS --quiet                  # delivered bytes unchanged
python -B  -m unittest discover -p "test_*.py"   # full historical suite
python -OB -m unittest discover -p "test_*.py"   # same, with assertions stripped
```

A single region proof (A6 profile) and its independent verification:

```sh
python -B grid_generate.py examples/companion-8.json 3 > cert.json
python -B grid_verify.py   examples/companion-8.json cert.json
```

Stage-specific workflows (workspace ledger, resume, transfer, adaptive design) are documented in the stage
READMEs: [`A17d`](engine/A17d_README.md), [`A17e`](engine/A17e_README.md), [`A17f`](engine/A17f_README.md),
[`A17g`](engine/A17g_README.md). Benchmark scripts regenerate measurement files: run them in a working copy.

## Repository layout

```
engine/              A3 ... A17g, byte-identical delivery (code, tests, examples, proofs, logs, audits)
  SHA256SUMS         manifest over all 693 delivered files
  A*_README.md       per-stage documentation
  A*_AUDIT.md        per-stage audit and falsification notes
  A*_PR_NR.tsv       positive and negative results per stage
  CG_*.tsv           formula, method and compliance registers
docs/ADR-001_...     why the delivery is kept byte-identical
.github/workflows/   CI: manifest check + full suite on Linux (3.12, 3.13, 3.13 -O)
```

## Lineage

| Stage | Focus |
|---|---|
| A1 ... A5 | exact cell classification, Bernstein bounds, fixed-policy Pareto DP |
| A6 ... A9 | polynomial and coupled region certificates, rational basis recovery |
| A10 ... A14 | integer arithmetic, native micro-benchmarks, norms, checker/gate/qualification |
| A15 ... A16d | cache, replay, crash recovery, authority and query workers |
| A17 ... A17c | Studio GUI, experiments, sweeps, transfer reports |
| A17d | authenticated workspace ledger, reserve-before-perform |
| A17e | exact perturbation transfer, detached replay, proof export |
| A17f | resume at durable operation boundaries |
| A17g | strict execution-profile binding, adaptive Pareto planner, round comparison |

## Limits worth knowing

- The worker runner trusts local workers; it is not a sandbox.
- Keys and pins are the operator's responsibility; old APIs remain callable.
- The planner's objective is an **opportunity proxy** (sum of interval widths), not expected information gain;
  in the recorded real adaptive case the gain was zero.
- Archive integrity is not authenticity.

## Citation

See [`CITATION.cff`](CITATION.cff).

## Licence

Apache-2.0, see [`LICENSE`](LICENSE). © 2026 Coworker Research / Coworkerz.
