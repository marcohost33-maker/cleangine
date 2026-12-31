# A17g4: the planned search in jobs, workspaces and projects

Status: additive (docs/ADR-002), RELEASE HOLD. Implements `docs/ADR-009` and answers the question of `docs/ADR-007`. No delivered file, verifier, limit
or ledger rule changed, and nothing uses the new profile by itself. The stage closes no gate of `A17g_RELEASE_GATES.json`.

> **Under way.** Round 4 and 400 random claims (`A17g4_EVALUATION_4.json`, `A17g4_RANGE_EVALUATION.json`, the program of commit `a13afd3`) falsified one hypothesis: H2, by a plan of the *delivered* profile that
> failed once and completed when it was repeated. By the registered consequence that round gives no recommendation. Its rows also showed searches that spent their seconds on descents that find nothing. The search is
> corrected (`a17g4_search.py`, `a17g4_shadow.py`), and the diagnosis of the study reads CPU times. Round 5 (`A17g4_PREREGISTRATION_5.json`) and 400 other random claims
> (`A17g4_RANGE_PREREGISTRATION_2.json`) are registered, not run; it is the last round of this stage. The text below is the one of round 2 and will be replaced with their results. Until then it recommends nothing.

## In short

The planned search of A17g2j was a standalone program. Jobs, workspaces, the planner of A17g and the project ledger of A17g3b could run only the older greedy
search. Now they can run the planned one, by putting `a17g4_profile.py run` in front of the delivered command.

Two registered rounds, 160 claims each, through the commands a user runs and with the limits of a delivered job:

| | round 1 | round 2, after the correction |
|---|---|---|
| planned plans that completed | 159 of 160 | **160 of 160** |
| interval width against the delivered profile, same reservation | -63 % | **-64 %** |
| the same against three delivered epochs, which reserve 3 times the probes | -39 % | **-37 %** |
| claims with a wider interval than either | 0 | **0** |
| delivered plans that completed, one epoch / three epochs | 155 / 143 | 157 / 140 |

**Round 1 falsified two of five hypotheses.** One planned job needed 4 % more metered calls than a job has and was lost. The search now ends
with a certificate before the calls run out (`a17g4_search.py`), and a second round with other matrices was registered and run. Nothing was falsified in it.

Recommendation, as registered: use the planned profile for new projects, with one epoch of 33 probes. It is the owner's decision (ADR-009).

## Use

A plan is made as before (in a console, or with `a17c_sweep.plan`) and then named for this profile. After that every command is the delivered one with the
delivered arguments:

```
cd engine
python3 a17g4_profile.py plan plan.json planned.json
python3 a17g4_profile.py run a17d_workspace init    WORKSPACE --key KEY --plan planned.json
python3 a17g4_profile.py run a17d_workspace reserve WORKSPACE --key KEY --head HEAD
python3 a17g4_profile.py run a17d_workspace perform WORKSPACE --key KEY --head HEAD
python3 a17g4_profile.py run a17g_cli       design  WORKSPACE --key KEY --head HEAD --request request.json --output decision.json
python3 a17g4_profile.py run a17g3b_cli     activate PROJECT ...
```

`a17c_sweep`, `a17e_cli` and `a17f_cli` work the same way. **Plan one epoch with 33 probes** (`epochs: 1, work: 33`).

To read or import the profile: `python3 a17g4_profile.py build DIR`, and `check DIR` later. Workspaces do not depend on DIR.

## How it works

Every layer from the job to the workspace is frozen and binds the files in its own directory by digest. So the profile *is* a directory. It holds 64 files:
60 byte for byte as in this repository, and four with six replacements in all, which are listed in `EDITS`:

| file | what is exchanged |
|---|---|
| `a15_worker.py` | the generator (`a17g4_search` instead of `a9_search`); it gets the meter of the worker, and only the three fields a job knows are taken from its report |
| `a15_job.py` | the name of the job schema and policy; in the list of files a job binds, the six modules of the planned search instead of `a9_search.py` |
| `a17c_sweep.py` | the names of plans and reports |
| `a17d_workspace.py` | the name of workspaces |

- **Recorded.** `A17g4_PROFILE.json` holds the digest of every file. A changed source, a missing or additional file, a link or a `json.py` that somebody left there
  is refused.
- **Private and new for each command.** `run` writes the directory to a temporary place (some hundredths of a second), starts the command there without `PYTHON*`
  variables and site packages, and removes it. Ctrl-C reaches the command; its files stay until it has ended.
- **Apart.** Each profile refuses plans, reports, jobs and workspaces of the other. In the project ledger a case of the wrong profile is refused before its start is
  counted. The ledger itself is the same in both, so one project can limit cases of both.
- **No fallback.** The delivered search is not in the directory.
- **Ends in time.** `a17g4_search` is the search of A17g2j with one more way to end. If the calls of the job, less a reserve of 1 %, run out while a cell is
  proved, that cell stays open and the best partition for what is proven is sealed. As long as the calls suffice, the certificate is byte for byte the one of A17g2j.
