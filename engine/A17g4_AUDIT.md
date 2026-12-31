# A17g4 audit and falsification notes

## Claims under test

1. "The generator of a job can be exchanged without editing a frozen file and without weakening what the layers bind." **Confirmed**, by a directory that is
   derived from the delivered files. What a job, a store, an authority, a report and a workspace bind is the code that ran (`test_a_job_binds_the_planned_search`).
2. "The delivered layers do not depend on the search." **Confirmed** as far as their own tests reach. 449 delivered tests of the layers from the job (A15) to the
   project ledger (A17g3b) were run unchanged inside the profile: 433 pass. Of the other 16, six expect a certificate or an interval of the delivered search, three read stored reports of
   the delivered profile, which are refused by their name, and seven read archived jobs that are refused on every host but their own (`a17g4_layers.EXPECTED`).
3. "The planned search fits into a delivered job." **Falsified in round 1** by one of 160 claims. The studies of A17g2h and A17g2j had larger limits, and the exploration of this
   stage (80 known claims) did not show it either. After the correction not falsified on 160 new claims.
4. "One epoch of 33 planned probes replaces several delivered epochs." **Not falsified** in either round: narrower than three delivered epochs in 16 of 16 families, on no claim wider.
5. "The planned profile costs the same." True for the reservation, false for the consumption: the verifiers have more to check. See the README.

## Round 1: why H1 fell

`tournament-8-narrow` needs 2 083 620 metered calls for 33 probes. A job has 2 000 000 per role, the worker was stopped, and with it everything that had been proved. A search
with a limit of probes cannot know this: over all claims known then, a cell with n = 8 cost between a few calls and 352 136.

Three remedies were possible:

| remedy | why not, or why |
|---|---|
| a higher limit | the limits belong to the delivered layers; a new limit is a new contract for every project |
| fewer probes for n = 8 | loses width on every claim to save one |
| **stop before the calls run out and seal what is proven** | changes nothing while the calls suffice: 239 of 240 known certificates are the same, byte for byte |

It is a program of its own, `a17g4_search.py`, because A17g2j is delivered. The reserve of 20 000 calls pays for the last plan and the seal, which took at most 923 calls in 240 runs.

## Round 1: why H2 fell

`tournament-8-coarse` failed in `delivered_long`. The ledger keeps only the word `Invalid`, so the study ran the job again by itself; it completed. By the registered rule a failure without a
named reason counts as a rejection. The rule was not softened. Afterwards the store, one layer higher, gave the reason: `AUDIT_WORKER_ERROR ... ARITHMETIC_OP_LIMIT`, in the audit after the third
epoch, which verifies the whole history at once. So the delivered profile was at its limit; no verifier rejected anything. The diagnosis now includes the audits
(`test_the_diagnosis_reaches_the_audits`). In round 2 it named the reason of each of the 23 failures.

## What round 2 shows, and what it does not

- The corrected program was tested on matrices that neither it nor its author had seen (ADR-003, decision 4). The hypotheses and the rules are those of round 1.
- Two rounds are two chances to pass. If 2 % of all claims failed, 160 claims without a failure would still occur in 4 % of all such studies; a rate well below 2 % cannot be excluded.
- The stop was never needed in round 2. Round 2 therefore shows that the corrected program works as a whole, not that the stop does. The evidence for the stop is `CallLimit` in
  `test_a17g4.py` and the claim that round 1 lost.
- The widths are compared on the claims that all three plans completed (142 and 140). In H4 and H5 a claim that the delivered profile lost is left out of both sums, which favours the
  delivered profile.

## The count of calls is not quite reproducible

A test that compared the calls of a repeated run failed once in a while: 45 916 instead of 45 914 for `smoke_q-2-wide`. The certificate was the same. The cause lies in the delivered
layers. `coupled_bernstein.prove` looks up its result in a bounded cache; a lookup compares keys, the keys hold fractions, and comparing fractions is metered. How many
comparisons a lookup makes depends on the layout of the hash table, and that on the random hash seed which Python draws for each process. The delivered search shows the same (39 180 or 39 183 calls for that claim).

