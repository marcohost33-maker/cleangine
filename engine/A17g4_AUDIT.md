# A17g4 audit and falsification notes

## Claims under test

1. "The generator of a job can be exchanged without editing a frozen file and without weakening what the layers bind." **Confirmed**, by a directory that is
   derived from the delivered files. What a job, a store, an authority, a report and a workspace bind is the code that ran (`test_a_job_binds_the_planned_search`).
2. "The delivered layers do not depend on the search." **Confirmed** as far as their own tests reach. 449 delivered tests of the layers from the job (A15) to the
   project ledger (A17g3b) were run unchanged inside the profile: 433 pass. Of the other 16, six expect a certificate or an interval of the delivered search, three read stored reports of
   the delivered profile, which are refused by their name, and seven read archived jobs that are refused on every host but their own (`a17g4_layers.EXPECTED`).
3. "The planned search fits into a delivered job." **Falsified three times**, by round 1, by a review after round 2 and by random claims after round 3; after round 4 it fitted, but wasted its seconds on some claims. **Falsified a fourth time** by the random claims of
   round 5: one of 400 needs more CPU time in the independent verifier than the forecast says. On the 640 claims of the families in the rounds 2 to 5 it fitted.
4. "One epoch of 33 planned probes replaces several delivered epochs." **Not falsified** in any round: 8 of 8 families in the
   rounds 1, 2, 3 and 5, 7 of 8 in round 4. The registered consequence still withholds the recommendation, because of claim 3.
5. "The planned profile costs the same." True for the reservation, false for the consumption: the verifiers have more to check. See the README.

## Four corrections, and what each round could not see

**After round 1: a net for the calls.** `tournament-8-narrow` needs 2 083 620 metered calls for 33 probes. A job has 2 000 000 per role, the worker was stopped, and with it
everything that had been proved. A search with a limit of probes cannot know this: over all claims known then, a cell with n = 8 cost between a few calls and 352 136.

| remedy | why not, or why |
|---|---|
| a higher limit | the limits belong to the delivered layers; a new limit is a new contract for every project |
| fewer probes for n = 8 | loses width on every claim to save one |
| **stop before the calls run out and seal what is proven** | changes nothing while the calls suffice |

It is a program of its own, `a17g4_search.py`, because A17g2j is delivered. The reserve of 20 000 calls pays for the last plan and the seal (`test_reserve`).

**After round 2: plan and verifiers count too.** Round 2 falsified nothing. An independent review then built claims with entries of very different size, for instance a
stiff system with one rate of 10^5. There the shadow could not tell signs, asked exact arithmetic for each, and planning alone used up the calls of the job. No study could have
found this, because each scaled its matrices to a Gershgorin radius of at most 2 (`a17g2d_families.normalise`). The review also saw that a verifier can run out of calls where the
generator does not (1 945 735 of 2 000 000 for `delay_loop-8-coarse`). Since then the plan is inside the net, and `bill` bounds what the verifiers will need: a table of the dearest
proofs, measured for each n and method, always at least what they used on every stored certificate (`test_enough_for_every_stored_certificate`).

**After round 3: the range and the resolution of floating point, and the time.** Round 3 had four families as written and falsified nothing. Then the search ran against the delivered
one on random claims over all that the contract of a job admits: rationals of 48 characters, eps = 0, any domain. Of 470 valid ones it lost one that the delivered search finishes and was wider on 13.

| cause | example | correction |
|---|---|---|
| The coefficients of a vector grow like the 7th power of the entries. Their squares left the range of floating point, and Python raises an error for `**` where a product would give infinity | n = 8, entries of 10^25 | each vector is divided by a power of 2 and measured in units of the domain; should a number still leave the range, the nine points decide |
| A domain of 10^-7 beside entries of 10^5: rounding came before the subtraction, so all signs were noise, and 20 of 33 probes went to boxes that nothing could certify | `test_a_small_domain_beside_a_large_entry` | the claim is moved to the centre of its domain in integers, then rounded |
| The margin of a sign was a part of the largest entry. A small column beside a large one was always too close to call | entries over 12 decades | the margin belongs to the column: Cholesky errs in the entry (i, j) by a small multiple of the norms of the columns i and j (Demmel, LAPACK Working Note 14) |
| Exact signs cost metered calls, so they had a budget, and after it the plan hoped at random | 2006 ties, 3000 calls each | all points have a common denominator. Bareiss' elimination in integers takes 0.1 ms and no metered call |

