# A17g3b: the project ledger of A17g3, corrected

Status: additive (docs/ADR-002), RELEASE HOLD. Implements `docs/ADR-006`. No delivered file, verifier,
schema or ledger rule changed. The gates of `A17g_RELEASE_GATES.json` keep their state; what this stage
adds is in `A17g3b_RELEASE_GATES.json`.

**This stage takes the place of A17g3. Do not use A17g3 for a project.** A17g3 was merged on 2026-12-25 while its corrections were still
open in another pull request (13). By ADR-002 a merged stage is not edited, so they are a stage of their own (ADR-003, class M). `test_a17g3b_erratum.py` shows the defects
with the frozen code:

| in A17g3 | here |
|---|---|
| **a case begins twice** if anybody with the right to push puts an old head on top of the branch and a copy from that time comes back | `ANCHOR_REPEATS_A_HEAD`, no case begins |
| a late result replaces what another client did in the workspace in the meantime, and is reported as complete | `WORKSPACE_REPLACED`, nothing is changed |
| a start is spent although the caller had said stop before | `STOPPED_BEFORE_START`, nothing is spent |
| a destination without hard links spends the decision | `DESTINATION_WITHOUT_LINKS`, nothing is spent |
| where git makes new repositories with SHA-256, or the server uses it: `ANCHOR_UNREACHABLE` | both formats work |

The two stages do not read each other's projects or branches. A project of A17g3 cannot be continued here; it needs a new project and a new
branch. None is known: the stage was connected to nothing.

## In short

Until now a decision of A17g could become any number of workspaces, each with the full budget, and a restored
copy of a workspace ran its cases again. A project ledger now sits above the workspaces:

- a decision becomes a workspace **at most once**, whatever the destination;
- all activations together stay within **limits fixed at creation**; charges are never returned;
- at most one start per case is the design target. The candidate is on HOLD pending independent verification.
  Git recovery requires the complete authenticated history, including the state at sequence zero.

The condition: an **anchor** that only moves forward and is not restored together with the ledger, and clients that use
this module. Whoever holds the workspace key can still call `a17d_workspace` or `a17g_adaptive.initialize`
directly; the old way still forks. Every status report says so.

## Files

| file | content |
|---|---|
| `a17g3b_anchor.py` | the anchor: `LocalAnchor` (a file), `GitAnchor` (a branch on another machine) |
| `a17g3b_project.py` | the project ledger and its operations |
| `a17g3b_cli.py` | command line |
| `test_a17g3b_anchor.py`, `test_a17g3b.py` | tests, among them faults at every step of the real code |
| `test_a17g3b_erratum.py` | the defects of A17g3, shown with its frozen code |

## Use

```sh
P="python -B a17g3b_cli.py"; A="--key project.key --anchor-git ssh://git@example.org/anchors.git --anchor-branch project-1"
$P create   project $A --limits limits.json          # {"probes":..,"cpu_s":..,"wall_s":..,"arithmetic_calls":..}
$P activate project $A --decision d.json --decision-pin DIGEST --source ws1 --source-key ws1.key --source-head HEAD --dest ws2 --dest-key ws2.key
$P run-case project $A --decision-pin DIGEST --dest-key ws2.key --dest-head HEAD    # the next case; returns the new head: keep it
$P latest-head project $A --decision-pin DIGEST --dest-key ws2.key --dest-head LAST # the head now, after a call that returned none
$P status   project $A
```

After an interruption `status` shows what is open. It also publishes a state that was anchored but not yet published.

