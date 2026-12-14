# Cleangine A17g2b — reaudit of review round R6, disclosures and limits
14.12.2026 · RELEASE HOLD

## Scope
A17g2b adds analysis code, one study, its documents and a verbatim copy of R6 data. It changes no
delivered file, no ledger rule, no proof kernel and no authorization. Every engine run used the
delivered A17d/A17f path and was read back with the strict A17g reader. Statements are about the
synthetic models named in `A17g2b_README.md`; they are exact computations and single measurements
on one host, not proofs about the engine in general.

## Source under review
Review round R6 of Coworker Research (cross-family reviewer), 14.12.2026: report
`2026-12-14_GPT62_Cleangine_R6_Reaudit.md` and bundle `Cleangine_R6_2026-12-14.zip`
(SHA-256 `b6486745361255e74ec61e1997f64ade094def5125426a50b2ceb4eff529ee48`). Checks done here on
the bundle: manifest 19 of 19 files match; the 20 R6 tests pass in normal mode and with `-O`
(Python 3.13.18). The R6 data used below were copied verbatim into `A17g2b_R6_INPUT.json`, each
source file named with its SHA-256. No R6 code was copied into the engine.

## R6 findings against the repository

| R6 | R6 statement (short) | Result of the reaudit | Handling in A17g2b |
|---|---|---|---|
| R6-01 | fixed AB order in R5 benchmark pairs, drift possible | **confirmed and quantified.** In the six balanced pairs the run in second position is slower by a factor of 1.10. AB pairs alone give a median of 2.28, which is the earlier fixed-order R5 value (2.30); BA pairs give 2.59. The rise from 2.30 to 2.55 is mostly the order effect, not a change of the code. Crossover estimate 2.53x | `a17g2b_measure.crossover`, distribution-free median interval [2.04; 3.32], coverage 31/32 (n = 6) |
| R6-02 | 100-slot bench measures FAILED fixtures | agreed; the fixture is a SQLite study ledger outside this repository | the benchmark is not used for any engine statement |
| R6-03 | no proof of linear complexity of the cached state | agreed | no claim |
| R6-04 | 464/466 rows: 462 COMPLETE, 2 FAILED, 2 sources missing | agreed for the historical A17g2 rows | the midpoint repeat now stores every source and candidate cell and reproduces the four registered rows exactly; the historical raw cells stay missing |
| R6-05 | midpoint evaluation lacks an independent geometric reference; no adaptive engine adapter | **the reference existed already** (CG-F07, CG-F57, `a17g2_coverage.disk_masks`, `test_certified_cells_agree_with_exact_disk`); the adapter to real engine cells was missing | oracle audit of 120 engine runs and of the midpoint cells; independent recombination equals `compare_rounds` in 4 of 4 rows |
| R6-06 | historical operation values missing; summed worker wall time is not end-to-end | **partly wrong.** The engine records per role, in every committed epoch, wall time, child CPU time, the A10 meter and the backend counters; only the A17g2 runner did not keep them, and its temporary workspaces are gone. The R6 contract rejects the CPU scope the engine records and asks for nanoseconds the engine never measured | read-back bound to `snapshot_sha256`, values as recorded (microseconds), `None` against `0`, sums only within one scope |
| R6-07 | hashes are no trust boundary | agreed | the read-back checks integrity against the authenticated response, nothing more |
| R6-08 | knowledge matrix is a delta | agreed | separate stage register `A17g2b_FORMULAS_METHODS.tsv` |
| R6-09 | NMA, DIGI, Windows, native build, raw records open | agreed for this repository (NMA and DIGI are other projects) | gates unchanged |

Further points:

1. **"Full operation instrumentation" is not open in the sense R6 states it.** The native GMP
   kernels report their operation counts into the same A10 meter (`a11_native.positive_integer`,
   `a12_poly`: `m.count += count.value`), so `method_calls` is the quantity the arithmetic cap acts
   on, Python and native together. What is open: separating the two once a native kernel ran, and
   the A15b audit replay meter, which is stored beside the job and not bound by `snapshot_sha256`.
   In this study the verify role never called its native kernel (0 calls in 141 runs), and the
   generator entered the native tensor kernel only for companion models with n >= 4.
2. **The containment of pi/4 in the four historical midpoint intervals is uninformative.** All four
   lower ends are 0. The rigorous enclosure here (width about 10^-56) is checked against every
   interval, but the statement that carries information is the agreement of the intervals.
3. **The R6 test bracket 3/4 < pi/4 < 11/14** holds but is loose (11/14 - pi/4 = 3.2 * 10^-4).
4. **The R6 ideal series is a uniform grid of up to 4096 tiles**, as R6 states; it cannot be
   compared with the engine's 64-leaf budget. A17g2b adds the like-for-like comparison: the best
   interval on the engine's own leaves. It equals the engine interval in 120 of 120 runs.
5. **PROV-O** is cited by R6 as provenance vocabulary without a certification claim; A17g2b records
   provenance as SHA-256 of every input file and of the code that produced the measurement file.

## What the study adds beyond R6
- **No certification slack on the covered models.** The unknown area is CROSSING and TOUCH area
  only. A better result on these models needs different leaves (where the search splits), not
  sharper certificates. This narrows the open "resolution model" item of the roadmap.
- **Metered arithmetic per probe grows about like n^3** (companion family, n = 3 ... 7, slope
  2.87 to 3.10, constant 88 to 95). This is a first measured input for the open cost model per
  probe; it is not that model.

## Disclosures
1. Nothing was pre-registered; this stage reports exact checks and descriptive measurements.
2. Pilot runs preceded the study: a 20-run pilot (each model at 3/4 with 1x65 and at 1/4 with
   1x9) and a run of the midpoint and R6 parts. Their outputs were not kept.
3. The full study was run three times. The first two outputs were discarded because the code
   changed afterwards: a corrected docstring of the meter scope (see point 1 above), the added
   dimension fit, a redundant size check and unused imports. Summary counts,
   intervals, verdicts and the R6 reanalysis were identical in all three runs; timings differed.
   The shipped file is the third run; `test_shipped_measurements_are_consistent` binds it to the
   current code by SHA-256.
4. The oracle covers diagonal and 2x2 Jordan matrices. The other A17g2 families (companion,
   Hatano-Nelson) are not audited.
5. Four of 120 area verdicts are NOT_SUPPORTED (`jordan-b16` at 3/4: the disk crosses two edges
   of the domain). They are reported, not approximated.

## Guards and tests
Every guard of the new modules has a test that fails without it (`test_a17g2b.py`, 28 tests,
normal and `-O`). Cross-implementation checks: the oracle classifier against
`a17g2_coverage.disk_masks` on 2784 random cells; the recombination against a pointwise
evaluation on 40 random quadtree instances and against `a17g_adaptive.compare_rounds` on real
runs; the rigorous enclosures against `math` floats and against the historical constant CG-F08.

## Limits
Single runs, one host (Linux x86-64, Python 3.13.18, 4 CPUs), synthetic models, domain [-3,3]^2.
Stored receipts, not fresh replay. Timings describe this host only and decide nothing. No Lean,
FLINT, Windows, global quota or authorization. Release HOLD; the gates of
`A17g_RELEASE_GATES.json` and `A17g2_RELEASE_GATES.json` are unchanged.