The rows of round 3 held a fourth finding that no hypothesis asked for: `decades-8-few` had used 3.9985 of the 4 s of CPU time of its worker. A verdict per claim does not show how close it was. The
same claim takes 1.1 s now. The time of a claim varies by a factor of up to 1.7 on the host of the study, with its load. So the search now minds the time as well, its own and by a
forecast that of the verifiers. The forecast rests on one measurement: the CPU time for a call while the bank is made and in the independent verifier are the same up to noise (median of the ratio
0.98 over 40 claims with n = 8, extremes 0.61 and 1.62, where the host changed its pace in between).

A stop by time depends on the host. That was refused in the first version of this stage, because results should not depend on the machine. It is accepted now, only where the job would otherwise be lost,
which depends on the machine just as much.

| CPU seconds for each worker | state of round 3, jobs lost | now | intervals now against 4 s |
|---|---|---|---|
| 4 (delivered) | 0 of 56 | 0 of 56 | |
| 2 (a host half as fast) | 16 of 56 | 0 of 56 (after round 3: 2 of 56) | 9 % wider in the mean |

(Known claims, n = 8, frames `coarse` and `narrow`, through the workers of a job. An exploration, not a registered study.)

**After round 4: the seconds, spent well.** In round 4 one planned epoch was wider than three delivered ones on four claims, all `steep-5` (each row 1000 times the one before). The rows
showed 2.5 s of CPU time for only 100 000 calls, and 7 to 15 of 33 probes: the new net for the time had acted. The seconds went into `polish` of A17g2j, a descent in floating point that looks for
a constant vector. A17g2j had bounded it to 400 rounds, and one box can start twelve of them.

| question | measured on 523 known searches (2912 boxes offered) | consequence |
|---|---|---|
| How long is a descent that succeeds? | 453 of 939 found a vector, with at most 12 910 steps for a box; the others took up to 201 612 | all descents of one box share 20 000 steps |
| Could the search have known that there is no such vector? | CG-F92 excludes one by the matrix at any point of the box, and the plan asked only at the centre. The middles of the four sides exclude 305 of the 451 vain hopes and none of 2348 boxes that have a vector | the plan asks at five points |
| Would more points help? | eight more exclude another 38, and one interval of 523 gets narrower | not done |

With the bound alone these searches took 213 s of CPU time, with the four points as well 147 s; vain proofs fell from 501 to 165, 13 of 523 intervals got narrower and none wider. Two of the four `steep-5` claims are now
narrower than with three delivered epochs, two are equal.

**All 1200 known claims again with this version** (`A17g4_REVISIT_4.json`): 1160 certificates are the same, 33 intervals narrower, `tournament-8-narrow` completes, five claims fail as before because their numbers are too long, and
**one interval is wider**: `helmholtz-8-narrow`, 1 instead of 3/4. The search leaves out a proof if a verifier might then run out of time (`VERIFIER_LIMIT`), and it takes the speed of the host from its own first tenth of a second.
Four jobs ran side by side. Repeated alone, three times each, this version and the one of round 4 give 3/4; with eight side by side, four of eight runs of the version of round 4 and three of eight of this one gave a wider interval. So it is the
load and not the correction. Nothing was changed for it: a host that slows the search down slows the verifier down too, and the alternative is a lost job. The record was not made again.

## Round 1: why H2 fell

`tournament-8-coarse` failed in `delivered_long`. The ledger keeps only the word `Invalid`, so the study ran the job again by itself; it completed. By the registered rule a failure without a
named reason counts as a rejection. The rule was not softened. Afterwards the store, one layer higher, gave the reason: `AUDIT_WORKER_ERROR ... ARITHMETIC_OP_LIMIT`, in the audit after the third
epoch, which verifies the whole history at once. So the delivered profile was at its limit; no verifier rejected anything. The diagnosis now includes the audits
(`test_the_diagnosis_reaches_the_audits`).

**The rules are the same in all rounds, the diagnosis is not.** With the diagnosis of round 1, two delivered plans of round 2 (`lotkin-8-coarse` and `triangular-8-coarse`, three epochs) would have stayed without
a named reason, and H2 would be falsified there too. The change was made and registered before round 2.

## Round 4: why H2 fell again

`giant-8-few` failed in `delivered_long`, in the third epoch, and completed when `diagnose` repeated it. So there was no named reason, and by the registered rule that falsifies H2. The verdict stands, and by
the registered consequence round 4 gives no recommendation. What had happened is known only by its traces: `dwarf-8-shifted` was stopped in the same round by its CPU limit (exit status -9), one claim of the random study too.
Which worker of `giant-8-few` was stopped is not known. A limit of time is not reproducible, which CG-M96 had even named as its boundary. The diagnosis now also reads the CPU time of the
repeated job: if 1.7 times the time of its slowest worker reaches the limit, time counts as the reason. The factor is the largest one measured for one claim on this host. For a planned plan the
rule changes nothing in H1: a plan that does not complete falsifies it, whatever the reason.

