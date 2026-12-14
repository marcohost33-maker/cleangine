# Cleangine A17g — adaptive scientific design (14.12.2026)
RELEASE HOLD. Additive Linux/POSIX API/CLI. Prior A17f payload unchanged; existing A17b/c/f GUIs remain separate. No server or network needed.

## Scientific contract
A17g reads completed A17d cases using the independent expected workspace head, verifies the stored receipts AND the exact compute/query argument prefix using A17f. Previously A17d could accept 8+10 work units for a plan requiring 9+9. A17g rejects that example; old APIs remain callable. No new math solver, no fresh replay on read. For fresh replay use A17e proof export/verify.

Given 1–12 completed sources and 1–12 candidates on the same domain, derive per-candidate closed 2-norm pseudospectral area enclosures by exact A17e perturbation transfer, including candidates never solved. Candidate semantic identity is (matrix, domain, epsilon), not depth, leaf budget or target. Already sampled candidates and zero-width bounds are omitted from new sampling; for an existing case use A17f resume where applicable. `candidates: null` proposes adjacent epsilon midpoints within each identical matrix/domain. This finite bisection policy is not a global continuous optimizer. Up to 12 uniform `(epochs,work)` batch profiles; costs are exact four-dimensional reserved costs from A17c. Sort eligible candidates by decreasing uncertainty width, then canonical claim digest. For fixed profile and cardinality k all candidates have equal reservation vector, so a prefix maximizes sum of widths. Deduplicate equal objective vectors and retain nondominated vectors (maximize sum of widths, minimize all four costs). Select highest opportunity, then least cost lexicographically in existing FIELDS order, then plan digest. Scope: nonempty batches, no mixed-profile per-case allocation, no reward/quality model. Cheapest feasible profiles can dominate deeper profiles; actual gain may be zero. Sum of widths is an opportunity proxy across models, not union area or expected information gain.

`design` reads source records and generates a pinned decision with exact standard A17d plan. `initialize` recomputes decision byte-for-byte against independently pinned source and creates a new workspace. It is not a one-time authorization; repeated initialization to different paths is possible. Each newly created workspace retains standard reservations. Never treat the planning ceiling as a persistent global budget across workspaces. `compare-rounds` reads two separately pinned completed workspaces (total <=12 records), unions proven inside/outside cells and ensures new interval is contained in old interval. It does not establish asymptotic convergence. No simultaneous transaction between source workspaces. Source pins must be retained independently.

## Local commands
Use a genuine new independent key outside the new workspace (see A17f_README.md). Request file contains `budget`, `profiles`, and `candidates` (null for midpoint discovery); see A17g_request.json. Replace placeholders with your actual trusted paths/pins.
```
python3 -ESsB a17g_cli.py design /abs/prior --key /abs/prior.key --head PRIOR_HEAD --request A17g_request.json --output /abs/new-decision.json
python3 -ESsB a17g_cli.py initialize /abs/prior --key /abs/prior.key --head PRIOR_HEAD --decision /abs/new-decision.json --decision-pin DECISION_DIGEST --next-root /abs/new-run --next-key /abs/new.key
```
Execute selected plan with existing `a17d_workspace.py reserve` and `a17f_cli.py start/step/finalize`, retaining each new head. For comparison, provide a JSON object with `candidates` copied from the decision and run:
```
python3 -ESsB a17g_cli.py compare-rounds /abs/prior --key /abs/prior.key --head PRIOR_HEAD --next-root /abs/new-run --next-key /abs/new.key --next-head NEW_HEAD --request /abs/candidates.json --output /abs/new-comparison.json
```
All example outputs are historical synthetic runs, not executable authorizations. Temporary test keys are not production keys; no user secrets exported.

## Reproduction
`python3 -B -m unittest -q test_a17g` / `python3 -OB -m unittest -q test_a17g`; `python3 -B -m unittest -q test_a17d test_a17e test_a17f`. Run `python3 -B benchmark_a17g.py` only in a working copy: it regenerates example and measurement files. Python 3.13.5 Linux/GMP. 12 new methods, including 40 synthetic reference/truth checks, 80 exhaustive Pareto comparisons, real workflow and real historical profile counterexample. 21 paired planner benchmarks. No formal Lean/FLINT, Windows, independent monotonic anchor, global OS quota, security isolation, physical power-loss, or portfolio target qualification. See A17g_RELEASE_GATES.json.
