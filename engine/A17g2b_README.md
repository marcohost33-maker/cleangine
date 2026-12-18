# Cleangine A17g2b — analytic oracle, measurement read-back and R6 reaudit (14.12.2026)

RELEASE HOLD. Analysis only. Additive stage (docs/ADR-002) on top of A17g2: no delivered file, no
ledger rule, no proof kernel and no authorization changes. Linux/POSIX, Python standard library.

## Why this stage

The external review round R6 (Coworker Research, 14.12.2026, review bundle
`Cleangine_R6_2026-12-14.zip`, SHA-256 `b6486745...529ee48`) proposed a mathematical midpoint
reference, a measurement contract and a benchmark result. Its modules work on a hard-coded model and
domain outside the engine, and its contract rejects the CPU scope the engine actually records.
A17g2b does the same job against the delivered path and checks R6 where it can be checked.
The reaudit itself is in `A17g2b_AUDIT.md`.

Three questions:

1. Are the certified cells of real engine runs correct against an exact reference, and how much of
   the remaining width is due to certification rather than to the leaves the search produced?
2. Can the measurements the engine already records (per worker role) be read back, bound to the
   authenticated response, with a contract that states their units and scopes?
3. Which R6 numbers hold?

## Method

- **Oracle** (`a17g2b_oracle.py`, CG-F61, CG-F62, CG-F63). Covers exactly the matrices whose
  closed 2-norm pseudospectrum is a union of disks with rational squared radii: diagonal matrices
  (normal, union of disks of radius eps, CG-F61) and the 2x2 Jordan family (CG-F57). Every other
  matrix is rejected. Box classes are decided with exact rationals: INSIDE, OUTSIDE, TOUCH (meets
  the set only on its boundary), CROSSING, UNRESOLVED (overlapping disks only; not decided).
  The exact area of the set inside the domain is enclosed between rationals: pi by Machin's
  formula, atan by Euler's series with directed rounding on a 2^-200 grid, square roots by integer
  square roots, circle caps by r^2 acos(t/r) - t sqrt(r^2 - t^2). A disk that crosses more than
  one edge of the domain is not handled (verdict NOT_SUPPORTED, no approximation).
- **Ideal interval on the same leaves** (CG-M49). For each engine result the oracle computes the
  best interval any sound classifier could report on the same cells: INSIDE area of the oracle as
  lower end, domain minus oracle-OUTSIDE area as upper end. Engine width minus ideal width is the
  certification slack; the ideal width itself is the resolution limit of the leaves.
- **Independent recombination** (`a17g2b_enclosure.py`, CG-M48). A second implementation of what
  `a17g_adaptive.evaluate` and `compare_rounds` compute for one matrix: coordinate compression over
  all cell edges instead of the dyadic raster, the order of epsilon instead of the A17e
  perturbation test, exact rectangle areas instead of bit counts.
- **Measurement read-back** (`a17g2b_measure.py`, CG-M50). Every committed epoch of an A15 job
  stores per role (generate, verify, independent) the worker wall time, the child CPU time, the A10
  meter report and the backend counters. The module reads them from the authority snapshot whose
  SHA-256 is the `snapshot_sha256` of the strict response, checks the claim digest, and keeps
  values as recorded: microseconds, `None` for missing, `0` for an observed zero, sums only over
  equal scopes.
- **Study** (`a17g2b_study.py`), all through A17d workspace, reserve, A17f start/step/finalize
  and `a17g_adaptive.strict_records`; one run per cell, seeded order (20261214):
  - *audit*: the ten models of the A17g2 families `diagonal` and `jordan`, epsilon 1/4, 1/2, 3/4,
    profiles 1x9, 1x17, 1x33, 1x65 (120 runs);
  - *midpoint*: the A17g2 midpoint repeat with every source and candidate cell stored;
  - *dimension*: companion family n = 3 ... 7 at epsilon 1/2, profiles 1x9, 1x17, 1x33 (15 runs,
    descriptive, no oracle);
  - *r6*: R6 data copied verbatim into `A17g2b_R6_INPUT.json` (with the SHA-256 of every source
    file), reanalysed.

Nothing was pre-registered. The checks below are exact comparisons, not hypothesis tests.

## Results

All numbers are in `A17g2b_MEASUREMENTS.json`; `test_a17g2b.py` recomputes the summary, the R6
reanalysis, the midpoint audits and the recombination from the stored rows and cells.

**Oracle audit — no error found.** 120 of 120 runs completed. 0 certified cells contradict the
oracle, 0 OUTSIDE cells touch the set, 0 INSIDE cells were left unconfirmed. The rigorous area
enclosure lies inside the engine interval in 116 runs; in 4 runs (`jordan-b16` at 3/4, all
profiles) the disk crosses two domain edges and the oracle does not decide (NOT_SUPPORTED).