Measured with fixed seeds: 45 914 to 45 920 calls over six seeds for that claim, no difference over eight seeds for `tournament-8-narrow`, neither in the full run nor in the one that is stopped. So:

- As long as the calls suffice, the certificate does not depend on it.
- A search that is stopped could end one cell earlier or later in another run if a cell needs just as many calls as are left, within a few. Both certificates are sound. No case was seen.
- The same holds for the delivered profile: a job that needs exactly the limit may complete in one run and not in another.

The test now compares certificates and probes, and the calls up to 100. No file of the delivery was changed.

## An independent second computation

`scripts/flint_replay.py` proves the decided cells again in ball arithmetic with other arguments. It reads the rows of this stage too: 4672 different delivered certificates, 982 of them
new, 56 752 decided cells with 6 certificates made for the check, 0 contradictions, 53 cells up to a corner where sigma_min equals eps exactly.

## Design points that were checked before anything was built

- *Exchange the generator in the running process.* Rejected. Workers are started as files, and `runtime_identity`, `code` and the reports hash files. The record would name
  programs that did not run.
- *Is a new name enough, or is a new marker in the key derivation needed?* The schema name lies inside the content that the digest or the key covers, so the name is enough.
  `test_jobs` shows it: a job of the profile whose list of files is replaced by the delivered one and whose digest is made new is still refused, by its name alone.
- *Keep a built directory and check it before use, or build it each time?* Each time. Building costs a few hundredths of a second, and there is no old copy to go stale and no
  moment between check and use in a place that others know.

## Errors made and corrected while building the stage

| error | found by | correction |
|---|---|---|
| Ctrl-C between the start of the command and the change of the signal handler would have removed the files of a running command | reading the code again | the handler is set before the start; `test_interrupt_waits_for_the_command` |
| Three of 25 changes to `a17g4_profile.py` were not noticed by any test: a record with a file too few, a linked folder with the right content, files that are not read-only | mutation run | three tests |
| H4 as first written ("each family at most 3/4") would have passed in 35 % of the cases with an effect of 35 %, the smallest one that was to count | power computed before the registration (CG-M95) | "at most 9/10", with 30 %: passes in 100 %, and in 0.3 % at the threshold |
| Five of 160 claims were known: the Redheffer matrix of size 2 is a matrix of ones, and A17g2j had run it | the registration refuses known claims | a scaled Redheffer matrix |
| "Never wider" could not have been decided, because the delivered profile does not complete some claims of size 8 and the ledger keeps only the word `Invalid` | exploration on known claims | `diagnose` names the reason (CG-M96); such a claim is left out of both sums |
| A family without a single comparison would have passed H4 (0 is at most 0) | a test of the rules with facts made by hand | such a family does not count |
| The planned search could lose a whole job for its last probes | round 1 | `a17g4_search.py` (CG-M97) |
| The diagnosis did not repeat every step that can fail | round 1 | it runs the store with both audits |
| The first test of the stop did not notice when the check before a cell was removed. The kernels take `limit - count` as an unsigned number, so without the check a count above the limit means no limit | mutation run | the test asserts it for every cell, and starts at and below the reserve |

The first six were found before round 1 was registered. After each registration neither the profile nor the study was changed until its round was evaluated.

## Mutation runs

25 changes to `a17g4_profile.py`, among them every guard and every replacement, 20 to the rules of `a17g4_study.py`, and 14 to the search, its place in the profile and the diagnosis, one at a time in
a copy. All but one are noticed by a test now. The one that is not: leaving out the comparison of the stored interval in `inspect`, which both verifiers make themselves.

## What was not checked

- A machine that is slow enough for the time limits of a job to matter. The limit of calls does not depend on the machine; the 4 s of CPU time do.
- Matrices larger than 8, and real matrices of users.
- More than one epoch of the planned profile in the study. Tests cover two; the recommendation is one.
- A hosted git service as anchor (as in A17g3b).
- Nobody else has reviewed the stage yet.
