# Cleangine A17g2 — pre-registered profile study and transfer-aware planning prototype (14.12.2026)

RELEASE HOLD. Analysis only. Additive stage (docs/ADR-002): the A17g delivery is unchanged, no
ledger rule, no solver and no authorization changes. Linux/POSIX, Python standard library.

## What the stage answers

A17g compared three execution profiles (epochs x work) on four models and repeated one adaptive
midpoint with zero gain. Two questions stayed open (project report Rev05, chapters 7 and 8):

1. Does a profile matter beyond its probe count, and what does it reserve and consume?
2. Is the sum of widths a usable batch objective when candidates are coupled by proven inclusion?

## Method

The plan was frozen before the runs: `A17g2_PREREGISTRATION.json`, digest
`34594c6211a0293b247b6366a580c7f8ccaf1a093088e6f9c396dc6f72e9bc57`, committed and pushed before the
first confirmatory run. It discloses the exploratory probe that preceded it.

- **Mechanism model** (read from `a9_search.py`, CG-F55): a split attempt costs four probes, a fresh
  epoch spends one probe on the root, the probe cache lives for one epoch.
  `splits(k,w) = floor((w-1)/4) + (k-1)*floor(w/4)`.
- **Design**: 16 profiles in five groups of equal predicted splits (2, 4, 5, 8, 16), including the
  equal-probe controls 1x18 against 2x9, 1x34 against 2x17, 1x66 against 2x33 and the pair 2x11
  against 1x22 (equal probes, unequal predicted splits). Three training families (Jordan,
  diagonal, companion; five models each) and one held-out family (Hatano-Nelson, five models).
  Domain [-3,3]^2, epsilon 1/2, depth 6, leaf budget 64. One run per cell, seeded run order.
- **Path**: every run uses a new A17d workspace, reserve, A17f start/step/finalize and is read back
  with `a17g_adaptive.strict_records`. Process pinned to one CPU.
- **Order**: training families, analysis frozen with digest
  `51f324137b03c594525adcf4882e5cb712b0128daf531855b8b0e72e909a8305`, then the held-out family, the
  midpoint repeat and the coverage series. A run that does not complete stays in the tables.
- **Statistics**: exact rational intervals; percentile cluster bootstrap over models, 10 000
  resamples, seed 20261214 (CG-F60).

## Results

All numbers are in `A17g2_MEASUREMENTS.json`; `test_a17g2.py` recomputes the analysis from the
stored rows.

| Hypothesis | Training (15 models, 240 runs, all complete) | Held-out (5 models, 80 runs, 78 complete) |
|---|---|---|
| H1 equal predicted splits give the identical partition | supported, no counterexample | supported on the completed runs |
| H2 2x11 equals 1x17, 1x22 equals 1x21 | supported | supported |
| H3 width does not increase with predicted splits | supported | supported |
| H4 two epochs consume more measured time at equal result | median ratio 2.03, 95 % interval 1.98 to 2.19 (75 pairs) | 1.75, interval 1.65 to 1.85 (24 pairs) |
| H5 leaves = 1 + splits unless saturated (descriptive) | 6 deviations, all saturated | no deviation |

Mean width as a share of the domain (training, 15 models): 0.833 at 2 splits, 0.683 at 4, 0.600 at
5, 0.463 at 8, 0.297 at 16. Median wall time of one run: 628 ms (1x9), 685 ms (1x17), 735 ms
(1x33), 775 ms (1x65); 1374 ms (2x9), 1382 ms (2x17), 1525 ms (2x33). A single epoch reserves
24 s CPU, 40 s wall time and 10^7 arithmetic calls whatever its work; two epochs reserve 58 s,
100 s and 2.4*10^7.

**Decision rule R — rejected as registered.** R replaces a profile with several epochs by the
single-epoch profile of equal predicted splits. On the held-out family 24 of 25 replacements
returned the identical partition and reserved less. One did not: for `hatano_nelson-8`, 2x33
completes with [9/8; 99/8], 1x65 ends `HOLD_FAILED`. The registered criterion counts this as a
rejection. Post hoc diagnosis (see audit): the compute operation hits its arithmetic cap of
2*10^6 metered calls; 33 probes of this model already use 1.44*10^6.

What follows from it: epochs do not improve a result. They are the way to stay below the
per-operation caps. A single epoch with `work = 1 (mod 4)` is the cheapest profile as long as it
stays below those caps; whether it does is not known before the run, and a failed reservation is
not refunded. A cost model for the metered arithmetic per probe is open.

