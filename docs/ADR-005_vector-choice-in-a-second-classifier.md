# ADR-005: Better vectors in a second classifier version

Status: **accepted for the partition certificate, implemented by stage A17g2h** (2026-12-22), subject
to the owner's merge review. The owner asked for the open next steps to be carried out; accepting this
ADR is the reading of that request, and the merge review is the place to reject it. The delivered
classifier `DIAGONAL_JORDAN_VECTOR_AFFINE_BERNSTEIN_V1` is unchanged and stays the default.

The text from "Context" to "Open questions" is the proposal as written before the stage. "Decision"
says what was built and where the proposal was wrong.

## Context

Stage A17g2g measured cells that the engine leaves UNKNOWN although an exact reference decides them.
Over 33 distinct held-out partitions they are 3.8 % of the interval width. A post-hoc analysis
(`engine/A17g2g_CEILING.json`) decided for each of these cells whether any vector could certify it:

- all 26 INSIDE cells have a rational vector that the delivered `cg_verify.check_leaf` accepts;
- for 11 of them the lowest eigenvector at the centre of the cell is enough, for 11 more a mixture
  of the two lowest eigenvectors there, 4 need the best point of the cell;
- all 4 OUTSIDE cells are decided by the delivered classifier after one bisection;
- on 480 random boxes of random dense matrices, 120 of the 256 UNKNOWN boxes have a vector, 102 from
  the lowest eigenvector at the centre.

The cause is the choice of the vector: `cg_generate.schur` returns the first direction with a
non-positive value. The leaf format and the leaf check need no change. What rejects a better leaf is
the policy check (`POLICY_MISMATCH`), because `verify` recomputes the tag of the fixed classifier.

## Proposal

1. **A new classifier name, never a silent change of V1.** V1 certificates stay valid and verifiable
   byte for byte.
2. **Propose, then check.** V2 keeps every V1 step in order. Where V1 ends with UNKNOWN it tries the
   lowest eigenvector at the centre of the cell, rounded to small rationals, and then one mixture of
   the two lowest. Only the exact leaf check can turn a proposal into a certificate.
3. **The hard part is the verifier.** V1 lets the verifier recompute the tag, which is what makes the
   receipt claim "optimal for the audited fixed policy". A floating-point proposer cannot be replayed
   that way. Two options:
   - (a) the proposer is specified in exact arithmetic (for example inverse iteration with a fixed
     number of steps and fixed rounding), so that the policy stays recomputable;
   - (b) the verifier accepts any leaf that passes the exact check, and the receipt claims soundness
     and optimality only for the recorded map of leaves.
   Recommendation: (a). It keeps the meaning of the receipt.
4. **Registered comparison before adoption**: V1 against V2 on models and matrices not used here,
   with width, metered calls and certificate size.

## Consequences

- On the measured partitions at most 3.8 % of the width can be gained; most of the width is boundary
  and needs splitting. A larger effect is possible where V1 splits a cell that V2 would certify, but
  that has not been measured.
- Every UNKNOWN cell costs more arithmetic. The per-role limit of 2 000 000 metered calls (A17g2c)
  makes that cost relevant.

## Open questions for the owner

- Accept a second classifier version at all, given the size of the measured gain?
- Option (a) or (b)?

## Decision (stage A17g2h)

**The proposal treated two certificates as one.** The engine has two, with different claims:

| certificate | verifier | what the receipt claims | is the policy recomputed? |
|---|---|---|---|
| map, `cg-a3-certificate-v1` | `cg_verify.verify` | optimal for the audited fixed policy | yes (`POLICY_MISMATCH`) |
| partition, `cg-a9-partition-v1` | `a9_partition.verify`, `a14_checker.verify` | `PARTITION_SOUNDNESS_ONLY`, `NOT_PROVEN_OPTIMAL` | no, every leaf is checked for itself |

The adaptive search, the jobs and every engine study since A17g2 use the partition certificate. There
the "hard part" of the proposal does not exist: a better leaf is accepted by both delivered verifiers
as they are, and the receipt means exactly what it meant before.

1. **On the partition certificate: option (b), which there costs nothing.** Floating point proposes, the
   exact leaf check decides, no verifier, schema or receipt changes. The certificate does not name the
   classifier, as before; the generator telemetry does (`A9_BANK_THEN_PROPOSED_VECTOR_V2`).
2. **On the map certificate: nothing.** V2 is not offered there. If it is ever wanted, option (a) of the
   proposal (a proposer in exact arithmetic) is still the condition.
3. **Two ways to use it.** `upgrade` refines a delivered certificate and can never be worse (CG-F93).
   `generate` uses the vectors during the search; it is greedy, so "never worse" is measured, not proved.
4. **V1 stays the default.** The jobs, the ledger and the workspaces bind the digests of the delivered
   generator files. Offering V2 there is a new job profile and a separate decision.

Results of the registered comparison: `engine/A17g2h_README.md`.
