# A17g4: the planned search in jobs, workspaces and projects

Status: additive (docs/ADR-002), RELEASE HOLD. Implements `docs/ADR-009` and answers the question of `docs/ADR-007`. No delivered file, verifier, limit
or ledger rule changed, and nothing uses the new profile by itself. The stage closes no gate of `A17g_RELEASE_GATES.json`.

## In short

The planned search of A17g2j was a standalone program. Jobs, workspaces, the planner of A17g and the project ledger of A17g3b could run only the older greedy
search. Now they can run the planned one, by putting `a17g4_profile.py run` in front of the delivered command.

Five registered rounds with 160 claims each, through the commands a user runs and with the limits of a delivered job. After each of the first four the search was corrected, so only
round 5 tests the program that is delivered here (one more defect was found by its random claims):

| | round 1 | round 2 | round 3 | round 4 | **round 5** |
|---|---|---|---|---|---|
| planned plans that completed, of 160 | 159 | 160 | 160 | 160 | **160** |
| delivered plans, same reservation | 155 | 157 | 160 | 160 | 160 |
| delivered plans of three epochs | 143 | 140 | 156 | 143 | 154 |
| interval width against delivered | -62 % | -64 % | -65 % | -64 % | **-64 %** |
| against three delivered epochs (3 times the probes reserved) | -44 % | -43 % | -42 % | -43 % | **-44 %** |
| claims with a wider interval than delivered | 0 | 0 | 0 | 0 | **0** |
| claims with a wider interval than three delivered epochs | 0 | 0 | 0 | 4 | **0** |
| CPU time of all three roles against delivered | +58 % | +51 % | +66 % | +51 % | **+60 %** |
| CPU time against three delivered epochs | -60 % | -62 % | -57 % | -59 % | **-59 %** |

(Interval width: mean part of the domain that stays open, on the claims that all three plans completed. The tables by family below add widths, as the hypotheses H4 and H5 do, so they differ a little.)

Beside the families, twice 400 random claims over everything a job admits (rationals of 48 characters, eps = 0, any domain). The sample for the program delivered here **falsified one of
three hypotheses**: one claim, `second-043-shifted8-44`, completes in the delivered profile and is lost in the planned one. On the 390 claims that both complete, no interval is wider, 165 are narrower, and
40 % less of the domain stays open.

**So there is no recommendation.** The registration of round 5 says: any falsified hypothesis, in the families or in the random sample, withholds it, and there is no sixth round in this stage. The planned
profile is an option. On claims like the families it lost nothing in four rounds. A loss is loud: the job fails, no wrong certificate appears, and the claim can be run in the delivered profile. The
cause is known (see "Limits", long numbers) and is the first item for a next stage with a registration of its own.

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

`a17c_sweep`, `a17e_cli` and `a17f_cli` work the same way. Plan one epoch with 33 probes (`epochs: 1, work: 33`), as in the studies.

To read the profile: `python3 a17g4_profile.py build DIR`, and `check DIR` later. Import from such a directory with `python3 -B`: without it Python writes a
`__pycache__` there, and `check` refuses every additional file. Workspaces do not depend on DIR.

## How it works

Every layer from the job to the workspace is frozen and binds the files in its own directory by digest. So the profile *is* a directory. It holds 65 files:
61 byte for byte as in this repository, and four with six replacements in all, which are listed in `EDITS`:

| file | what is exchanged |
|---|---|
| `a15_worker.py` | the generator (`a17g4_search` instead of `a9_search`); it gets the meter of the worker, and only the three fields a job knows are taken from its report |
| `a15_job.py` | the name of the job schema and policy; in the list of files a job binds, the seven modules of the planned search instead of `a9_search.py` |
| `a17c_sweep.py` | the names of plans and reports |
| `a17d_workspace.py` | the name of workspaces |

- **Recorded.** `A17g4_PROFILE.json` holds the digest of every file. A changed source, a missing or additional file, a link or a `json.py` that somebody left there
  is refused.
- **Private and new for each command.** `run` writes the directory to a temporary place (some hundredths of a second), starts the command there without `PYTHON*`
  variables and site packages, and removes it. Ctrl-C and SIGTERM reach the command; its files stay until it has ended.
- **Apart.** Each profile refuses plans, reports, jobs and workspaces of the other. In the project ledger a case of the wrong profile is refused before its start is
  counted. The ledger itself is the same in both, so one project can limit cases of both.
