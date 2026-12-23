# A17g3: single-use activation and a project-wide resource contract

Status: additive (docs/ADR-002), RELEASE HOLD. Implements `docs/ADR-006`. No delivered file, verifier,
schema or ledger rule changed. The gates of `A17g_RELEASE_GATES.json` keep their state; what this stage
adds is in `A17g3_RELEASE_GATES.json`.

## In short

Until now a decision of A17g could become any number of workspaces, each with the full budget, and a restored
copy of a workspace ran its cases again. A project ledger now sits above the workspaces:

- a decision becomes a workspace **at most once**, whatever the destination;
- all activations together stay within **limits fixed at creation**; charges are never returned;
- each case **begins at most once**, also after a crash, a lost answer or a restored copy.

The condition: an **anchor** that only moves forward and is not restored together with the ledger, and clients that use
this module. Whoever holds the workspace key can still call `a17d_workspace` or `a17g_adaptive.initialize`
directly; the old way still forks. Every status report says so.

## Files

| file | content |
|---|---|
| `a17g3_anchor.py` | the anchor: `LocalAnchor` (a file), `GitAnchor` (a branch on another machine) |
| `a17g3_project.py` | the project ledger and its operations |
| `a17g3_cli.py` | command line |
| `test_a17g3_anchor.py`, `test_a17g3.py` | tests, among them faults at every step of the real code |

## Use

```sh
P="python -B a17g3_cli.py"; A="--key project.key --anchor-git ssh://git@example.org/anchors.git --anchor-branch project-1"
$P create   project $A --limits limits.json          # {"probes":..,"cpu_s":..,"wall_s":..,"arithmetic_calls":..}
$P activate project $A --decision d.json --decision-pin DIGEST --source ws1 --source-key ws1.key --source-head HEAD --dest ws2 --dest-key ws2.key
$P run-case project $A --decision-pin DIGEST --dest-key ws2.key --dest-head HEAD    # the next case; returns the new head
$P status   project $A
```

After an interruption `status` shows what is open. It also publishes a state that was anchored but not yet published.

| `status` shows | next |
|---|---|
| activation `INTENT` | `settle` finishes the same activation. If something else is at the destination: `forfeit`, the charge stays |
| more cases `started` than the workspace records, or a case left `RESERVED` | `forfeit-case`; the case is not run again |
| `PROJECT_STALE` | the ledger is an earlier copy. Find the current one; nothing repairs it |
| `ANCHOR_WENT_BACK`, `NOTHING_ANCHORED` | the anchor was reset. The project stays stopped; the way out is a new project |
| `ANCHOR_ANSWER_LOST`, `ANCHOR_UNREACHABLE` | nothing began. Call `status` again when the anchor can be reached |

Stop a client that may still be working before you use `forfeit-case`: its result would be refused.

## The anchor

| | `--anchor-file` | `--anchor-git` |
|---|---|---|
| parallel clients, crashes, lost answers | covered | covered |
| ledger or workspace restored from a copy | covered, unless the anchor file is restored too | covered |
| everything on the machine restored | **not covered** (`NO_ROLLBACK_PROTECTION`) | covered, as far as the server keeps its history |
| needs | a path outside the project | a repository, git, credentials, one round trip per step |

The server must refuse forced updates and the deletion of the branch, for everybody:
`receive.denyNonFastForwards` and `receive.denyDeletes` on a plain repository, a ruleset without bypass on a hosted
one. The code cannot check this. The branch holds HMAC values only, no plan and no name. Credentials come from git's own
configuration; a URL with a password or a token is refused. git's error text is not shown; `git ls-remote URL` shows it.

## Rules and why

- **Order**: write the next state under its own head, advance the anchor, publish. The change has happened when the
  anchor moved.
- **Exact predecessor**: a plain push also succeeds from any earlier ancestor. The push therefore names the exact
  commit it replaces.
- **Unique attempts**: each change carries a random key. Two clients that start the same case have different heads, so
  a client whose answer was lost knows that it won when it finds its own head in the anchor. If it cannot read the anchor
  either, the case counts as interrupted.
- **Permission lives in the call**: a start that is found in the ledger is never a reason to begin work.

## Limits

- The unit of single use is the decision **digest**. The same plan under another budget is another decision and can be
  activated as well. It is charged again, so the limits hold.
- Limits cannot be raised. More work needs a new project with a new anchor.
- A case is interrupted for good if the client stops between its start and its end, even before any work was done.
- The ledger holds starts, not results. After a restored workspace it cannot say which copy is right.
- `states/` keeps every state. Nothing is deleted. A project holds at most 512 KiB of entries (`PROJECT_FULL`); room for
  the cases of accepted activations is reserved.
- A changed module file stops an existing project (`PROJECT_PROFILE`), as with A17d workspaces.
- The search of A17g2h is not offered here. Not tried: a hosted git service, Windows, a power failure.