A defect of the evaluation, without influence on a verdict: `total.ratio` adds widths of claims of every size, so in round 4 `giant` (10^30) decides it. `shares` gives every claim the same weight. The
hypotheses compare within families, where all claims have one size.

## Round 5: why R1 fell

`second-043-shifted8-44` (n = 8, entries that differ by 27 powers of ten) completes in the delivered profile, and the planned one lost its job. `diagnose` repeated it and named the reason this time: 3.96 of 4 s. Measured by itself: the search takes 1.8 s and confirms
its plan, the first verifier 0.6 s, the independent verifier 3.5 to 3.6 s for 974 409 calls. The search had expected 1.4 s for them. It takes the time for a call from its own setup, 1.4 us, and assumes that a call of the independent
verifier takes as long. That had been checked on 40 claims with n = 8, all with numbers of ordinary length. Here the numbers have thousands of bits. The native kernels of the search and of the first verifier hardly notice, the
independent verifier computes with Python fractions and needs 3.7 us. In all stored rows a call of it takes between 1.4 us in the median and 5.3 us in the worst case.

**It is not corrected in this stage.** Round 5 was registered as the last one, and a correction after it would be delivered without a test. What a next stage should try: measure the time for a call on numbers of the claim itself, for instance by
checking one proven leaf with the independent verifier inside the search, at a cost of at most 4 % of the calls of a job. Then a new registration with other random claims, more of them with long numbers.

## What the rounds show, and what they do not

- Round 5 falsified nothing on 160 claims of eight families, the second sample of random claims falsified R1. The first statement is about the kind of matrices that were written down, the second about the contract.
  Together they say: usable for ordinary matrices, no net yet for very long numbers.
- Five rounds are five chances to pass. If 2 % of all claims failed, 160 claims without a failure would still occur in 4 % of all such studies; a rate well below 2 % cannot be excluded by the
  families. For 400 random claims the same bound is 0.75 %.
- The families are matrices of a kind that somebody would look at, the random claims are mostly not. Neither is a sample of what users have.
- The widths are compared on the claims that all three plans completed. In H4 and H5 a claim that the delivered profile lost is left out of both sums, which favours the delivered profile.
- `dense7`, `dense8` and the other random families are known kinds of matrices with new seeds.

## A test that knew only one machine

The first CI run of the stage failed in all three test jobs, in `test_a17g4_layers.test_again` only. The test compares two modules, run again inside the profile, with `A17g4_LAYERS.json`, and that record was made with the optional
package `jsonschema` installed. Without it, as in the test jobs, the delivered `test_a16` leaves out its test of the schemas, so one test more was skipped than recorded. The test now expects exactly that one when the package
is missing, and none otherwise. No program and no result changed. Before the correction was pushed, the whole suite was run in virtual environments without any extra package: Python 3.12, 3.13, and 3.13 with `-O`.

## The count of calls is not quite reproducible

A test that compared the calls of a repeated run failed once in a while: 45 916 instead of 45 914 for `smoke_q-2-wide`. The certificate was the same. The cause lies in the delivered
layers. `coupled_bernstein.prove` looks up its result in a bounded cache; a lookup compares keys, the keys hold fractions, and comparing fractions is metered. How many
comparisons a lookup makes depends on the layout of the hash table, and that on the random hash seed which Python draws for each process. The delivered search shows the same (39 180 or 39 183 calls for that claim).
So:

- As long as calls and seconds suffice, the certificate does not depend on it.
- A search that is stopped could end one cell earlier or later in another run. Both certificates are sound.
- The same holds for the delivered profile: a job that needs exactly the limit may complete in one run and not in another.

The test now compares certificates and probes, and the calls up to 100. No file of the delivery was changed.

## An independent second computation

`scripts/flint_replay.py` proves every decided cell of every stored certificate again, with ball arithmetic and other arguments than the engine: 7477 different certificates (3787 of them from this stage) and six new ones, 78 385 cells
proven, 83 proven up to a thousandth of the sides around a point where sigma_min equals eps exactly, none contradicted, none open.

The certificates of this stage needed a better second computation. At first 38 of them had cells that it could not decide; none was contradicted. It knew only constant vectors for INSIDE, and 24 halvings. Now it also tries
v(z) = adj(M(z))u with M(z) = zI - A: because M(z) adj(M(z)) = det(M(z)) I, sigma_min(M(z)) is at most |det(M(z))| |u| / |adj(M(z))u| for any fixed u (CG-F103). The rule for a point with equality is stricter than before:
what stays open has to lie within a thousandth of the sides from it. Before, one such corner was enough for a part of any size.

