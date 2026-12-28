# A17g2k audit and falsification notes

## Claims under test

1. "The coverage objective needs a model with separate rates for INSIDE and OUTSIDE" (roadmap, after A17g2). **Too weak a remedy.** Separate rates gain
   1.1 % over the uniform prior and close about a fifth of its distance to the best batch. What was missing is where the cells lie, not how
   many there are.
2. "The model has to describe where the search splits" (roadmap, after A17g2b). **Confirmed.** The planner of A17g2j is such a model, and with it the choice
   reaches 99.8 % of the best gain.
3. "The choice by forecast is never worse than the average batch." **Falsified**, by one of 384 decisions.
4. "The forecast is always right." Falsified: 8848 of 1 876 928 foretold tiles (0.47 %) were not decided, and 336 decided tiles were not foretold.
   The foretold gain was met exactly in 274 of 384 decisions and never exceeded.

## The falsified hypothesis

`lauchli-5-between`, sources 1/4 and 3/4, batch of three from 5/16, 3/8, 1/2, 5/8, 11/16:

| batch | gain |
|---|---|
| forecast: 3/8, 5/8, 11/16 | 16 (foretold 18) |
| average of the ten batches | 16.1 |
| best | 17.5 |

The forecast for 3/8 contained INSIDE cells of area 1. The exact classifier refused them, and the new plan found no others. The width rule chose the same
batch. The two decisions next to it (batch of two, and `lauchli-5-below`) lose area for the same reason but stay above the average.

The rule was not changed afterwards. A correction made with this series in view would need another registration and other families (ADR-003,
decision 4), and it could at best move the error, because a floating-point guess gives no guarantee. The bound on the loss (CG-F101) holds without one.

## Errors made and corrected while building the stage

- **The first evaluation of the exploration stopped** with `STUDY_ELIGIBLE`: in some series the sources had closed so much that not enough candidates were open.
  A batch size now counts only if there is something to choose. In the held-out data all 384 decisions count.
- **The first held-out families were not all new.** `convdiff` had been used in A17g2h, and one tridiagonal matrix equalled another one for n = 2. Both were
  replaced before registration; `test_heldout_matrices_are_new` compares with all earlier studies.
- **The threshold of H4 was tightened** from 5 % to 3 % after the exploration (0.92 %), before registration. The exploration was then run again with the final code,
  with the same results; the stored rows are those of the second run.
- **The first attempt to join the held-out shards came while one series was still running.** The script counts the lines and refused; nothing was written.

## Not registered

- The breakdown by kind, dimension and batch size, the comparison decision by decision, and everything about CG-F101. That the foretold gain was never
  below the best real one in 384 decisions was seen after the run. It is an observation.
- Kinds of series, epsilons, sizes and thresholds were chosen after the exploration on families of earlier stages.

## How much each test could have failed

H1 can only fail through a defect of a verifier or of the evaluation, because unverified results are not returned; the comparison across epsilons is the stronger
part. H2 was open and failed. H3, H4 and H7 were open with wide margins after the exploration (99.9 %, 0.92 %, 4.7 %). H5 and H6 were
open; for H6 the exploration had shown a lead of 0.4 % only. In 69 decisions separate rates did worse than the uniform prior, in 111 better.

## Second computation

`scripts/flint_replay.py` now covers the certificates of this stage as well: 3690 different delivered partition certificates and 6 new ones, 47 313 decided cells,
0 contradictions, none left open.

## Mutation sweep

Operator, boundary, constant and guard mutants, run with the tests of the module.

| module | mutants | survivors | what survives |
|---|---|---|---|
| `a17g2k_forecast.py` | 104 | 6 | limits of the command line, the length of an error text, one guard behind another, `>` against `>=` where both give the same plan |
| `a17g2k_study.py`, rules, evaluation and files | 149 | 28 | timing fields, texts, chunk size, factors that cancel in a ratio; two gaps, the limit of H5 and the list of missing rows, and the shard guard got a test afterwards |

- The first sweep of the study module reported 0 survivors of 275. That was worthless: a test compares the digest of the code with the registration and fails for every
  change. The numbers above are without that test.
- The definitions of the matrices were left out; the registered digest of the design fixes them.

## Attribution

Choosing batches of runs to learn the region above a threshold is known as stepwise uncertainty reduction (Chevalier, Ginsbourger and others);
that work treats one threshold with a statistical model, here the thresholds are nested and the results are proofs. Bounding the loss of a
decision by the error of the estimate it was made with is standard in learning theory and in optimisation with predicted costs. That greedy selection
suffers under noisy values is due to Hassidim and Singer. For choosing the next epsilon of a pseudospectrum the search found nothing; that is a statement
about a search of titles and summaries, not about the literature.
