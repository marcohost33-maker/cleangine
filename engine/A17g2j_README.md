# A17g2j: plan the partition, prove only the plan

Status: additive (docs/ADR-002), RELEASE HOLD. Implements `docs/ADR-007`. No delivered file, verifier, schema or ledger rule
changed. The delivered search stays the default. The stage closes no gate of `A17g_RELEASE_GATES.json`.

## In short

The searches so far are greedy: they halve the largest open cell and see what happens. This stage plans the whole partition at
once with a cheap floating-point guess, proves only the cells of the plan, and plans again when a proof fails. It also computes, for
one claim, a **proven lower bound for the interval width of every sound partition**, so it is known how much is left to gain.

Registered comparison with the greedy search of A17g2h on 160 claims of eight matrix families that had never been run
(n = 2, 3, 5, 8, five frames), same classifier and same limit of probes:

| sum over 160 claims | greedy (A17g2h) | planned |
|---|---|---|
| interval width, full number of probes (129 or 257) | 909.2 | 755.2 (**-16.9 %**) |
| claims narrower / equal / wider than greedy | | 114 / 46 / **0** |
| proven lower bound for any sound partition | 639.8 | 639.8 |
| certificates proven to be the best possible | 7 | 22 |
| probes used | 19 940 | 3 368 |
| metered calls, generate role | 277.2 M | 65.0 M (-77 %) |
| metered calls, verify / independent | 33.7 M / 35.1 M | 40.9 M / 42.3 M (+22 % / +20 %) |
| CPU time of all three roles, one host | 579 s | 236 s (-59 %) |
| claims above the 2 000 000 calls of a delivered job | 40 | 0 |
| width with 33 probes | 2108.3 | 755.9 |
| width with 17 probes | 2486.5 | 848.5 |

Summed over the claims, the plan with 17 probes is narrower than the greedy search with its full number. Both delivered verifiers
accepted every certificate. The verifiers work more because the certificates decide more cells.

This is the third round of the study. **Round 1 falsified the hypothesis "never wider"**, round 2 decided nothing; both are
reported below.

## Use

```
cd engine
python3 a17g2j_run.py claim.json --out cert.json --work 33             # planned search
python3 a17g2j_run.py claim.json --out new.json --continue old.json    # the best refinement of a certificate
python3 a17g2j_bound.py claim.json cert.json --out bound.json          # how much could anyone still gain?
python3 a17g2j_bound.py claim.json cert.json --check bound.json        # check a bound made elsewhere
```

The output is a normal `cg-a9-partition-v1` certificate, written only after both delivered verifier roles have replayed it. Every
delivered tool reads it, and the delivered search can continue from it. 33 probes are enough for nearly every claim of the study.

## How it works

| file | content |
|---|---|
| `a17g2j_plan.py` | `Shadow`: which boxes can have a certificate, by necessary conditions in floating point (CG-M88). `Planner`: the best partition for given decided boxes, a dynamic program over the at most 769 boxes of a claim |
| `a17g2j_search.py` | plan, prove the leaves of the plan, store a refusal, plan again (CG-M87) |
| `a17g2j_vector.py` | the vector proposal of A17g2h with a descent that always ends |
| `a17g2j_run.py`, `a17g2j_worker.py` | the bounded run and its command line |
| `a17g2j_bound.py` | the lower bound (CG-F98) and its check with the arithmetic of the independent checker |
| `a17g2j_study.py` | registration, runner, evaluation |

- **A wrong guess costs width or probes, never soundness.** Only a cell with an exact proof counts as decided; tests replace the guess
  by one that lies.
- A search that ends with `CONFIRMED` reached the best partition for a set of boxes that contains every box the classifier can
  decide, if the guess never missed one (CG-F99). That condition is tested, not proved, so the certificate still says
  `NOT_PROVEN_OPTIMAL`.