- **The layers above do not notice.** 449 delivered tests of the layers from the job to the project ledger were run unchanged inside the profile, and 433 pass. The other 16 are
  expected: six want numbers of the delivered search, three read stored reports that this profile refuses, seven read archived jobs that are refused on every host but
  their own (`A17g4_LAYERS.json`).

| file | content |
|---|---|
| `a17g4_profile.py`, `A17g4_PROFILE.json` | the profile: `plan`, `run`, `build`, `check`; the digests |
| `a17g4_search.py` | the search with the stop |
| `a17g4_layers.py`, `A17g4_LAYERS.json` | the delivered tests of the layers above, run inside the profile |
| `a17g4_study.py` | registration, runner, evaluation of the study below |

## The registered study

Three plans for each claim: `delivered` and `planned` with one epoch of 33 probes and the same reservation, `delivered_long` with three epochs of 33. In each round
eight matrix families that were never run before, n = 2, 3, 5, 8, and five frames. Design, hypotheses, decision rules, their power and the code digests were
pushed before the first run of a round: commit `0f78963` for round 1, `db1a2ca` for round 2.

| hypothesis | round 1 | round 2 |
|---|---|---|
| H1 every planned plan completes within the limits of a delivered job | **falsified** by `tournament-8-narrow` (2 083 620 calls, a job has 2 000 000) | not falsified |
| H2 no rejection, no other failure than a limit, no contradiction between certificates | **falsified**: one delivered plan failed for a reason the study could not name | not falsified |
| H3 never wider than delivered with the same reservation | open, because of H1 | not falsified |
| H4 each family at most 9/10 of the delivered width | not falsified; worst family 0.41 | not falsified; worst family 0.40 |
| H5 one planned epoch narrower than three delivered ones, in 7 of 8 families | not falsified, 8 of 8 | not falsified, 8 of 8 |

No verifier rejected a certificate in either round. The reason behind H2 of round 1 was found afterwards: the same limit of calls, met in the audit that follows the third
epoch of `tournament-8-coarse`. The diagnosis of round 1 did not repeat the audits; now it does.

Round 2 in more detail, on the 140 claims that all three plans completed:

| | planned, 1 epoch | delivered, 1 epoch | delivered, 3 epochs |
|---|---|---|---|
| probes used | 2 829 | 4 620 | 13 360 |
| CPU time, search / two verifiers | 50 s / 66 s | 55 s / 22 s | 173 s / 136 s |
| metered calls, search / two verifiers | 39.7 M / 51.6 M | 47.8 M / 6.1 M | 160.3 M / 82.6 M |

- **Same price for the search, more for the verifiers.** A certificate that proves more takes longer to check. Against one delivered epoch the CPU time of all roles rises by a third
  (116 s against 87 s here), against three it falls by almost two thirds. The reservation is the same or a third.
- Plans that did not complete in round 2: 3 of the delivered profile, 20 of its three epochs, none of the planned one. All of them ran into the limit of calls, all with n = 8.
- **The new stop did not act in round 2**; the most expensive search there took 1.63 M calls. That it works is shown by tests and by the claim that round 1 lost: it now completes with
  29 probes and the interval [15/16, 25/8]. The other 239 claims known by then keep their certificates (`A17g4_REVISIT.json`; known claims, so not evidence).

## Limits

- A decision of A17g reads workspaces of its own profile only. Old workspaces cannot be the source of a planned round; start with new ones.
- What the search says about its plan (confirmed, or stopped by probes or calls) is not stored in the job. `a17g2j_run.py` with the same claim and probes gives the same certificate
  and the full report, unless the calls ran out.
- The interval is not proven to be the best one. `a17g2j_bound.py` bounds what is left, for the certificate of a standalone run.
- **The margin in time is a factor of two.** The stop counts calls, not time, and a job also has 4 s of CPU time per role. The slowest step was the independent verifier with 2.1 s on
  an idle machine and 2.7 s with four plans side by side (`delay_loop-8-coarse`). A machine half as fast can lose such a job. For n <= 5 nothing took longer than 0.9 s.
- The count of calls varies by a few from run to run, in the delivered search too (`A17g4_AUDIT.md`). A search that is stopped by calls could therefore end with another certificate, equally
  sound, when it is repeated.
- The Tk consoles are not part of the profile.
- `run` needs a temporary directory from which libraries may be loaded. On a machine with `/tmp` mounted `noexec`, set `TMPDIR`. After a `kill` of the parent the directory
  `cg-a17g4-*` stays there; it holds no data.
- `check` finds accidents. It is no protection against somebody who can write to the directory while a command runs, as in all stages (trusted local use).
- The study: one host, synthetic matrices, n <= 8, one run per plan. Round 2 tested a program that was corrected after round 1; two rounds are two chances.
- No formal proof, Linux only.
