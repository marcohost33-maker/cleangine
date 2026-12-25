# A17g3b audit and falsification notes

This stage is A17g3 with corrections. What was tried on the common part, claims 1 to 7, the table of faults and the mutation sweep, is in
`A17g3_AUDIT.md` and is not told again here; its tests are here again, for the new modules. The looks are counted on from there.

## Why a stage of its own

The corrections were written while A17g3 was under review, in a pull request of their own. A17g3 was then merged in the state of `d69805a`, before them. From the merge on its
files are frozen (ADR-002, item 5), also where they are wrong. `check_manifest.py` would not have noticed an edit that changes files, manifest and pin
together: it compares the tree with itself and has no history.

By ADR-003 the defects are of class M: they are in decisions, not in printed values. The remedy is this stage; A17g3 stays as it is
and is marked as superseded. No stored measurement depends on it, so there is nothing to run again. The erratum is `test_a17g3b_erratum.py`: each
course runs with the frozen modules, which must show the defect, and with the new ones.

A claim of `A17g3_AUDIT.md` and `A17g3_README.md` that is wrong:

8. "A server that refuses force and deletion keeps the anchor from going back." **Falsified**, see "Third look".

## Third look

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

## Sixth look, by a reviewer who had not built it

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

## After the move into a stage of its own

Modules, schemas, the domain of the HMAC and the line in the branch have new names; the code is otherwise that of the sixth look. The tests of both
stages run in the suite. The faults of the sixth look were put in once more under the new names, with the same result.

## What this does not show

- Everything that `A17g3_AUDIT.md` names under this heading, except that the interference is now tried at every step and not only between
  whole calls.
- The corrections were found by looking, in four rounds, and each round found something. That is no reason to expect that a fifth would not.
