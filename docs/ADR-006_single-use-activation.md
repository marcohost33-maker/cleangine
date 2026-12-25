# ADR-006: Single-use activation and a project-wide resource contract (A17g3)

Status: **accepted by the owner** (2026-12-25), see "Decision" at the end; a fourth question, asked later, is open there. Implemented by stage A17g3b
(`engine/A17g3b_README.md`), additive and connected to nothing. Stage A17g3 is its first version, without items 8 and 9 below; it was merged on
2026-12-25 before these corrections, does not keep the promise of a single start, and is superseded. The first version (2026-12-23) was a design only; where
building it showed that the text was wrong or left something open, see "Changes made while building".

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

So each of the anchor, the order and the file names is needed.

`docs/models/case_model.py` does the same for step 6, the start of each case as an entry of the ledger. Here earlier
copies of the ledger directory, of a workspace, or of both are restored at any time, and the answer of the anchor may
be lost. Checked: no case begins twice; none begins unless its activation is `ACTIVE`; no charge or start leaves the
anchored history; and from every reachable state ordinary steps lead to an end (every activation final, every case
done or forfeited) or, after a restore, to an explicit refusal. In every proposal row a complete run is reachable.

| case | states | result |
|---|---|---|
| proposal, two clients, one case, restored copies | 44 219 | no violation |
| proposal, one client, two cases, restored copies | 76 341 | no violation |
| proposal, two clients, two cases, activation done, restored copies | 5 879 | no violation |
| proposal, one client, two workspaces, activation done, restored copies | 45 152 | no violation |
| proposal, three clients, two cases | 9 497 | no violation |
| work before the anchor step | stops at the first violation | one case begun twice |
| start recorded in the workspace only, restored copy | same | one case begun twice |
| interrupted case run again | same | one case begun twice |
| no anchor, restored copy | same | one case begun twice |
| cases may start before `ACTIVE` | same | a case begun without an active activation |
| forfeited case refunded | same | a charge leaves the anchored history |
| existing prepared file refused | all 106 | after one crash no step is possible any more |
| after a lost answer, the own head in the anchor counts as won, two clients | stops at the first violation | one case begun twice |

The result for the proposal depends on two readings that the text above does not spell out:

- **A lost answer is an interruption.** Two clients that start the same case prepare the same state and so the same head.
  A client without an answer that finds this head in the anchor cannot tell who won; it must not begin work. (In the
  model, resuming is safe with one client, or if the entry also names the client.)
- **"Create only" must accept an existing file with the same content.** After a crash between steps 1 and 2 the
  file is there, and the repeated change has the same head and the same name. The model of the activations assumes this too.

The ledger holds the start of a case, not its outcome. If an older workspace is restored after a case was done, that
case is forfeited in the restored copy while the other copy says done. It is not run again, but the ledger cannot say
which copy is right.

Models of small cases are not a proof, and they say nothing about the code that will be written. Two clients with two
workspaces were not completed for step 6 (more than 250 000 states). Both models assume that heads never collide, that
a synced file stays whole, and that the anchor behaves as specified.

## Changes made while building

1. **A push that is not forced is not a compare-and-swap.** The table above says that the server rejects a push that is
   not a fast-forward. True, but a fast-forward is accepted from *any* ancestor: a client that expects head B wins also when
   the branch stands at A, before B. Tried with git 2.43. The anchor therefore pushes with
   `--force-with-lease=<ref>:<commit>`, which names the exact predecessor.
2. **The lease is not enough either.** If two clients push the *same* commit, the second is told "up to date" with exit
   code 0, although its lease is wrong: two winners. So every commit is unique, and only the status of the ref in the
   porcelain output counts.
3. **Each attempt has a random key** in its state. Then no two attempts share a head, the two readings above are not
   needed any more, and a client that lost the answer may go on if it finds its own head in the anchor. If the anchor cannot
   be read either, the case stays an interruption. A head that is *not* there proves nothing: the push may still arrive.
4. **A push that arrives late** is harmless: either the anchor has moved on and refuses it, or it adds a start or a charge
   that nobody uses. The next client publishes that state; the case is then forfeited.
5. **The unit of single use is the digest of the decision**, not the plan. The same plan under another budget can be
   activated again; it is charged again.
6. **A refused push is not a lost one.** git repeats a push whose answer was lost on a connection that had been kept open.
   The first one arrived, so the second one is refused. The first version took this for the success of somebody else and deleted
   the state it had prepared, which was the anchored one: the project could not be used again. Now a refusal is followed by a
   look at the history of the branch. The own commit in it proves the win, also when others have moved on; a history that went on
   from the expected predecessor without it proves the loss; anything else is no answer. The model could not show this: there an
   answer is right or missing, never wrong.
7. **Readers.** `inspect` and `decide` lock a workspace while they read. The start of a case was recorded first and the lock asked for
   afterwards, so a reader could cost a case. Now the lock is asked for before the start is recorded, and after that the client waits.
8. **Forward in history is not forward in content.** The text above asks the server to refuse forced updates and deletion. Whoever may
   push can still put an ordinary commit with an *old* head on top, and a copy from that time matches the anchor again. So the client
   reads the whole history and refuses it unless it is one chain of valid heads, none twice. Such a push ends the project, for
   good; only the clients of the project should have the right to push. The models assume an anchor that only the clients move.

9. **The end of a case needs a check as well.** The text above guards the start. A client that works for long can end after an older
   workspace came back and others went on in it; its lock went away with the old folder. So the result is written only if the workspace is
   still the one the work began in (`WORKSPACE_REPLACED` otherwise), and it is written into the folder that was opened at the start, so a
   folder put in its place between the look and the write is not touched.

| case (`docs/models/case_model.py`, the entry names the attempt, a lost answer is resolved by reading) | states | result |
|---|---|---|
| two clients, one case, restored copies | 938 502 | no violation |
| three clients, two cases | 122 532 | no violation |
| two clients, two cases, activation done, restored copies | more than 1 500 000 | not completed |

The model has one key per client, the code one per attempt, and the model has no late push. Both are covered
by tests of the code only.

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

## Decision

The stage was built with the cautious answer to each open question. The owner accepted all three on 2026-12-25.

1. **Both anchors are offered**, (a) and (b). The caller names one; there is no default and no fallback. Recommended for
   real projects: (b), because (a) does not protect against restored copies.
2. **The limits are final.** An act that raises them could be added later; one that exists could not be taken away from old
   projects.
3. **The search of A17g2h is not part of this stage.** It needs a job profile of its own (roadmap, item 4).

**Still open, asked after that decision:**

4. Is a booked attempt what a decision grants, or a finished result? *Built: the attempt. A case that was interrupted is lost under its
   decision; the same work needs a new decision and is charged again. `latest-head` shows which cases are booked but not complete.*
   A reviewer recommends the same (round R6, 2026-12-25): the reservation binds the budget, a separate verified completion shows that the work was done,
   and without that evidence the case stays to be clarified.

The decision was recorded on top of version `9eca41b`, which is A17g3 as merged. What came later, in A17g3b (refusal of a step back into the own history, `WORKSPACE_REPLACED`, the held folder,
SHA-256 servers, the account of `latest-head`) changes none of the three answers and is described in the readme of the stage.
