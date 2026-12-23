# ADR-006: Single-use activation and a project-wide resource contract (A17g3)

Status: **proposed** (2026-12-23). Design only, no engine code. A17g3 changes what a decision is allowed
to do, so the design is reviewed before anything is built (roadmap, order of the next stages, item 1).

## Context

`a17g_adaptive.initialize` recomputes a decision and creates a workspace for it. Its docstring says what
it does not do: "plan admission, not single-use authorization; repeated decisions can fork". Today:

- one decision can be initialized into any number of destinations, each with the full budget;
- `budget` in a decision is a ceiling for that decision. Nothing adds up over decisions;
- a workspace is protected against tampering by its key and against staleness only by the head the caller
  supplies. If an old workspace and its old head are both restored, nothing notices. Tried on the delivered code:
  reserve a case, put the earlier directory back at the same path, reserve again with the earlier head. It is
  accepted, with the same new head and the same budget. (A copy at another path is refused.)

Open gates: `cumulative_workspace_budget_and_single_use_decision`, `independent_monotonic_anchor`.

## What can and cannot be had

A copy of a directory is indistinguishable from the original. Whatever a purely local ledger records, a
restored earlier copy has not recorded it. **Single use therefore needs one thing that is not restored
together with the ledger**: a register that only moves forward and is changed by compare-and-swap. Without
it the best possible promise is "single use as long as nobody restores a copy and nobody runs two clients".

## Proposal

**1. Contract.** A project ledger holds the limits for the four reservation fields (`probes`, `cpu_s`,
`wall_s`, `arithmetic_calls`) and the list of activations. Limits are fixed at creation.

**2. Activation.** Each entry holds the decision digest, the source binding, the full plan total as its
charge, the destination, and the expected first head of the new workspace. That head can be computed before the
workspace exists, because `a17d_workspace.init` is deterministic for a given key, path and plan.

| status | meaning | next |
|---|---|---|
| `INTENT` | charged; the workspace may or may not exist | `ACTIVE`, `FORFEITED` |
| `ACTIVE` | the workspace exists and has the expected first head | final |
| `FORFEITED` | given up; the charge stays | final |

A decision digest that occurs in the ledger, in any status, is never activated again. The charge is taken with
`INTENT` and never returned, like every reservation since A10.

**3. Order of the steps.** Every change of the ledger does this:

1. write the next state to a new file **named by its own head** (create only, synced);
2. advance the anchor from the old head to the new one by compare-and-swap;
3. publish the file as the current ledger.

The change has happened when step 2 succeeds, not before and not after.

**4. Recovery, also of a lost response.** Read the anchor.

- It equals the head of the current ledger: nothing is pending.
- It equals the head of a prepared file: step 3 was lost. Publish that file.
- Neither: the ledger is **stale**. Refuse. There is no automatic repair; the current files must be found.

For an entry in `INTENT`: no workspace at the destination, create it (the same activation, not a second
one); a workspace with the expected head, `ACTIVE`; anything else, `FORFEITED`.

**5. Use.** A workspace may be used only while its entry is `ACTIVE` in a ledger whose head equals the anchor.

**6. Cases inside a workspace.** Activation alone is not enough: a restored workspace would run its cases again.
The start of each case is therefore an entry of the same ledger, keyed by workspace and case, and work begins only
after its anchor step. Work cannot be repeated harmlessly as the creation of a workspace can, so an interrupted case is
forfeited, as `a17d_workspace` already does. That makes one anchor step per activation change and one per case.

## The anchor

One operation, `advance(old, new)`, and one read. Candidates:

| anchor | restores with the ledger? | compare-and-swap | needs |
|---|---|---|---|
| (a) a file on the same machine | yes, unless kept apart by hand | by lock | nothing |
| (b) a branch in a remote git repository, one commit per head, pushed without force | no | yes: the server rejects a push that is not a fast-forward | a remote, credentials, network at each activation |
| (c) a monotonic counter or index in a TPM | no | the counter only counts; the head must be bound to it separately | hardware, a driver, a qualification of its own |

Recommendation: define the interface, deliver (a) with the stated limit in its name and receipt
(`NO_ROLLBACK_PROTECTION`), and (b) as the first real anchor. Activations are rare, so a network round trip is
acceptable. The heads are HMAC values and reveal nothing about the plan. For (b) the
server must refuse forced updates and deletion of the branch. Whoever can switch that off can also rewrite the
history. In 60 local races of two pushes from the same head there was exactly one winner each time, and a server
with `receive.denyNonFastForwards` and `receive.denyDeletes` refused a forced push and a deletion.

The order "store, then advance" is the known remedy for a crash between the two steps; the reverse order can lose the
state for good ([Memoir](https://www.andrew.cmu.edu/user/bparno/papers/memoir.pdf)). Its known weakness is that several
states can be stored under one counter value. That does not arise here, because the anchor holds the head of the
state itself and not a counter. It does arise for (c). [ROTE](https://discovery.ucl.ac.uk/10182345/1/sec17-matetic.pdf)
keeps the register on several machines instead of one, which is more than this project needs.

## Checked so far

`docs/models/activation_model.py` visits every reachable state of the protocol for small cases: clients
interleaved step by step, a crash before any step, earlier copies of the ledger directory restored at any time.

| case | states | result |
|---|---|---|
| proposal, two clients, two decisions, budget for one | 2 304 | no violation |
| proposal, one client, three decisions, budget for two | 127 712 | no violation |
| proposal, two clients, one decision, restored copies | 170 031 | no violation |
| no anchor, two clients | stops at the first violation | one decision granted twice, budget exceeded |
| no anchor, one client, restored copy | same | budget exceeded |
| one shared name for the prepared file | same | the anchored state is lost for good |
| workspace created before the entry | same | one decision granted twice |

So each of the anchor, the order and the file names is needed. A model of small cases is not a proof, and it says
nothing about the code that will be written. It covers activations; the entries for single cases (step 6) follow the
same three steps but were not modelled separately. It assumes that heads never collide, that a synced file stays, and
that the anchor behaves as specified.

## Failure cases the tests of the stage must cover

Crash before and after each of the three steps and during the creation of the workspace; two processes at once;
restored ledger with old head; restored workspace with old head; restored ledger and restored local anchor (must be reported as not covered);
anchor unreachable before and after the swap; the same decision under another destination; a decision whose
source moved on; limits reached exactly and exceeded by one; a partial workspace; a ledger of another project.

## Consequences

- The clients must cooperate, as in A17d: whoever holds the workspace key and calls `a17d_workspace` directly
  goes around the ledger. The design protects against accidents, crashes, parallel clients and restored copies, not
  against the holder of the keys.
- A lost anchor stops the project. That is intended; the way out is a new contract, visibly a new one.
- Existing workspaces and decisions stay valid as records. They were never single-use and do not become so.
- `initialize` of A17g stays as it is (frozen). Code that wants single use must call the new function; the old
  one still allows forks, and the receipt of the new stage has to say so.

## Open questions for the owner

1. Which anchor: only (a), or (a) and (b)?
2. Are the limits fixed for ever, or may the owner raise them by a separate, recorded act?
3. Should the search of A17g2h be offered in the same stage (roadmap, item 4)?