| `status` shows | next |
|---|---|
| activation `INTENT` | `settle` finishes the same activation. `DESTINATION_INCOMPLETE`: the client stopped between the folder and its file; remove the empty folder, then `settle`. If something else is at the destination: `forfeit`, the charge stays |
| a case `started` whose call returned no head | `latest-head` with the last head you have, see below. If it shows the case as `RESERVED`, or fewer cases than `started`: `forfeit-case`, the case is not run again. Otherwise the case is closed: go on with `run-case` |
| `PROJECT_STALE` | the ledger is an earlier copy. Find the current one; nothing repairs it |
| `ANCHOR_WENT_BACK`, `NOTHING_ANCHORED` | the anchor was reset, or `create` was interrupted before it moved the anchor. The project stays stopped; the way out is a new project |
| `WORKSPACE_REPLACED` | from `run-case`: while the case was worked on, the workspace was exchanged for another copy or went on without this client. The state of the workspace that is there now was not changed (a folder with work of the lost case may have come into it), the start is spent. Look at the workspace that is there now with `latest-head`, then go on as for a call without a head |
| `EXTERNAL_PROJECT`, `EXTERNAL_DESTINATION` | a folder above holds a `project.json` or `workspace.json`, perhaps of another program. Use a folder of its own for the project |
| `ANCHOR_REPEATS_A_HEAD`, `ANCHOR_CONTENT` | somebody else pushed to the branch. It stays unusable, also after another push; the way out is a new project with a new branch |
| `ANCHOR_BRANCH_AMBIGUOUS` | the full name of another branch ends with the full name of this one. Rename the other |
| `ANCHOR_REFUSED_BY_SERVER` | the server did not take the push, and nothing began. Look at the rules of the branch and the rights of the account |
| `ANCHOR_ANSWER_LOST`, `ANCHOR_UNREACHABLE` | nothing began. Call `status` again when the anchor can be reached |

Stop a client that may still be working before you use `forfeit-case`: its work would be lost. If an older workspace came
back in the meantime, that client ends with `WORKSPACE_REPLACED` and does not touch what was done since.

**Booked is not worked, and worked is not complete.** The limits count starts. `latest-head` also returns an `account` with one row for each
case: `booked` (the start is in the ledger), `work_seen` (there is a folder with work, or the case is complete) and `outcome` (`NOT_STARTED`,
`NOT_RECORDED`, `RESERVED`, `COMPLETE`, `FAILED`, `ABANDONED`). For a complete case `evidence` says whether its report is still there and
matches the record; it is checked again each time, and `false` refuses nothing. The totals are `booked`, `work_seen`, `complete`, `verified`. `work_seen: false` is no proof that nobody worked: the workspace may be
a copy from before the work. A case that was lost is not run again under this decision. Its result can be asked for by a new decision, which is charged
again.

**The head after an interruption.** `--dest-head` says which state of the workspace you mean; that is how an earlier copy
is noticed. So keep the last head you were given, and do not copy one from `workspace.json`: a restored copy would then vouch for
itself. `workspace_head` in `status` is the *first* head, for a workspace without a case. An interrupted call has moved the
workspace on without telling you. `latest-head` takes the last head you have and returns the present one, but only if the
workspace is still there or at most one case further; this follows from the MACs, not from the file alone. A copy from before the
head you give is refused (`WORKSPACE_PIN`). If you want to go on with a restored copy, you decide that, by giving the head that belongs to it.

`CHECKPOINT_BUSY`: somebody else works on the project or reads the workspace (`inspect`, `decide`). Nothing was spent, call again. If
a reader comes after the start is recorded, `run-case` waits until it is gone. Code that calls `run_case` with a `stop` event gets
`STOPPED_BEFORE_START` (nothing was spent) or, while waiting, `STOPPED_AFTER_START` (the start is spent: `forfeit-case`). `PROJECT_MOVED_ON`: another client was faster, call again.

## The anchor

| | `--anchor-file` | `--anchor-git` |
|---|---|---|
| parallel clients, crashes, lost answers | covered | covered |
| ledger or workspace restored from a copy | covered, unless the anchor file is restored too | covered |
| everything on the machine restored | **not covered** (`NO_ROLLBACK_PROTECTION`) | covered, as far as the server keeps its history |
| needs | a path outside the project | a repository, git, credentials, several connections per step |