- **The bound is a proof.** A closed box that contains a point with sigma_min <= eps and one with sigma_min > eps cannot be decided
  by any sound certificate. Give every other box away as decided: the best partition for that is at least as good as any real one.
  Where the bound equals the width, the certificate is proven to be the best possible for its domain, depth and number of leaves.

## The registered study

Rows as in A17g2h: one synced line per claim, a failed run is a row and is not repeated, missing evidence never helps a
hypothesis (CG-M70). Design, hypotheses, rules and code digests were pushed before the first held-out run of each round.

| round | registration | claims | result |
|---|---|---|---|
| 1 | commit `34777e0` | 160, families chow, leslie, gfpp, twisted, dramadah, invhess, sparse, dense3 | **H2 falsified** by one claim (`sparse-2-coarse`, 33 probes: 13.5 against 11.25); the others not falsified |
| 2 | commit `f3d2459`, corrected search | 160, families hanowa, kms_tri, hilbert, pascal_alt, arrow, bidiag, scattered, dense4 | **all seven inconclusive**: for `hanowa-8-wide` no search with the vectors of A17g2h ended within 120 s, the greedy one included |
| 3 | commit `6a4c73f`, bounded descent, same hypotheses word for word | 160, families unitshift, cauchy_shift, companion_c, minmax, block2, checker, wide_band, dense5 | none falsified |

Round 3, 160 of 160 planned claims read, 960 runs and 160 bounds, none failed, none repeated:

| hypothesis | falsified by | result |
|---|---|---|
| H1 soundness | a rejected certificate or bound, an INSIDE cell of one search meeting an OUTSIDE cell of another, or a width below the bound | **not falsified**: 0, 0 and 0 |
| H2 never wider | one claim, with the full number of probes, 33 or 17 | **not falsified**: 0 of 480 comparisons |
| H3 effect | total reduction below 10 % | **not falsified**: 16.9 % |
| H4 cost | more than half of the metered calls of the generate role | **not falsified**: 23 % |
| H5 few probes | 33 planned probes wider in total than the full greedy search | **not falsified**: 755.9 against 909.2 |
| H6 close to the best possible | more than 25 % of the width above the lower bound | **not falsified**: 15.3 % |
| H7 effect in every family | one of the eight families without a gain | **not falsified**: 12.9 % (dense5) to 21.4 % (minmax) |

Outside the study every delivered partition certificate, the 2178 different ones of this stage included, was computed again with FLINT ball
arithmetic (`scripts/flint_replay.py`, part of CI): 0 contradictions, none left open.

## When it helps, and when it does not

| frame | wide | narrow | few leaves | shifted | coarse |
|---|---|---|---|---|---|
| width reduction, full number of probes | 25.8 % | 23.3 % | 23.8 % | 3.5 % | 1.9 % |

It helps where the number of leaves or the probes limit the greedy search. In the frames shifted and coarse the greedy search has
probes left over and gets close by itself; there the gain is in the cost. By dimension the reduction is 15.6 to 18.5 %. The median over the
claims is 18 %; 46 claims gain no width.

## What is left

Summed over the 160 claims of round 3 at most 15.3 % of the planned width (median of the claims 12.5 %, 23 claims above 25 %, largest 50 %), for any search and any sharper test in the present contract (depth at most 6, at most 128 leaves,
halved boxes). More is only possible with a larger depth, more leaves or other shapes of cells. That is a change of
`cg_contract` and a decision of its own.

## Limits

- One host, synthetic matrices, n <= 8. The size of the gain is a property of these frames.
- "Never wider" is an observation (0 of 160 claims), no theorem. Round 1 shows that it can fail. Claims of one family are not
  independent; with eight families as the units the observation alone excludes only failure rates above about a third.
- Three rounds were needed. The hypotheses did not change between round 2 and round 3, and each round used families that had never been
  run, but the final result is the one after two corrections.
- The meter counts exact arithmetic only. The floating-point work of the plan is bounded by the CPU and wall limits.
- **Not connected to jobs, ledger or workspaces.** That is a decision for the owner (ADR-007).
- No formal proof, Linux only.