- **No fallback.** The delivered search is not in the directory.
- **The layers above do not notice.** 449 delivered tests of the layers from the job to the project ledger were run unchanged inside the profile, and 433 pass. The other 16 are
  expected: six want numbers of the delivered search, three read stored reports that this profile refuses, seven read archived jobs that are refused on every host but
  their own (`A17g4_LAYERS.json`).

### The search

`a17g4_search` is the search of A17g2j with three additions. On ordinary claims its certificate is the same byte for byte (1160 of the 1200 known when it was finished;
33 of the others are narrower, one was lost before, five fail as before, and one is wider because the host was busy: `A17g4_REVISIT_4.json`).

- **It ends in time.** A job stops each of its three workers at 2 million metered calls and 4 s of CPU time, and then everything is lost. The search ends with the best
  certificate for what is proven before its own calls or seconds run out, and it leaves out a proof that would take a verifier over the limit.
- **It sees at every scale** (`a17g4_shadow`). The plan needs the sign of a matrix at a few thousand points. The shadow moves the claim exactly to the centre of its domain
  before it rounds, uses for each column a margin of its own (Demmel, LAPACK Working Note 14), and settles what is left in integers (Bareiss). No metered call is spent on it.
- **It does not insist.** Whether one constant vector can certify a box is asked at five points of it instead of one (CG-F92 of A17g2h), and the descent that looks for the vector ends after 20 000 steps.
  Two thirds of the vain proofs disappear, and with them a third of the CPU time.

| file | content |
|---|---|
| `a17g4_profile.py`, `A17g4_PROFILE.json` | the profile: `plan`, `run`, `build`, `check`; the digests |
| `a17g4_search.py`, `a17g4_shadow.py` | the search |
| `a17g4_layers.py`, `A17g4_LAYERS.json` | the delivered tests of the layers above, run inside the profile |
| `a17g4_study.py` | registration, runner, evaluation of the five rounds |
| `a17g4_range.py` | the same for random claims over all allowed inputs |

## The registered studies

Three plans for each claim: `delivered` and `planned` with one epoch of 33 probes and the same reservation, `delivered_long` with three epochs of 33. In each round
eight matrix families that this project had not run before, n = 2, 3, 5, 8, and five frames (`dense7`, `dense8` and the random families are new seeds of a known
kind). Design, hypotheses, decision rules, their power and the code digests were pushed before the first run of a round: commits `0f78963`, `db1a2ca`, `32562a2`, `a13afd3`, `8825777`.

| hypothesis | round 1 | round 2 | round 3 | round 4 | round 5 |
|---|---|---|---|---|---|
| H1 every planned plan completes within the limits of a delivered job | **falsified** by `tournament-8-narrow` | - | - | - | - |
| H2 no rejection, no other failure than a limit, no contradiction between certificates | **falsified**: a delivered plan failed for a reason the study could not name | - | - | **falsified**: the same, by `giant-8-few` | - |
| H3 never wider than delivered with the same reservation | open, because of H1 | - | - | - | - |
| H4 each family at most 9/10 of the delivered width | - ; worst family 0.41 | - ; 0.40 | - ; 0.39 | - ; 0.45 | - ; 0.41 |
| H5 one planned epoch narrower than three delivered ones, in 7 of 8 families | - ; 8 of 8 | - ; 8 of 8 | - ; 8 of 8 | - ; 7 of 8 | - ; 8 of 8 |

("-": not falsified.) No verifier rejected a certificate in any round.

**"Not falsified" was not enough.** Rounds 2 and 3 falsified nothing, and round 4 only a statement about the delivered profile. All three times the search had defects that a look beyond the
hypotheses found quickly:

| found after | how | defect | share |
|---|---|---|---|
| round 1 | hypothesis H1 | a job lost because its calls ran out | 1 of 160 |
| round 2 | independent review | planning alone used up the calls, for matrices with entries of very different size. All studies so far had scaled their matrices | - |
| round 3 | random claims over all allowed inputs | a job lost because a number left the range of floating point; intervals wider than the delivered ones for small domains beside large entries | 0.2 %; 2.8 % of 470 |
| round 3 | reading the CPU times of its rows | a search with 3.9985 of its 4 s. With half the CPU time, as on a host half as fast, 16 of 56 claims with n = 8 are lost | - |
| round 4 | reading the probes of its rows | on matrices whose rows differ by powers of 1000 the search spent its seconds on descents that find no vector, and stopped after a third of its probes. Four intervals were wider than those of three delivered epochs | 4 of 160 |

