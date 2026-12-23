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
   a violation; without the key the model finds a case that begins twice.
5. "A confirmed start must never come back out of the ledger as a permission" (review R2). **Confirmed** and built that way.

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
before and after the push. A run from the command line with the git anchor and real cases replaces nothing.

## Mutation sweep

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