## Design points that were checked before anything was built

- *Exchange the generator in the running process.* Rejected. Workers are started as files, and `runtime_identity`, `code` and the reports hash files. The record would name
  programs that did not run.
- *Is a new name enough, or is a new marker in the key derivation needed?* The schema name lies inside the content that the digest or the key covers, so the name is enough.
  `test_jobs` shows it: a job of the profile whose list of files is replaced by the delivered one and whose digest is made new is still refused, by its name alone.
- *Keep a built directory and check it before use, or build it each time?* Each time. Building costs a few hundredths of a second, and there is no old copy to go stale and no
  moment between check and use in a place that others know.
- *Integers are not metered. Does the shadow evade the limit of a job?* It could. Therefore its integers and its tests of vectors have budgets of their own (`TIES`, `TESTS`), counted in sizes
  and not in time, so that the plan is the same on every host. Together they are about 1.6 s at the most, and the seconds of the worker cover them.

## Errors made and corrected while building the stage

| error | found by | correction |
|---|---|---|
| Ctrl-C between the start of the command and the change of the signal handler would have removed the files of a running command | reading the code again | the handler is set before the start; `test_interrupt_waits_for_the_command` |
| SIGTERM ended the parent and removed the files under the running command | independent review | it is passed on, also while the command starts |
| H4 as first written ("each family at most 3/4") would have passed in 35 % of the cases with an effect of 35 %, the smallest one that was to count | power computed before the registration (CG-M95) | "at most 9/10", with 30 %: passes in 100 %, and in 0.3 % at the threshold |
| Five of 160 claims were known: the Redheffer matrix of size 2 is a matrix of ones, and A17g2j had run it | the registration refuses known claims | a scaled Redheffer matrix |
| "Never wider" could not have been decided, because the delivered profile does not complete some claims of size 8 and the ledger keeps only the word `Invalid` | exploration on known claims | `diagnose` names the reason (CG-M96); such a claim is left out of both sums |
| A family without a single comparison would have passed H4 (0 is at most 0) | a test of the rules with facts made by hand | such a family does not count |
| The CPU time was given as "a third more" than the delivered profile; it is half more (116 s against 77 s in round 2) | independent review | corrected here and in the registers |
| The margin in CPU time was given as "a factor of two". That was true of the verifiers; the search came within 0.04 % of its limit in round 3 | reading the rows of round 3 | the search minds the time |
| The price of a `POLY_VECTOR` proof was 5 % too low, because only one verifier had been measured | `test_prices` | both are measured |
| A mutant of `a17g4_range.py` without the check for a registration made a test start the registered claims of the random study. Nobody read the results, but they had been run | the test took minutes instead of seconds | nothing was registered yet, so the study got other claims (a new seed), and the test can no longer run any claim, whatever happens to the check |
| The second computation with FLINT was to be run at the end; its runner expected 15 tests and found 20, and 38 certificates had undecided cells | running it before the pull request, not after | a stronger argument for INSIDE, the right number of tests |
| The first test of the stop did not notice when the check before a cell was removed. The kernels take `limit - count` as an unsigned number, so without the check a count above the limit means no limit | mutation run | the test asserts it for every cell, and starts at and below the reserve |

After each registration neither the profile nor the study was changed until its round was evaluated.

## Mutation runs

109 changes were made one at a time to `a17g4_search.py`, `a17g4_shadow.py`, `a17g4_profile.py`, `a17g4_study.py` and `a17g4_range.py` (a guard removed, a limit moved, a side forgotten, a sign exchanged), and the tests of the
stage run against each: all 109 are noticed. The same procedure without a change passes, so none is noticed for a wrong reason. Earlier runs had survivors, among them the margin, the budget of the tie test, the meter during
`seconds()` and the counting of the slowest worker in `diagnose`; each led to a test. In `scripts/flint_replay.py` 11 changes were tried: nine are noticed, two change nothing (a sign in front of a ball that is symmetric around 0, and a condition that always
held there and is gone now).

## What was not checked

- A host that is really slower. The table above lowers the seconds instead.
- Matrices larger than 8, and real matrices of users.
- More than one epoch of the planned profile in the studies. Tests cover two; the recommendation is one.
- A hosted git service as anchor (as in A17g3b).
- The corrections after the rounds 3 and 4, and the changes to `scripts/flint_replay.py`, have not been reviewed by anybody else. The review after round 2 was made by a second instance of the assistant that wrote the stage, without its conclusions. No person has reviewed the stage yet.
