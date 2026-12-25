# A17g3 audit and falsification notes

## Claims under test

1. "The server rejects a push that is not a fast-forward, so a branch is a compare-and-swap" (first version of ADR-006).
   **Falsified.** With the branch at A and B on top of it, a client that expected B pushed C (parent B): accepted.
   A fast-forward is accepted from any ancestor.
2. "`--force-with-lease` with the exact commit is enough." **Falsified.** A second client that pushes the identical
   commit with a lease that is now wrong gets `= [up to date]` and exit code 0. Two clients would both believe they won.
3. "`git update-ref --stdin` does the comparison on the server" (proposal in a review). **Falsified** for a remote: the
   command works on a local repository only (exit code 128 for a URL).
4. "After a lost answer the own head in the anchor proves nothing" (ADR-006, first reading). True for heads that two clients
   can share. With a random key per attempt it is a proof: 938 502 states of the model, restored copies included, without
   a violation; without the key the model finds a case that begins twice. (Run for the first version, commit `5af873d`; the model
   has not changed since. In it an answer is right or missing, never wrong, so it says nothing about claim 6.)
5. "A confirmed start must never come back out of the ledger as a permission" (review R2). **Confirmed** and built that way.
6. "If git reports that the push was refused, this attempt has lost" (first version of this stage). **Falsified**, see "Second look".
7. "Whoever only reads a workspace does no harm" (never written down, but assumed). **Falsified**, see "Second look".
8. "A server that refuses force and deletion keeps the anchor from going back" (ADR-006 and README until commit `9eca41b`).
   **Falsified**, see "Third look".

## Faults at every step of the real code

Only the work of a case is replaced, by a counter. A step is the moment before or after `publish_new`, `atomic`,
`advance`, `init`, `reserve`, `perform` and the work itself. A run with one activation of two cases has 64 steps, one with two
activations and three cases 102. After each fault an ordinary client continues. Checked: no case begins twice; each
start stands in the anchored ledger under an `ACTIVE` activation; the charges are those of the plans; the client reaches
an end or an explicit refusal.

| fault | runs | outcome |
|---|---|---|
| the client stops at a step | 102 | 0 violations |
| and again at every step of the recovery | every pair, one activation with one case | 0 violations |
| an earlier ledger comes back after a later step | 661 | 0 violations; 499 `PROJECT_STALE`, 160 went on to the end, 2 before the creation |
| an earlier workspace comes back | 661 | 0 violations; 638 went on to the end, 21 without a workspace file, 2 before the creation |
| both come back | 661 | 0 violations; as for the ledger |
| both and the local anchor come back | stops at the first | **a case begins twice.** This is the stated limit of the local file |
| a second client does everything at one step of the first, without the project lock | every step, two sets of decisions | 0 violations |
| the answer of the anchor is lost: moved or not, readable or not, arriving late | 6 combinations for a case, 4 for an activation | 0 violations |

Four real processes, all trying everything at once with all locks in place: every case began at most once in five rounds.

The git anchor is tested over `file://` and over HTTP against git's own `http-backend`, where the connection is also cut
before and after the push, for good or once. A run from the command line with the git anchor and real cases replaces nothing.

## Second look, before the merge

An attack on the finished stage (commit `5af873d`) found four things that its tests had not. All are corrected.

- **A lost answer could end the project for good.** Over a connection that is kept open between requests (HTTP/1.1) curl
  sends a request again by itself when the connection closes without an answer. So git pushed twice, the first push arrived, the
  second one was refused, and git reported `[remote rejected]`. The client took that for the success of somebody else and
  deleted the state it had prepared, which was the anchored one: `PROJECT_STALE` for every later call, one lost answer enough.
  No case began twice. The tests did not see it because their server spoke HTTP/1.0, where the connection is never used again,
  and `test_verdict_table` had fixed the wrong answer as the right one. Now a refusal is only a reason to look at the history of
  the branch: the own commit in it is a win, also below the commits of others; a history that went on from the expected
  predecessor without it is a loss; everything else is no answer, and the prepared state stays. The test server speaks
  HTTP/1.1. It loses single answers at the creation, both steps of an activation and the start of cases.
- **A reader could cost a case.** `inspect` and `decide` lock a workspace. `run_case` recorded the start and only then asked for
  the lock. With a reader in an endless loop 10 and 11 of 12 starts were spent without work, now none: it asks before, and waits
  afterwards. The first correction let `forfeit_case` wait as well. That was wrong. The lock may belong to the client that works on
  the case, and the call would have waited for the end of the case that it is to close; `test_second_client_at_every_step` did
  not end.
- **After an interruption the head needed for `forfeit-case` could not be had**, except by copying it out of the workspace, which
  is what the head is there to check. `latest-head` derives the step from the last known head instead.
