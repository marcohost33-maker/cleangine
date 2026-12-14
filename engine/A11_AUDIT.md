# A11 — Native exact backend: implementation and scoped acceptance
Date: 2026-12-13. Baseline A10, all 328 payload hashes checked, originals retained. A11 source and binary are separate. No GitHub/Drive writes.

## Decision and technical basis
The requested FLINT backend cannot be qualified here: Python module and system FLINT unavailable, offline pip lookup fails. GMP 6.3.0, compiler and headers are installed. Implemented GMP fraction-free symmetric Bareiss in the verifier only; the A10 generator and Python replay remain independent of the compiled implementation. This is a native pilot, not a claim that FLINT is installed. An optional exact FLINT oracle via leading principal determinants is supplied and remains NOT_RUN.

For a symmetric rational H, clear denominators with a positive common multiple d to form integer M=dH; Sylvester's criterion is invariant under this scaling. In the fraction-free elimination, each updated trailing element is (p*a_ij - a_ik*a_kj)/previous_pivot. Each positive pivot is the corresponding leading principal determinant. A zero or negative pivot proves failure of strict positive definiteness. Check exact divisibility before division; never round. The independent rational LDL/Schur reference tests a different arithmetic path. Realification in existing cg_verify is unchanged. GMP bit sizes use exact base-2 size (zero special-cased). The native bridge admits 1..16 symmetric integer matrices; the complex model remains dimension 1..8. No fallback on native errors. Selected native calls are counted; not all GMP internals, memory or machine instructions.

## Results (new executions)
- 16 of 17 test methods pass in each normal/optimized Python mode, one skipped (FLINT unavailable). 144 generated symmetric matrices (positive definite, indefinite or possibly semidefinite, deliberately rank deficient) compared with rational LDL and A10. Corpus repeated in both modes, not independent evidence twice.
- A10 regression 24/24 in normal mode.
- Full runner 24 paired synthetic matrix cases + 7 additional Grcar-8 repetitions: 31/31 canonical certificates byte-identical. 225 native calls across first 24; 16 cases use native PD, 8 do not. Grcar-8 repeats add 280 calls. Reported calls are worker telemetry, not independent attestation.
- 124 isolated paired timings, four fixed SPD matrices x31. Selected operation count and peak-bound telemetry agree in every pair. Input-generator bit width is not final Gram entry size. Native n=4/32 0.925x, n=8/32 1.231x, n=16/32 1.983x, n=16/128 3.587x median paired speedup. Includes denominator clearing and bridge, not Fraction guard. No universal speedup.
- Full runner median paired speedup 1.002x; verifier wall median ratio 1.001x. Grcar-8 7 pairs median runner ratio 0.946x, verifier wall ratio 1.001x. No stable end-to-end improvement demonstrated. The ratio of group medians is not the median of paired ratios. Full data in A11_MEASUREMENTS.json and raw JSONL.

## Residuals and transfer
A10 reservation is not a global hard resource limit. No physical power-loss qualification; native memory and CPU internal accounting incomplete; supervisor loads native binary outside worker limits. Linux trusted filesystem only; no OS sandbox, Windows or hardware qualification. Hashes are integrity checks, not trusted signatures. Dependency pin covers observed mapped GMP files, not full OS/library trust chain. FLINT adapter not executed; Lean not available; original R30 and consumer integration remain open. No production promotion. CodeFactory can adopt the backend contract and differential qualification pattern, Q-Forge/LiouScope the exact native positive-definiteness pilot; receivers not modified. For 3D-Factory/GameEngine, only budget and algorithm-selection principles are transferable without domain-specific validation. Proposed next: profile polynomial kernels, evaluate native crossover with stronger timing protocol, qualify FLINT on pinned environment, then formal Lean proofs (earlier A12 roadmap can be maintained in parallel). No threshold automatically enabled from four fixed fixtures.

## External references
- https://gmplib.org/manual/Integer-Arithmetic — exact integer operations
- https://gmplib.org/manual/Integer-Division — exact division preconditions
- https://gmplib.org/manual/Miscellaneous-Integer-Functions — bit sizes
- https://python-flint.readthedocs.io/en/latest/fmpz_mat.html — optional integer-matrix determinant oracle
- https://flintlib.org/doc/fmpq_mat.html — exact rational matrices and clearing denominators
