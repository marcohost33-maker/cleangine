# A17g2h: better vectors for the partition search

Status: additive (docs/ADR-002), RELEASE HOLD. Implements `docs/ADR-005` for the partition
certificate. No delivered file, verifier, schema or ledger rule changed. The delivered classifier
stays the default. It closes no gate of `A17g_RELEASE_GATES.json`.

## In short

The delivered search leaves cells UNKNOWN although a certificate of the existing VECTOR type exists.
This stage finds that vector. On 96 registered claims (eight matrix families never run before, n = 2,
3, 5, 7, three frames) with the same number of probes:

| | delivered | upgrade | new search |
|---|---|---|---|
| interval width, sum | 476.8 | 383.9 (-19.5 %) | 364.1 (**-23.6 %**) |
| claims narrower / wider than delivered | | 72 / 0 | 73 / **0** |
| metered calls, generate role | 113.9 M | 14.0 M on top | 106.0 M (-7 %) |
| metered calls, verify / independent | 13.2 M / 23.8 M | 20.9 M / 47.0 M | 12.4 M / 14.8 M |
| CPU time of all three roles, one host | 204.7 s | 133.1 s on top | 217.6 s (+6 %) |
| certificate bytes, sum | 474 734 | 514 289 | 489 228 (+3 %) |

Both delivered verifiers accepted every certificate.

## When it helps, and when it cannot

A constant vector certifies a box only if **half its diagonal is at most eps** (CG-F94; exact, for every
matrix). On coarse partitions the new step therefore does nothing. In the frame of the studies A17g2 to
A17g2d (domain width 6, depth 6, eps 1/2) even the smallest cell is too large, and the gain is exactly 0.
It grows with the dimension:

| n | 2 | 3 | 5 | 7 |
|---|---|---|---|---|
| width reduction of the new search | 6.2 % | 16.2 % | 31.7 % | 38.0 % |

By frame it is 22 to 27 %, by family 17 % (clement) to 32 % (limacon). The median over the 94 claims
with a delivered width above 0 is 21 %; 21 of these claims gain nothing.

## Use

```
cd engine
python3 a17g2h_run.py claim.json --out cert.json --work 129           # search with the new step
python3 a17g2h_run.py claim.json --out new.json --upgrade old.json    # refine a delivered certificate
python3 a17g2h_run.py claim.json --out new.json --continue old.json   # search on from a certificate
```

The generator runs in its own process under the limits of the delivered job. The certificate is
written only after the two delivered verifier roles have replayed it in fresh processes; it is written
completely or not at all, and never over an existing file. The output is a normal
`cg-a9-partition-v1` certificate: every delivered tool that reads those reads this one, and the
delivered search can continue from it.

- `--upgrade` can never make a certificate worse (CG-F93, a theorem). Use it on certificates you have.
- The search is greedy, so "never worse" is an observation there (0 of 96, and 0 of 48 in the
  exploration), not a promise.

## How it works

| file | content |
|---|---|
| `a17g2h_vector.py` | `propose`: floating point looks for a vector, the exact leaf check decides (CG-F91). `excluded`: an exact proof that **no** constant vector certifies the box (CG-F92, the obstruction CG-F90 in centred form) |
| `a17g2h_search.py` | `upgrade`, `generate`, and `exclusions`, which accounts for every leaf left UNKNOWN |
| `a17g2h_run.py`, `a17g2h_worker.py` | the bounded run and its command line |
| `a17g2h_study.py` | registration, runner, evaluation |
| `a17g2h_rest.py` | post hoc: what the remaining cells are |

A wrong floating-point result can cost a certificate, never create a wrong one. No verifier change was
needed because the partition receipt claims soundness only (`NOT_PROVEN_OPTIMAL`); see the decision in
ADR-005. The map certificate of `cg_verify`, which does claim optimality for a fixed policy, is not
produced here.

## The registered study

Exploration on families used before (48 claims, `A17g2h_EXPLORATION.jsonl`), then the registration with
design, hypotheses, rules and code digests, pushed as commit `0e05f1f` before the first held-out run.
Every claim is written as soon as it is finished; missing evidence never helps a hypothesis (CG-M70).
96 of 96 planned claims were read, 288 runs, none failed, none repeated.

| hypothesis | falsified by | result |
|---|---|---|
| H1 soundness | a rejected certificate, or an INSIDE cell of one search meeting an OUTSIDE cell of another | **not falsified**: 0 and 0 |
| H2 upgrade never worse | one claim | **not falsified** (holds by construction, a check of the implementation) |
| H3 search never worse | one claim with a wider interval | **not falsified**: 0 of 96 |
| H4 effect | total reduction below 10 % | **not falsified**: 23.6 % |
| H5 nothing left for a vector (n >= 3) | one UNKNOWN leaf without the exact proof | **not falsified**: 1206 of 1206 proved; also 463 of 463 at n = 2, which was not claimed |
| H6 cost | total metered calls of the generate role up by more than 5 % | **not falsified**: down 7 %; the worst single claim is up 7.4 % |

After the evaluation all 4612 certified cells were sampled with LAPACK singular values (225 988 points,
other code, other arithmetic): 0 contradictions. This check needs NumPy and is not part of the suite.

## What is left

`a17g2h_rest.py` locates the remaining UNKNOWN cells in floating point (post hoc, an estimate, not registered):

| cells left UNKNOWN on the held-out claims | delivered | new search |
|---|---|---|
| lie completely inside | 442 | **3** |
| lie completely outside | 15 | 16 |
| cross the boundary, only splitting helps | 1583 | 1595 |
| undecided after 400 values | 55 | 55 |

So the certificates are no longer what limits the interval. The next gain has to come from where the
search splits and how many leaves it may use, not from a sharper test.

## Limits

- One host, synthetic matrices, n <= 7, eight families, three frames. The size of the gain is a
  property of these frames; with coarser cells it goes to 0.
- **CPU time rises although metered calls fall.** The meter counts exact arithmetic only; the
  floating-point work is outside it. In alternating paired runs on three claims (six pairs each) the
  generate role took 13, 22 and 42 % longer. The CPU and wall limits still bound it.
- 20 of the 96 searches (delivered: 23) and 4 upgrades need more than the 2 000 000 metered calls per
  role of the delivered jobs. The study ran with 20 000 000, as A17g2c did.
- **Not connected to jobs, ledger or workspaces.** They bind the digests of the delivered generator
  files. Offering the new search there is a separate decision.
- No formal proof, no second host, Linux only.