- **A destination inside another workspace was accepted** and took the place of its next case. It is refused now, and so are a
  project and a local anchor there, as far as the folders above show a `workspace.json` or `project.json`.

One test drew its list of variables from the class it tests, so that a name removed there was removed from the test as well. The
list is written out now. Compared with `git rev-parse --local-env-vars`, five names were missing in the class; with all of them
set, the old code stopped with an error (nothing worse was seen).

46 faults were put into the corrected places, one at a time: guards removed, conditions reversed, limits moved by one, each name of
the list left out. Each makes the test that was written for it fail by an assertion (one of them three different tests; another
gave no clear result in the first run and was repeated). The numbers of the table above were counted again for the corrected version and are the same.

## Third look, before the merge

A second attack, on commit `9eca41b`, by a reviewer who had not built the stage. By its report no case began twice through 222 faults
on the network, 1912 pairs of crashes and 1359 killed processes. It found the following all the same.

- **The anchor could be set back without force and without a key.** An ordinary commit with an old head on top is a fast-forward.
  Every server setting that the README asks for lets it pass. The client looked at the tip only, so a ledger and a workspace restored
  from that time counted again, and a case began twice. Now the client reads the whole history: one line of commits, each with a
  valid head, none twice. Such a push ends the project instead of reviving a copy. Until now the right head put on top by hand
  repaired a mistaken push. That is no longer possible, on purpose: it cannot be told from the attack.
- **The scratch repository followed the default object format of git.** With `GIT_DEFAULT_HASH=sha256` an existing project
  answered `ANCHOR_UNREACHABLE`, and git plans to make SHA-256 its default. The format is now named.
- A branch whose full name ends with the full name of the anchor was read in its place, because git compares the ends of names. Now
  this is refused by name.
- `run_case` recorded a start although it had been told to stop before, and reported a stop while waiting as `CHECKPOINT_BUSY`, which
  means that nothing was spent. A destination without hard links spent the decision. A folder without its file ended `settle` with
  an error of the system. An accepted activation could miss one byte of room when the sequence number got another digit. All
  are corrected.
- Several sentences of the README promised more than the code does. They are corrected as well.

The new tests were run on the old code first and failed there. Then 16 faults were put into the new places, one at a time; each
makes its test fail by an assertion.

## Fourth look, late results and the account

A review of `ae13c75` and a patch by another reviewer were the input. Each finding was tried on the code before it was changed.

- **A late result replaced a newer one.** Reproduced: client A works on case 1; an older copy of the workspace comes back; case 1 is
  forfeited there and client B completes case 2; then A ends. A's folder lock belongs to the folder that is gone, so A wrote its state
  over that of B and reported `COMPLETE`; the head that B had been given was invalid. No case began twice, but a finished result
  was lost from the record. So far this was only described in the README. Now `perform` checks before it writes
  that the lock file is still the one it holds and that the reservation is still the last state, otherwise
  `WORKSPACE_REPLACED` and nothing is written. This is the fence known from distributed locks: the place that is written to refuses the
  late writer, because the lock cannot.
- `perform` repeats the few lines of the delivered `a17d_workspace.perform`, which may not be changed. A test compares the bytes that the
  two write, and the arguments they pass on.
- **An anchor step to the same head** was accepted by both anchors, and `GitAnchor` then found the repetition in its own branch: the
  project was at its end through its own call. The commands never do this, a caller of the module could. Both
  refuse it before anything is written (`ANCHOR_REPEATS_A_HEAD`).
- **"At most once" says nothing about "done".** `latest-head` now returns the `account`, which separates booked, seen, complete and
  verified. A parallel proposal of another reviewer (`case-status`) had the same aim and checked the report of each complete case
  again; that check was taken over. It refuses the whole call if one report is missing. Here the row says `evidence: false`,
  because the call is needed most when something is lost.
- Processes ended with `os._exit` at each step of an activation and of a case: no case begins twice, and the way out in the README
  leads to an end each time.

18 faults were put into the new places, one at a time. 17 were caught at first. The one that was left, a `stop` event that is not passed on, showed a
gap in the test; with the gap closed it is caught too. Both controls gave the expected result (CG-M78).

Reading the whole history of the branch each time costs little: 0.02 s, 0.04 s and 0.08 s for 100, 1000 and 3300 commits, an advance
0.04 s, 0.06 s and 0.13 s (local repository; over a network not measured).

## Fifth look, two limits that need not be there

Two entries under "Limits" described what the stage could not do. Both could be done.

- **The short moment before the write.** The fence of the fourth look compared, then wrote to the *path*. A folder exchanged between
  the two was overwritten, and the call reported `COMPLETE`. A check before a write never closes such a gap; the place that is
  written to has to be fixed first. Now `run-case` opens the folder at the start, takes the lock through it and writes through it
  (`/proc/self/fd/N/workspace.json`). Whatever stands at the path later is another folder and is not touched, and after the write the path is
  compared once more before anything is reported. Tried with three exchanges at the last step before the write: an older copy,
  a copy whose files are hard links to the same files, and no folder at all. The old code reported `COMPLETE` for a wrong folder.
  What is left is in the README: both files replaced inside the folder itself, and a second writer in the same moment.
