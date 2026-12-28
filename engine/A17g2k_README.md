# A17g2k: which epsilon next, by forecast

Status: additive (docs/ADR-002), RELEASE HOLD. Implements `docs/ADR-008` and answers item 3 of the roadmap as it stood on
2026-12-28. No delivered file, verifier, schema or ledger rule changed. The width rule of A17g stays the only one in the authenticated
decision path. The stage closes no gate of `A17g_RELEASE_GATES.json`.

## In short

A series is one matrix with several epsilons. Some are computed, others are waiting, and only one, two or three more runs are to be
made. Which ones? A cell that is INSIDE for one epsilon is INSIDE for every larger one, and a cell that is OUTSIDE is so for every smaller
one, so a run helps other epsilons too. The best choice depends on the cells the run will decide, and those are not known before.

Earlier rules guess with a rate: "a run resolves so many percent". This stage asks the planner of A17g2j instead. It lays out the
whole partition with a floating-point guess before anything is proved. That is already a forecast, cell by cell, at about a
twentieth of the price of the run.

Registered comparison on 128 series with matrices that had never been run (eight families, n = 2, 3, 5, 8, four kinds of series, five
candidates each, batches of 1, 2 and 3: 384 decisions). All candidates were run, so the gain of every possible batch is known:

| rule | share of the best possible gain | below the average batch | equal to the best batch |
|---|---|---|---|
| **forecast** (this stage) | **99.8 %** | **1** of 384 | 350 |
| separate rates for INSIDE and OUTSIDE (proposal of the roadmap) | 95.9 % | 22 | 168 |
| uniform prior (A17g2) | 94.8 % | 39 | 141 |
| widest interval first (A17g, in use) | 88.7 % | 93 | 70 |
| average batch of the same size | 82.6 % | | |

**One of the seven hypotheses is falsified:** "never below the average batch" fails in one of the 384 decisions. See below.

## Use

```
cd engine
python3 a17g2k_advice.py --source eps1.json eps1_cert.json --candidate a.json b.json c.json --batch 2 --work 33 --out advice.json
python3 a17g2k_advice.py --source eps1.json eps1_cert.json --candidate a.json b.json c.json --check advice.json
# run the claims it names with a17g2j_run.py --work 33, then:
python3 a17g2k_review.py --source eps1.json eps1_cert.json --candidate a.json b.json c.json --run b.json b_cert.json --run c.json c_cert.json --out review.json
```

The advice names the claims to run next with `a17g2j_run.py --work 33`. It carries `authorization: NONE`: it starts nothing and
reserves nothing. Sources are checked by both delivered verifiers before they count.

**After the runs, prove how good the choice was.** `a17g2k_review.py` gives a proven upper bound for the gain of every batch of the same size,
with any search and any sharper test, as long as the certificates are sound and keep domain, depth and leaves of the claims (CG-F102). It
uses the certificates of the runs and exactly decided points, and no forecast. On the 384 decisions of the study:

| | batch of 1 | batch of 2 | batch of 3 | all |
|---|---|---|---|---|
| gain as a share of the proven upper bound | 90.2 % | 82.8 % | 91.6 % | **88.0 %** |
| choices proven to be the best possible | 46 | 8 | 24 | 78 of 384 |
| bound below the best gain really reached (would be an error) | 0 | 0 | 0 | 0 |

The true share is 99.8 %; the rest is the price of a proof for all methods. For a single decision the proven share goes down to 54 %. One
review takes seconds (n = 2) to about a quarter of a minute (n = 8). These figures are descriptive, from the rows of the registered run (`A17g2k_REVIEW.json`).

There is also a quick look without a proof: `forecast_gain` minus the area really gained bounds the loss if no other batch would have brought more than was
foretold for the chosen one (CG-F101). That held in 384 of 384 decisions, but it cannot be checked.

## How it works

| file | content |
|---|---|
| `a17g2k_forecast.py` | `forecast`: the cells a run is expected to decide; `gain`: the open area a batch removes over all candidates (CG-F100); `best`: every batch is tried, at most 12 candidates. Its own advice is the first version; it stays because its digest is registered |
| `a17g2k_advice.py` | the program to use: advice and check, with four corrections to the first version (see the audit) |
| `a17g2k_review.py` | after the runs: the proven upper bound for every other batch, and its check |
| `a17g2k_study.py` | registration, runner, the four rules, evaluation |
| `a17g2k_review_study.py` | the bound, and the rules with equal search, on the stored rows |