**Certification slack — zero.** In every one of the 120 runs the engine interval equals the ideal
interval on its own leaves (sum of widths 16911/8 both). The unknown area is CROSSING area (8253/4)
and TOUCH area (405/8), never INSIDE or OUTSIDE area left unclaimed. On these models the width is
limited by where the search split, not by the certificates. Mean width as a share of the domain:
0.767 (1x9), 0.562 (1x17), 0.379 (1x33), 0.249 (1x65). A positive lower bound appears in 22 runs,
all Jordan models with b >= 1 (larger disks).

**Midpoint — engine and independent recombination agree.** Sources 1/4 and 3/4 at 1x9, candidate
1/2: before/after [0;18]/[0;18] (1x9), [0;18]/[0;9] (1x17), [0;18]/[0;9/2] (1x33),
[0;18]/[0;27/8] (1x65). The independent implementation gives the same intervals in 4 of 4 rows,
the engine reproduces the registered A17g2 rows exactly, the area pi/4 lies in every interval.
The unknown area of the candidates is again CROSSING and TOUCH only.

**Measurements.** All 141 runs carry a complete record for all three roles (wall, CPU,
meter, backend). Median worker wall time per role over the 135 audit and dimension runs: generate
115 ms, verify 65 ms, independent 65 ms. On 2x2 models the generator spends 650 to 1253 metered
calls per reported probe (median 976). In no run did the verify role enter the native GMP kernel (it is loaded, backend `GMP_PD`,
0 calls). In the companion series the generator entered the native tensor kernel n times for
n >= 4; its operation counts are part of `method_calls` from then on.

**Dimension (descriptive).** Metered calls per probe of the companion family grow like n^3: slope of
log(calls/probe) on log(n) 3.10 (1x9), 3.00 (1x17), 2.87 (1x33), constants 95, 88, 89, largest
relative residual 6 to 11 %. One family, one epsilon, five dimensions; this is a starting point
for the open cost model, not the model.

**R6 reanalysis.**

| R6 statement | Result here |
|---|---|
| Ideal midpoint series, depth 1 to 6, widths 18, 9, 3.375, 1.6875, 0.7734375, 0.38671875 | reproduced exactly with the oracle and the independent recombination; pi/4 inside at every depth |
| Four historical midpoint gains arithmetically consistent | yes; they equal the registered A17g2 rows; the lower end is 0 in all four, so the containment of pi/4 says little |
| Balanced AB/BA benchmark R4 against R5: median 2.55x (2.04 to 3.32) | median reproduced; the run in second position is about 10 % slower (factor 1.10); crossover estimate 2.53x; distribution-free interval for the median [2.04; 3.32] with coverage 31/32; one host, 6 pairs, a SQLite study-ledger fixture outside this repository, not engine performance |
| Disk reference A = -I, sigma_min(zI - A) = abs(z + 1), area pi*eps^2 | correct; already in the repository as CG-F07/CG-F57 and `a17g2_coverage.disk_masks`; the R6 test bracket 3/4 < pi/4 < 11/14 is loose, here enclosed to about 10^-56 |
| Measurement contract (ns, roles Generate/Verify/Independent) | the engine records microseconds and scope `RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR`, which the R6 contract rejects; replaced by a read-back of the recorded values |

## Files

| File | Content |
|---|---|
| `a17g2b_oracle.py` | union-of-disks oracle, exact box classes, audit, rigorous area enclosure, ideal grid |
| `a17g2b_enclosure.py` | independent nested-set recombination by coordinate compression |
| `a17g2b_measure.py` | measurement contract, read-back bound to `snapshot_sha256`, crossover and median interval |
| `a17g2b_study.py` | runner and summary; refuses to overwrite an output file |
| `test_a17g2b.py` | 28 tests |
| `A17g2b_R6_INPUT.json` | R6 data, copied verbatim, with provenance |
| `A17g2b_MEASUREMENTS.json` | all rows, the stored midpoint cells and the summary |
| `A17g2b_AUDIT.md`, `A17g2b_PR_NR.tsv`, `A17g2b_RELEASE_GATES.json`, `A17g2b_FORMULAS_METHODS.tsv` | reaudit, results, gates, register |
| `A17g2b_SHA256SUMS` | stage manifest, pinned in `ci/stage_manifests.sha256` |

## Reproduction

```
python3 -B -m unittest -q test_a17g2b                     # about 7 s, also with -O
python3 -B a17g2b_study.py --out /abs/new-measurements.json # about 2 minutes, 141 engine runs
```

Partitions, intervals, oracle verdicts and the R6 reanalysis are deterministic; timings are not.
A new run is a new file; the runner refuses to overwrite one.

## Limits

The oracle covers diagonal and 2x2 Jordan matrices only, and is a reference, not a proof kernel.
Single runs on one host, synthetic models, one domain. The read-back reads stored receipts; the
A15b audit replay meter is not covered. Timings describe this host only. No Lean/FLINT, no
Windows, no authorization. The gates of `A17g_RELEASE_GATES.json` and
`A17g2_RELEASE_GATES.json` are unchanged.
