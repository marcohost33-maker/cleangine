# ADR-004: Capped single-epoch profile in the A17g planner

Status: **proposed** (2026-12-17). No code. Planning defaults stay unchanged until this ADR is
accepted by the owner and an implementing stage passes its own tests and review.

## Context

The A17g planner (`a17g_adaptive.choose`, `decide`, `initialize`) builds plans with one uniform
profile (epochs k, work w) for all selected cases, ranks prefixes on an exact Pareto front of
opportunity against four reservations, binds everything into a decision digest, and replays the
decision byte for byte before it initializes a workspace.

Three stages measured what a profile costs:

- A17g2: equal predicted splits give identical partitions; a single epoch of equal splits is
  cheaper but can exceed the per-role call limit of one compute operation.
- A17g2c: the per-role limit (2 000 000 metered calls, 8192 bits per epoch) decides completion in
  120 of 120 runs; a frozen cost model admitted 44 single epochs, 0 failed, calibration rejected.
- A17g2d: a calibrated model (leave-one-family-out envelope) admitted 40 single epochs on four
  further unseen families, 0 failed, calibration supported (60 of 60 per role), usefulness 40 of
  53. Over both rounds: 84 admitted, 0 failed, same partition in every comparable pair, median
  0.70 to 0.76 of the metered calls of the two-epoch request.

## Proposal

1. **The model is an input of the decision, not a default.** `decide` takes an optional
   registered model (the `model` object of `A17g2d_PREREGISTRATION.json`) and records its
   `model_digest` and the code hash of `a17g2c_cost.py` in the decision. Without a model the
   decision is byte-identical to today's.
2. **The capped profile is an additional candidate, never a replacement in place.** For each
   requested profile (k, w) with k >= 2, the planner adds (1, 1 + 4 splits(k, w)) as a candidate
   profile for a prefix only if `a17g2c_cost.feasible` holds for the largest dimension n in that
   prefix (per-role upper prediction <= the delivered limit) and 1 + 4 splits <= 129. The Pareto
   front then decides; the requested profile stays on the front unless it is dominated.
3. **Validated domain.** The candidate is offered only for eps, n, w inside the measured domain
   (eps 1/2, n <= 8, w <= 129) and for domain, depth and budget equal to the studied frame. Outside
   it the planner behaves as today. The domain is part of the decision record.
4. **Replay.** `initialize` recomputes the decision with the same model; any difference in the
   model digest, the code hash or the feasibility results fails `DECISION_REPLAY`, as today.
5. **No change to authority.** Reservation, metering and the no-refund rule stay as they are. A
   failed admitted epoch fails like any other operation; the plan is not silently retried with
   another profile. Single-use activation remains the subject of A17g3.

## Consequences

- Plans may become cheaper by about a quarter of the metered calls where the model admits a
  single epoch, with the same partition as measured so far.
- The decision depends on a fitted float model. It is stored as decimal strings and evaluated
  the same way on replay; a different libm could in principle flip a case at the limit. The
  implementing stage must test replay on the CI interpreters and record any flip as a replay
  failure, not as a silent change.
- The evidence is two held-out rounds on eight synthetic families, one host, one run per cell.
  The implementing stage should register a third test on real user matrices, if any exist, before
  the candidate is offered by default.

## Open questions for the owner

- Accept the candidate only behind an explicit flag first, or as a default once implemented?
- Should a failed admitted single epoch be recorded as evidence against the model (a learning
  loop), and who may refit the model?
- Order relative to A17g3: this ADR does not need A17g3, but A17g3 changes what a decision may
  do; implementing both in one stage would make review harder.