- **What is proven wins.** Where a forecast contradicts a certificate, the certificate holds. Where two forecasts contradict
  each other, the area counts as open.
- **A wrong forecast costs a less useful run, never a wrong result.** No cell is decided here.
- **The forecast is stored as data (CG-M91).** `--check` repeats the choice from it with exact arithmetic, byte for byte, on any
  machine. It does not repeat the floating-point guess, and it says nothing about whether the forecast comes true.
- Every batch is tried instead of a greedy choice. With at most 12 candidates that costs nothing, and it brings a little: the forecast with a greedy search
  reaches 99.35 % instead of 99.78 %.
- An epsilon that was computed coarsely may be advised again with more depth or more leaves. A run that is expected to bring nothing is not advised.

## The registered study

Design, hypotheses, rules and code digests were pushed in commit `e5cc806` before the first held-out run. One round, 128 of 128
series read, 192 source runs and 640 candidate runs, none failed, none repeated. Missing evidence never helps a hypothesis (CG-M70).

| hypothesis | falsified by | result |
|---|---|---|
| H1 soundness | a rejected certificate, or certificates of a series that contradict each other | **not falsified**: 0 and 0 |
| H2 never below the average batch | one decision | **FALSIFIED** by `lauchli-5-between`, batch of 3: 16 against 16.1 |
| H3 close to the best batch | less than 98 % of the best gain in total | **not falsified**: 99.8 % |
| H4 accuracy | foretold and real gain differ by more than 3 % in total | **not falsified**: 0.88 % |
| H5 better in every family | one of eight families without a gain against the width rule or the uniform prior | **not falsified**: +9.3 to +19.5 % against width, +3.5 to +6.9 % against uniform |
| H6 proposal of the roadmap | separate rates gain no more than the uniform prior in total | **not falsified** as registered (+1.1 %), but **not because of the rates**, see below |
| H7 cost | forecasts take more than a fifth of the CPU time of the runs | **not falsified**: 4.8 % (58.9 s against 1229 s in three roles; 11.8 % of the generator role alone) |

**Why H2 fell.** For epsilon 3/8 the guess hoped for INSIDE cells of area 1 that the exact classifier could not certify. The batch with that
epsilon was therefore overrated. "Never" is too much for a guess that can be wrong. There is no second round: a rule that never
falls below the average would need a forecast that is never wrong. What can be said instead is CG-F101.

**What the registered comparison of the rates hides.** The uniform prior was used as delivered, with a greedy search; the rates tried every batch. With the
same search on both sides (computed afterwards on the same rows, descriptive):

| objective | greedy | every batch tried |
|---|---|---|
| uniform prior | 94.8 % (registered) | 95.7 % |
| separate rates | 94.9 % | 95.9 % (registered) |
| forecast | 99.4 % | 99.8 % (registered) |

So separate rates bring 0.1 to 0.2 %, and with every batch tried they are worse in three of eight families (absdist, dense6, forsythe). The lead of the forecast does not
depend on the search.

## When it helps

| kind of series | forecast | rates | uniform | width | average |
|---|---|---|---|---|---|
| between (sources on both sides) | 99.5 % | 94.8 % | 93.4 % | 85.5 % | 84.4 % |
| spread (sources in the middle) | 100.0 % | 98.6 % | 96.3 % | 91.3 % | 78.1 % |
| below (one larger source) | 99.6 % | 91.5 % | 90.3 % | 83.7 % | 84.1 % |
| above (candidates mostly larger, 65 probes) | 100.0 % | 98.0 % | 97.9 % | 92.5 % | 83.4 % |

The width rule in use is no better than chance in series of the kind "below", and hardly better in "between". With a batch of one it
reaches 81.3 % of the best gain, with three 94.0 %: the more can be run, the less the choice matters.

## Limits

- The matrices are new, two of the families are not quite: `forsythe` has the structure of `perturbed_jordan`, and `dense6` is random and dense like `dense`, both
  known from the exploration. H5 also holds in the other six.
- One host, synthetic matrices, n <= 8, five candidates, depth 6, 64 leaves. Series of one family are not independent; the family is the unit
  in H5.
- The forecast speaks of a fresh search of A17g2j with a stated number of probes. For the delivered search, or for refining an existing
  certificate, it was not tested.
- Every candidate counts with the same weight. If one epsilon matters more, this is the wrong objective.
- The bound of `a17g2k_review.py` is loosest for two runs that would settle the same area, because that area is counted twice.
- **Not connected to the decision path of A17g.** That needs a decision of the owner (ADR-008).
- No formal proof, Linux only.