- **A server with SHA-256 objects.** The third look had named the format of the scratch repository, SHA-1, because git plans to change its
  default. That kept existing projects alive and shut out new servers. Now the length of the names tells the format, and for a
  server without the branch another branch, or a clone of the empty repository, tells it. 30 tests run with both
  formats, most of them over files. (Corrected: this sentence said that all tests against a git server do; over HTTP it is one of 34.)

22 faults were put into the new places, one at a time, with a control run. 21 were caught at first. The one that was left cost only
a needless clone; a test counts the clones now, and all 22 are caught. (By `unittest`. The program that runs the suite in CI would have
missed that last one, see below.)

## Sixth look, by a second reviewer

The reviewer attacked the changes of the fifth look in a copy of the repository. The findings were reproduced before anything was changed.

- **Only one of the writes was held.** `perform` wrote into the open folder; the reservation before it and `forfeit-case` still wrote to the path.
  An exchange between their read and their write replaced the state of somebody else, and the head this client had was no longer valid.
- **`COMPLETE` without the case.** The folder is exchanged before the work and put back after the report was checked. Both ends look right, but the
  work is in the other folder. `run-case` reported `COMPLETE` for a workspace that did not have it.
- **An error without a name.** A folder that is deleted or moved away after the start was booked ended in `FileNotFoundError`.
- **The runner of the suite lost failures.** An assertion that fails inside `subTest` left no record: the test was missing from the
  report instead of being red. The number of reported tests was compared with the number of loaded ones for six commits (497, 930, 950, 971,
  1004, 1004 tests): equal each time, so no earlier result is affected. Now a test without an outcome is an error.

One rule instead of three repairs: there is one place that reads, writes and looks (`Held`), and every change goes through it. The report that was checked
also has to be in the held folder. The tests no longer pick the moment by hand: the folder is exchanged at every step of a call and comes back at every later
step, or never, with and without somebody who goes on in the other one, 1834 courses in all; or it goes away at every step. In none is the state
of another client changed, and nothing is reported that the path does not hold.

17 faults were put into the new code, with a control run. 14 are caught. Three change no result: the state read by the path instead of the open folder
(the head fixes its content), the way in without `O_NOFOLLOW` (the look after it refuses the link), the folder of the case looked for by the path.

## Mutation sweep

Repeated on 2026-12-25 for the corrected version (`9eca41b`): 111 variants, 56 of them with one guard removed and 55 with a
fault put in by hand, among these the new places (a refusal taken for a loss, a history that is not looked at or not to its
end, no waiting for readers, a wrong step in `latest-head`). **110 were caught.** The one that survives is the same as below. The
unchanged modules passed and visibly broken ones failed in the same run. The script is not in the repository.

The rest of this section is about the first version (`5af873d`).

88 variants of the three modules: every guard removed once (`need(...)`), and 34 faults put in by hand, such as no attempt key, the
anchor before the file, work before the ledger, a fixed file name. **87 were caught, 1 survives**: git's
`push.negotiate` left on. It changes speed and warnings, not results.

The sweep changed the stage:

- Its first run reported survivors only. That was no result: Python follows a symbolic link to the script and had loaded the
  unchanged modules. Since then the sweep starts with two controls, unchanged and broken code (CG-M78).
- The push without a lease survived. git had refused for another reason, because the client's copy of the history is
  shallow. The test now switches that off on the server, so that only the lease can refuse.
- Two rules were written twice (the limit, the missing project). One copy of each was removed.
- Thirteen guards had no direct test. They have one now.

## Errors made and corrected while building the stage

- An access token given as the *user name* of a URL was accepted; only passwords were refused. Now both are, for `https`.
- The message of the anchor commit was read with `git log`, whose output depends on the user's configuration. Now
  `cat-file`.
- The first version of the restore test left out copies taken while a workspace directory is still empty.

## What this does not show

- A model of small cases and faults at chosen steps are not a proof. No fault was put inside a system call, and no
  power was cut.
- No hosted git service was tried. Whether the server keeps its history is a setting that the code cannot see.
- The interleaving test runs a second client from start to end at one step; it does not alternate the two step by step. The
  model does that.
- The holder of a workspace key can go around the ledger.

## Attribution

The order "store, then advance" is that of Memoir (Parno and others 2011); the rule is quoted in ADR-006. The objection
that a confirmed start must not become a permission again, and the demand for an exact predecessor, come from the review
round R2 of this project. The exact lease is a documented function of git.
