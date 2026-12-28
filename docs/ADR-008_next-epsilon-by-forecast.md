# ADR-008: Choose the next epsilon by forecast

Status: **implemented as an advice by stage A17g2k** (2026-12-28), subject to the owner's merge review. The width rule of A17g is
unchanged and stays the only rule in the authenticated decision path.

## Context

A17g chooses the runs of the next round by the width of the intervals. A17g2 showed that a coverage objective is better with an ideal
classifier, but with the real engine it fell below the reference in 22 of 60 cases, because it assumed that every open cell of a run
gets decided. The roadmap proposed separate rates for INSIDE and OUTSIDE, estimated from the sources, and named the condition: only if a new
registered test is passed, a decision schema that carries the objective and its assumptions.

Since A17g2j there is a planner that lays out the whole partition before the first proof.

## Options

| option | for | against |
|---|---|---|
| separate rates | small change of the A17g2 objective | knows how much is decided, not where; +0.1 to 0.2 % over the uniform prior if both are searched alike (the +1.1 % of the registered test came mostly from the search) |
| statistical model of the boundary (stepwise uncertainty reduction) | established for expensive simulations | needs a model of the matrix, many settings, and here the exact function is cheap to evaluate |
| **forecast by the planner, every batch tried** | says where; 99.8 % of the best gain; 4.8 % of the CPU time | floating point; not proved; tied to one search |
| run all candidates | no choice needed | about 20 times the CPU time of the forecasts |

## Decision

1. The third option, as a separate program that writes an advice with `authorization: NONE`.
2. The forecast is stored in the advice. The check repeats the choice with exact arithmetic and does not repeat the forecast. So the check does not
   depend on the floating point of a machine (CG-M91).
3. The advice is made and checked by `a17g2k_advice.py`. Its check also refuses forecasts that no run with the stated limits could produce. Certificates win over forecasts, contradicting forecasts count as open, all batches of at most 12 candidates are tried, among equal gains the smallest batch is taken, then the first by the digests of
   the claims.
4. No promise "never worse than average": the registered test falsified it. After the runs `a17g2k_review.py` proves an upper
   bound for the gain of every other batch (CG-F102). It needs no condition on the forecast.

## Consequences

- With few runs per series the choice matters most: with one run the width rule reaches 81 % of the best gain, the forecast 99.8 %.
- The forecast speaks of the A17g2j search only. Used with jobs, it needs that search there first (ADR-007).

## Questions for the owner

- Take the forecast into the authenticated decision of A17g? The condition of the roadmap is met except for one of the seven hypotheses. It would need a
  new decision schema that contains the forecast and is replayed before a workspace is created, and it depends on ADR-007 and on ADR-006 (who may
  start a run). Recommendation: yes, but after these two.
- Should epsilons have weights? At present each counts the same.