**Midpoint repeat — prediction met.** Source: diagonal model at epsilon 1/4 and 3/4 with profile
1x9, candidate 1/2 chosen by `a17g_adaptive.decide`, executed through `initialize`, compared with
`compare_rounds`. Observed width reduction: 0 (1x9), 9 (1x17), 27/2 (1x33), 117/8 (1x65), each as
predicted. The zero gain recorded in A17g is a depth effect of profile 1x9.

**Transfer-aware objective (CG-F56) — supported with an ideal classifier, not with the engine.**
Series: sources at epsilon 1/4 and 3/4, candidates 5/16, 3/8, 1/2, 5/8, 11/16, batch sizes 1 to 3.
Reference: the mean realized reduction over all batches of the same size (the A17g width rule
ties on all five candidates).

| Level | Greedy against the tie-class average | Greedy equals the best batch |
|---|---|---|
| a: exact Jordan geometry, ideal 16x16 classifier (5 series) | above in 15 of 15 | 7 of 15 |
| b: engine, profile 1x33 (20 series) | above in 26, equal in 12, **below in 22** of 60 | 23 of 60 |

H6a is supported, H6b is not. As a predictor of the realized reduction the width sum has the
smaller mean absolute error at both levels (level b: 23.5 against 54.2 for f_1 and 27.0 with the
plug-in rate). Post hoc and exploratory (`A17g2_POSTHOC.json`): on the ten 2x2 models 86 % of the
newly resolved area at 33 probes is OUTSIDE area, which transfers to smaller epsilon only; the
median candidate, which the uniform prior prefers, was the best single candidate in none of nine
series. The prior assumes a symmetric classifier; the engine at this depth is not.

Consequence: the coverage objective is **not** wired into the decision path. It needs a
resolution model with separate INSIDE and OUTSIDE rates first, and a new registered test.

## Files

| File | Content |
|---|---|
| `a17g2_design.py` | mechanism model, profiles, model families, exact bootstrap, frozen plan |
| `a17g2_coverage.py` | coverage objective, greedy, exhaustive reference, width prefix, realized reduction, exact Jordan disk |
| `a17g2_study.py` | runner and analysis; phases run once |
| `a17g2_posthoc.py` | exploratory diagnostics, kernel level |
| `test_a17g2.py` | 25 tests |
| `A17g2_PREREGISTRATION.json` | frozen plan |
| `A17g2_MEASUREMENTS.json` | all rows and analyses |
| `A17g2_POSTHOC.json` | exploratory, not registered |
| `A17g2_AUDIT.md`, `A17g2_PR_NR.tsv`, `A17g2_RELEASE_GATES.json`, `A17g2_FORMULAS_METHODS.tsv` | audit, results, gates, register |
| `A17g2_SHA256SUMS` | stage manifest, pinned in `ci/stage_manifests.sha256` |

## Reproduction

```
python3 -B -m unittest -q test_a17g2          # also with -O
python3 -B a17g2_posthoc.py                    # working copy only: rewrites A17g2_POSTHOC.json
python3 -B a17g2_study.py --raw /abs/new-folder --output /abs/new-measurements.json
```

A new study run is a new measurement (about 15 minutes, 466 engine runs). Partitions and
intervals are deterministic; timings are not. Do not overwrite the shipped measurement file.

## Limits

One run per cell on one shared host. Synthetic benchmark models, one domain, one epsilon for the
profile phases. The mechanism model describes `a9_search.py` as shipped, not an optimal search.
Stored receipts, not fresh replay. No formal Lean/FLINT qualification, no Windows, no global
quota, no authorization. The open gates of `A17g_RELEASE_GATES.json` are unchanged.

Resume provenance (review of 2026-12-15): `a17g2_study.py` reloads an existing phase file from
`--raw` unchanged, but writes the `host` block from the interpreter that produces the output. A raw
folder resumed on another host or Python version would therefore mix environments under one `host`
label, and nothing in the runner detects that. The stored `A17g2_MEASUREMENTS.json` is pinned to the
exact runner bytes (`test_a17g2.py` compares its `code` hashes with the shipped files), so the runner
is not changed in this stage: a fix would detach the stored measurement from the code that produced
it. A rerun of this stage must use a new, empty `--raw` folder. Per-phase provenance (recorded when a
phase is first written, compared on resume, refused on mismatch) is a requirement for the runner of
the next stage.