The server must refuse forced updates and the deletion of the branch, for everybody:
`receive.denyNonFastForwards` and `receive.denyDeletes` on a plain repository, a ruleset without bypass on a hosted
one. The code cannot check this. **Only project clients may write.** Unique heads alone cannot establish continuity.
Before using a Git snapshot the reader checks every prepared state in order, including the tip when it agrees
with the cache. Missing history, a wrong predecessor or sequence, or a change in project, anchor or limits
stops recovery. Each adjacent pair must either append one intent or case without changing its prefix,
or resolve exactly one intent as active or forfeited without changing any other field of the entries.
The complete history is still required. Preserve all confirmed state files. Do not reconstruct missing history from the cache.
The branch holds HMAC values only, no
plan and no name. Credentials come from git's own configuration; a URL with a user name and password, a query or a fragment is
refused. A token inside the path is not recognized: do not put one there. git's error text is not shown; `git ls-remote URL` shows it.

## Rules and why

- **Order**: write the next state under its own head, advance the anchor, publish. The change has happened when the
  anchor moved.
- **Exact predecessor**: a plain push also succeeds from any earlier ancestor. The push therefore names the exact
  commit it replaces.
- **Unique attempts**: each change carries a random key. Two clients that start the same case have different heads, so
  a client whose answer was lost knows that it won when it finds its own head in the anchor. If it cannot read the anchor
  either, the case counts as interrupted.
- **A refusal is not a loss**: git repeats a push over a connection that broke, and the second one is refused because the
  first one arrived. After a refusal the client therefore reads the history of the branch. Its own commit is in there: it has won.
  The history went on without it: it has lost. Anything else: no answer. A prepared state is deleted only after a proven loss.
- **Permission lives in the call**: a start that is found in the ledger is never a reason to begin work.

## Limits

- The unit of single use is the decision **digest**. The same plan under another budget is another decision and can be
  activated as well. It is charged again, so the limits hold.
- Limits cannot be raised. More work needs a new project with a new anchor.
- A case is interrupted for good if the client stops between its start and its end, even before any work was done.
- The ledger holds starts, not results. After a restored workspace it cannot say which copy is right.
- A project, a new workspace or an anchor file inside another workspace or project is refused. Those are recognized by a file named
  `workspace.json` or `project.json` in a folder above. A folder that lost this file, or another kind of record, is not noticed.
- `states/` keeps every state that was anchored, and those without an answer. A project holds at most 512 KiB of entries (`PROJECT_FULL`); room for
  the cases of accepted activations is reserved.
- The server may use SHA-1 or SHA-256 for its objects; the client follows it. For an **empty** SHA-256 repository the local git
  must take the format over when it clones an empty repository (tried with 2.43 and later). The format of a project never changes.
- The destination needs hard links; that is tried before the decision is spent. Two destinations that differ only in case are not
  recognized as one folder where the file system does not distinguish them.
- Prepared files alone prove no acceptance. Uncertain attempts must be retained until their outcome is known.
  A history check reads all retained snapshots and can cost quadratic work in the number of entries.
  The code profile changes with this revision. Older projects require separate migration review.
- Every state of the workspace that `run-case` and `forfeit-case` write goes into the folder that was opened at the start, not to its path. A folder
  that is put in its place at any moment keeps its state, and the call ends with `WORKSPACE_REPLACED`. What is left:
  - Somebody replaces `workspace.json` *and* the lock file inside the same folder, and a client that takes the new lock writes in the short
    moment between the last look and the write. Files offer no write that depends on the state; the next head shows it.
  - The work itself goes through the path, because its records name it. A folder that comes in its place can get the folder of the case, with work in
    it. Its state does not change, and `forfeit-case` closes that case there.
  - An exchange after the last look is after the call.
- Holding the folder uses `/proc/self/fd`, so both actions need Linux with `/proc`. Without it a case is refused before anything is booked.
- A changed module file stops an existing project (`PROJECT_PROFILE`), as with A17d workspaces.
- The search of A17g2h is not offered here. Not tried: a hosted git service, Windows, a power failure.
