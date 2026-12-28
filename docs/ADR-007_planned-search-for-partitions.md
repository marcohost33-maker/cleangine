# ADR-007: Plan the partition, prove only the plan

Status: **implemented as an option by stage A17g2j** (2026-12-28), subject to the owner's merge review. The delivered search
and the search of A17g2h are unchanged. Nothing is connected to jobs, ledger or workspaces.

## Context

A17g2h ended with the statement that choosing where to split is the only lever left for the interval width. The searches of
`a9_search` and `a17g2h_search` are greedy: they take the largest open cell, classify both halves in both directions and keep the
better direction. Four probes buy one split, and a direction that pays off only two levels deeper can be missed.

A claim has at most 769 dyadic boxes. For a fixed classification of all of them the best partition is a small dynamic program;
`cg_generate.solve` does that for the map certificate. Its cost is the exact classification of every box.

## Options

| option | for | against |
|---|---|---|
| greedy with a deeper look ahead | small change | more probes, still no statement about the result |
| exact classification of all boxes, then the program | optimal for the classifier | several hundred probes per claim |
| **plan with a floating-point guess, prove only the leaves of the plan** | one proof per used cell, optimal if the guess never misses a possible certificate | the condition is tested, not proved |

## Decision

1. The third option, as a separate search (`a17g2j_search`). A leaf counts only after the exact classifier has decided it; an
   unproved leaf is UNKNOWN. The certificate schema, both verifiers and the receipt stay as they are, `NOT_PROVEN_OPTIMAL` included.
2. The guess looks for reasons why a certificate is impossible (CG-M88). Ties at the boundary and the closed forms are settled
   with exact arithmetic, after round 1 of the study had shown what it costs not to do that.
3. Optimality is a separate, optional statement with its own file and its own check (`a17g2j_bound`, CG-F98). It bounds every
   sound partition of the claim, whatever test produced it. It never changes a certificate.
4. Not the default, as with ADR-005.

## Consequences

- Better certificates from fewer probes; numbers in `engine/A17g2j_README.md`.
- Within a claim (same domain, depth, number of leaves) there is little left to gain, and the bound says how much. Progress has
  to come from more depth, more leaves or other cell shapes. That changes the contract (`cg_contract.parse`), so it is a decision
  of its own.
- The coverage objective (roadmap, resolution model) chooses which epsilon to run next with rates measured on the greedy search.
  With this search the rates are different; they have to be measured again before that objective is tested.

## Questions for the owner

- Offer the planned search in jobs and workspaces, instead of the search of A17g2h? Both need a new job profile that binds the
  digests of the new generator files. Recommendation: only one of them, this one.