That is why the rounds 4 and 5 have two parts, the families and 400 random claims. The random claims of round 5 found the next defect, a forecast that is wrong for long numbers
(1 of 400). It is reported and not corrected here: a correction after the last round would be delivered without a test.

Round 5 in more detail, on the 154 claims that all three plans completed:

| family | against delivered | against three delivered epochs | three delivered epochs complete |
|---|---|---|---|
| `columns` | -67 % | -38 % | 19 of 20 |
| `food_chain` | -64 % | -41 % | 19 of 20 |
| `gain_loss` | -68 % | -41 % | 20 of 20 |
| `memory` | -64 % | -42 % | 19 of 20 |
| `remote` | -59 % | -41 % | 19 of 20 |
| `terraces` | -68 % | -34 % | 18 of 20 |
| `two_scales` | -65 % | -39 % | 20 of 20 |
| `webgraph` | -63 % | -40 % | 20 of 20 |

| 400 random claims each | first sample, program of round 4 | second sample, **this program** |
|---|---|---|
| R1 nothing lost that delivered completes | not falsified | **falsified** by one claim |
| R2 no rejection, no other failure than a limit, no contradiction | not falsified | not falsified |
| R3 at most 4 intervals wider | not falsified (0) | not falsified (0) |
| both profiles complete | 395 | 390 |
| narrower / equal / wider | 165 / 230 / 0 | 165 / 225 / 0 |
| domain left open, sum of the shares | -35 % | -40 % |
| neither completes (numbers beyond 8192 bits) | 5 | 9 |
| probes | 2863 against 7919 | 3001 against 7831 |

Many random claims are decided by one cell, so the sample says more about failures than about widths.

## Limits

- A decision of A17g reads workspaces of its own profile only. Old workspaces cannot be the source of a planned round; start with new ones.
- What the search says about its plan (confirmed, or stopped by probes, calls, time or the verifiers) is not stored in the job.
- The interval is not proven to be the best one. `a17g2j_bound.py` bounds what is left, for the certificate of a standalone run.
- **Slow hosts.** Where the seconds run out, the certificate depends on the host and its load; every one is checked in the same way. With 2 s instead of 4 s of CPU time,
  all of 56 claims with n = 8 still complete, with intervals 9 % wider in the mean; the state of round 3 lost 16, that of round 4 lost 2.
- **Long numbers.** The forecast for the verifiers counts calls and takes the time for one call from the first tenth of a second. Where n = 8 and the entries differ by 27 powers of ten, the numbers grow to thousands of
  bits; the independent verifier, which has no native kernel, then needs up to four times as long for a call. That lost the claim named above: 974 409 calls, forecast 1.4 s, needed 3.6 s, on the busy host of the study more than 4 s.
- **Before the first plan there is no net.** If calls or seconds end while the bank is made, the worker fails, as the delivered one does. So do numbers beyond the 8192 bits of a
  job: 14 of the 800 random claims (n from 4 to 8, entries that differ by 29 to 88 powers of ten) fail in both profiles.
- **Several epochs.** From the second epoch on, the verifiers check the parent as well. The search counts the calls for that, but has no forecast of the time. One epoch of 33 probes is what the studies tested.
- The bound for the calls of the verifiers is up to 1.4 times too high. A certificate near the limit may therefore prove less than it could.
- The count of calls varies by a few from run to run, in the delivered search too (`A17g4_AUDIT.md`).
- The Tk consoles are not part of the profile.
- `run` needs a temporary directory from which libraries may be loaded. On a machine with `/tmp` mounted `noexec`, set `TMPDIR`. After a `kill -9` of the parent the directory
  `cg-a17g4-*` stays there; it holds no data.
- `check` finds accidents. It is no protection against somebody who can write to the directory while a command runs, as in all stages (trusted local use).
- The studies: one host, synthetic matrices, n <= 8, one run per plan. Five rounds are five chances to pass; the corrections between them are the reason for each new one, and round 5 was registered as the last.
- No formal proof, Linux only.
