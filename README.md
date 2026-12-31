# Cleangine

**Exact-arithmetic certificates for matrix pseudospectra** · research software · **RELEASE HOLD**

[![ci](https://github.com/marcohost33-maker/cleangine/actions/workflows/ci.yml/badge.svg)](https://github.com/marcohost33-maker/cleangine/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache--2.0-blue)
![python](https://img.shields.io/badge/python-3.12%2B%20stdlib%20only-informational)
![platform](https://img.shields.io/badge/platform-Linux%20x86--64-lightgrey)

Cleangine classifies cells of a rectangular domain as **INSIDE**, **OUTSIDE** or **UNKNOWN** with respect to the
closed 2-norm pseudospectrum `Λε(A) = { z : σmin(zI − A) ≤ ε }` of a small exact rational matrix and turns
that cover into **rigorous lower and upper bounds for its area**. Every certificate is re-checked by an
independent exact verifier. Nothing uses floating point where a proof depends on it.

- **Proof kernels:** Gram/Bareiss positive-definiteness, fixed and polynomial witnesses, matrix Bernstein
  bounds, coupled Bernstein margins with dyadic de Casteljau subdivision, exact Jordan-disk references.
- **Optimal refinement:** fixed-policy Pareto dynamic programming over dyadic partitions (leaves vs. unknown area).
- **Provenance:** canonical digests, an HMAC-authenticated append-only workspace ledger, reservation before
  work, recovery at operation boundaries, and byte-for-byte replay of plans and reports.
- **Transfer and planning (A17e to A17g):** exact perturbation transfer `‖A − B‖₂ ≤ εB − εA ⇒ ΛεA(A) ⊆ ΛεB(B)`,
  monotone interval narrowing across rounds, and an adaptive planner that keeps the exact Pareto front of
  (total uncertainty width; four reserved costs) for uniform batch profiles.
- **Studio:** Tk desktop front ends (A17b/c/f) for workspace, plans and results.

The formula register is in [`engine/CG_FORMULAS.tsv`](engine/CG_FORMULAS.tsv) (CG-F01 ... CG-F30), methods in
[`engine/CG_METHODS.tsv`](engine/CG_METHODS.tsv). Later stages have a register of their own
(`engine/A17*_FORMULAS_METHODS.tsv`); the entries up to CG-F54 and CG-M44 that no stage holds are in
[`docs/registers`](docs/registers/CG_FORMULAS_METHODS_REST.tsv), each with its code and its check.

## Status

`engine/` is the A17g delivery of 14.12.2026, imported byte-identical (`engine/SHA256SUMS`, 693 entries).
Release gates from [`engine/A17g_RELEASE_GATES.json`](engine/A17g_RELEASE_GATES.json):

| Gate | State |
|---|---|
| local math tests, historical regression, detached dual replay | PASS (scoped) |
| strict completed-source profile binding (A17g) | PASS (scoped, A17g only) |
| adaptive Pareto planner | PASS (scoped, uniform profiles, opportunity proxy) |
| original R30 source | BLOCKED (source unavailable) |
| Lean / Lake / FLINT formal and native qualification | not run at A17g; since 2026-12-25 run in a limited scope, see below |
| Windows, physical power-failure testing | not run |
| independent monotonic anchor, global resource limits, key isolation/encryption | open |
| licence/SBOM/build attestation, target integrations, unified GUI | open |

**Lean and FLINT, run for the first time on 2026-12-25.** The five Lean lemmas of A14 are accepted as delivered, and 21 more theorems in
[`formal/`](formal/README.md) cover the Bernstein bound, the integer root, the test by pivots, the step to real matrices and the
cells. That is mathematics in the form the code uses, no proof of the code. FLINT agrees with the reference on the corpus of
A11, and [`scripts/flint_replay.py`](scripts/flint_replay.py) computes the delivered partition certificates a second time with ball
arithmetic and a different argument: of the 78 468 decided cells of 7483 certificates (all 7477 delivered ones in the format of A9, and 6 new) 78 385 are
confirmed, 83 up to a thousandth around a point where σmin equals ε exactly, which balls cannot decide, and none is
contradicted. The gate file of A17g stays as it is.

**No production release.** Results are mathematical statements about synthetic benchmark matrices.
"PASS (scoped)" means: passed within the stated assumptions, nothing more.

**Stage A17g2** (analysis only, additive, [`engine/A17g2_README.md`](engine/A17g2_README.md)) adds a
pre-registered profile study and a prototype of a transfer-aware batch objective. It closes no gate above.
In 318 completed runs on 20 models, profiles with the same predicted number of splits returned the
identical partition; a second epoch cost measured time and reservation without changing the result. The
registered single-epoch rule was rejected by one held-out counterexample (arithmetic cap per operation), and
the coverage objective beat the width rule with an ideal classifier but not with the engine. Priorities and
their state: [`docs/ROADMAP.md`](docs/ROADMAP.md).

**Stage A17g2b** (analysis only, additive, [`engine/A17g2b_README.md`](engine/A17g2b_README.md)) checks
certified engine cells against an exact union-of-disks reference with a rigorous area enclosure and reads
back the per-role measurements the engine records. In 120 runs on the diagonal and 2x2 Jordan models no
certified cell contradicted the reference, and the engine interval equalled the best interval on its own
leaves in every run. It also reaudits review round R6 ([`engine/A17g2b_AUDIT.md`](engine/A17g2b_AUDIT.md)).
It closes no gate above.

**Stage A17g2c** (analysis only, additive, [`engine/A17g2c_README.md`](engine/A17g2c_README.md)) explains
the rejected A17g2 rule and tests a restricted one. Each worker role of a compute operation may spend at
most 2 000 000 metered arithmetic calls per epoch; the exact demand, measured through the delivered worker,
decides which runs fail (120 of 120 runs). A cost model per probe, fitted on the training families and
frozen in a pre-registration pushed before the held-out runs, admitted 44 single epochs on four new
families: 0 failed, 44 of 44 gave the partition of the two-epoch request, with 0.68 of the metered calls.
Its calibration hypothesis was rejected for the verify role (56 of 60). The rule is not wired into
planning; it closes no gate above.

**Stage A17g2d** (analysis only, additive, [`engine/A17g2d_README.md`](engine/A17g2d_README.md)) calibrates
the cost model and tests it again. Pooled over the seven measured families, with an upper envelope taken
from the largest residual of a family the fit has not seen, the model was frozen in a pre-registration
pushed before the held-out runs and tested on four families never run in this frame: 40 single epochs
admitted, 0 failed, every role within its upper prediction in 60 of 60 rows (the A17g2c model: verify 54
of 60), usefulness 40 of 53 (threshold 75 %, met by one case). The stage also corrects the area bounds
printed by A17g2b, which were truncated and did not enclose the area; all verdicts stand
([`engine/A17g2d_ERRATUM_A17g2b.json`](engine/A17g2d_ERRATUM_A17g2b.json), method in
[`docs/ADR-003`](docs/ADR-003_corrections-to-frozen-stages.md)). Wiring the rule into planning is a
proposal ([`docs/ADR-004`](docs/ADR-004_capped-single-epoch-in-planning.md)); it closes no gate above.

**Stage A17g2e** (analysis only, additive, [`engine/A17g2e_README.md`](engine/A17g2e_README.md)) extends the
area reference of A17g2b to two geometries it had to refuse: a disk that crosses several edges of the domain,
and disks that overlap. Both give rational lower and upper bounds. On the 126 stored A17g2b area rows (30
distinct geometries) the 4 rows without bounds are now `CONTAINED`, and the 122 existing bounds come out
again. Both routes use the same frozen pi and cap enclosures and return identical rationals on these rows;
this checks the decomposition, not the primitives (stage A17g2f checks them without shared code). The
matrices covered are the same (diagonal, 2x2 Jordan), and the engine has not been run on overlapping models
yet. It closes no gate above.

**Stage A17g2f** (analysis only, additive, [`engine/A17g2f_README.md`](engine/A17g2f_README.md)) checks the
area bounds of A17g2b and A17g2d against a reference that shares no transcendental code with the oracle.
A review had shown that the earlier second computation called the oracle's own pi and cap functions and
therefore tested only the decomposition. The new reference uses another arctangent identity for pi (proved
in Gaussian integers), an alternating series with exact partial sums, a half-angle reduction and a closed
form for a disk in any position against the domain; separately, a strip quadrature that uses no pi at all.
Oracle and reference meet in 122 of 122 rows; the erratum is confirmed without the oracle; both new
methods decide all 126 stored rows (0 violated), among them the four that had no area verdict, whose area
also lies inside bounds computed by another reviewer with a third method. This is agreement of
implementations, not a proof ([`engine/A17g2f_AUDIT.md`](engine/A17g2f_AUDIT.md)); it closes no gate
above.

**Stage A17g2g** (analysis only, additive, [`engine/A17g2g_README.md`](engine/A17g2g_README.md)) runs the
engine on matrices whose disks overlap, the case the A17g2b oracle could not decide cell by cell. An exact
reference decides whether a cell lies in the union of the disks. Seven models with a pre-registration pushed
before the held-out runs: 42 runs (33 distinct partitions), 0 certified cells contradict the reference, and
every engine interval contains the independently enclosed area. A corrected evaluation, in which a missing
or broken run can never help a hypothesis, gives the same seven verdicts. For the first time cells were found that the
engine leaves `UNKNOWN` although they are decidable: 3.8 % of the interval width. A later, post-hoc analysis
shows that every such cell inside the set has a certificate of the existing vector type; only the choice of
the vector is weak. The stage closes no gate above.

**Stage A17g2h** (additive, not the default, [`engine/A17g2h_README.md`](engine/A17g2h_README.md)) finds the
better vectors: floating point proposes, the exact leaf check decides, both delivered verifiers stay as they
are ([`docs/ADR-005`](docs/ADR-005_vector-choice-in-a-second-classifier.md)). In a registered comparison on 96
claims of eight new matrix families the interval is 23.6 % narrower at equal probes and never wider; for every
cell that stays open there is an exact proof that no constant vector certifies it. On coarse partitions there
is no gain, and CPU time rises by about 6 %. `a17g2h_run.py` searches, or upgrades an existing certificate.
The new search is not connected to jobs or workspaces; the stage closes no gate above.

**Stage A17g2j** (additive, not the default, [`engine/A17g2j_README.md`](engine/A17g2j_README.md)) plans the whole partition
with a cheap guess and proves only the cells of the plan ([`docs/ADR-007`](docs/ADR-007_planned-search-for-partitions.md)). In the third
registered round, on 160 claims of eight new matrix families, the interval is 16.9 % narrower than with the search of A17g2h and
never wider, with 23 % of its metered calls. Round 1 had falsified "never wider"; round 2 was inconclusive and showed that the vector
descent of A17g2h need not end. A second program gives a proven lower bound for the width of every sound partition of a claim: summed
over these claims at most 15.3 % of the rest can still be gained without more depth or more leaves. The stage closes no gate above.

**Stage A17g2k** (additive, advice only, [`engine/A17g2k_README.md`](engine/A17g2k_README.md)) answers which epsilon of a series to compute
next ([`docs/ADR-008`](docs/ADR-008_next-epsilon-by-forecast.md)). The planner of A17g2j foretells the cells of a run before
anything is proved, and the batch that is expected to help all epsilons most is chosen. On 384 registered decisions with matrices never run before
it reaches 99.8 % of the best possible gain; the width rule in use reaches 88.7 %, an average batch 82.6 %. After the runs a second program
proves, without trusting the forecast, how much any other batch could have brought at most: on these decisions the choice has at least 88 % of that. One of seven hypotheses,
"never below the average batch", was falsified by one decision. The advice starts nothing; the stage closes no gate above.

**Stage A17g4** (additive, an option, [`engine/A17g4_README.md`](engine/A17g4_README.md)) puts the planned search of A17g2j into jobs, workspaces, the
planner and the project ledger ([`docs/ADR-009`](docs/ADR-009_planned-search-as-a-profile.md)). `a17g4_profile.py run` in front of a delivered command starts it in
a directory derived from the delivered files with six short replacements; every digest is recorded, and the two profiles refuse each other's things. Five
registered rounds with 160 claims each and two samples of 400 random claims, with the limits of a job. The first round falsified "every plan completes", the fourth could not name why one
delivered plan had failed; after each of the first four the search was corrected, and the fifth was registered as the last. In it 160 of 160
plans complete, the interval is 64 % narrower at the same reservation, 44 % narrower than with three delivered epochs, and never wider; the verifiers need more time for it. But one of 400 random claims with very
long numbers was lost, so by its own registered rule the stage recommends nothing: the profile is an option. The stage closes no gate above.

**Stage A17g3b** ([candidate](engine/A17g3b_README.md), HOLD) tracks project limits and case starts.
The Git reader validates the state chain before recovery. A single start after recovery remains a test
objective. Use only for local evaluation with cooperating clients. A local anchor restored with the ledger
provides no rollback protection. A17g initialization still permits forks.

**Do not use A17g3**, its first version, which was merged before its corrections: there a case can begin twice after an ordinary push of an old
head and a restored copy, and a late result can replace the work of another client. `engine/test_a17g3b_erratum.py` shows both. The files stay as they
were merged (ADR-002).

## Quickstart

Linux x86-64 (the native libraries are ELF x86-64 and the audit worker reads `/proc`), Python 3.12+, no third-party packages:

```sh
git clone https://github.com/marcohost33-maker/cleangine.git
cd cleangine
(cd engine && sha256sum -c SHA256SUMS --quiet)   # delivered bytes unchanged
python -B scripts/run_suite.py                   # every test module in its own interpreter
python -B scripts/run_suite.py -O                # same, with assertions stripped
python -B scripts/run_suite.py -k a17            # only modules whose name contains "a17"
```

Three checks need more than the standard library and are not part of the suite. FLINT and the JSON schema:

```sh
python -m pip install --require-hashes --no-deps --only-binary :all: -r ci/optional_references.txt   # Python 3.13
python -B scripts/run_references.py              # FLINT and JSON schema; a skipped test fails here
```

The Tk consoles, with real widgets on a virtual screen (Tk and Pillow from the distribution):

```sh
sudo apt-get install xvfb python3-tk python3-pil python3-pil.imagetk
/usr/bin/python3 -B scripts/run_ui_smoke.py
```

And the proofs in Lean, see [`formal/README.md`](formal/README.md). All three have a CI job of their own.

## Tests

The stages were qualified one module (or one stage) at a time; the shipped logs never ran all modules in
one process. [`scripts/run_suite.py`](scripts/run_suite.py) therefore starts a fresh interpreter per
`engine/test_*.py` module and writes a per-test JSON report (`--report`). Every test that was loaded needs an outcome there. Until
2026-12-25 a test that failed inside `subTest` was missing from the report instead of being red; the numbers of tests below are
those of the tests that were loaded, so nothing was hidden in these runs (550 and 569 cannot be compared any more, their commits were squashed).

Measured on 2026-12-14 at commit `99120e7`, Docker `python:3.12-slim` on a laptop (8 logical CPUs):

| Run | Result |
|---|---|
| `run_suite.py`, Python 3.12, 26 modules | 497 tests: 487 pass, 7 host-bound, 2 skipped, **1 error** (load-sensitive, see below) |
| A17 modules alone, Python 3.12 / 3.13 | 109/109 pass / 108/109 pass (1 load-sensitive error) |
| one `unittest discover` process, Python 3.13 | 28 of 447 red (9 failures, 19 errors) -- cross-module interference plus load, **not** a supported mode |
| GitHub CI at `6352eb1` (ubuntu, 3.12 / 3.13 / 3.13 -O) | each: 497 tests, 488 pass, 7 host-bound, 2 skipped, **0 failures, 0 errors** |
| `test_a17f` alone, 3 repeats on the loaded laptop | 17/18, 18/18, 18/18 -- the one red test differed from the earlier one (load) |
| `run_suite.py` with stage A17g2, cloud container (Python 3.13.18, 4 CPUs), normal and `-O` | each: 27 modules, 522 tests, 514 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g2b, cloud container (Python 3.13.18, 4 CPUs), normal and `-O` | each: 28 modules, 550 tests, 542 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g2c, cloud container (Python 3.13.18, 4 CPUs), normal and `-O` | each: 29 modules, 569 tests, 561 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g2d, cloud container (Python 3.13.18, 4 CPUs), normal and `-O` | each: 30 modules, 610 tests, 602 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g2f, cloud container (Python 3.13.18, 4 CPUs), normal and `-O` | each: 31 modules, 661 tests, 653 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g2g, cloud container (Python 3.13.18, 4 CPUs), normal and `-O` | each: 35 modules, 785 tests, 777 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g2h, cloud container (Python 3.13.18, 4 CPUs), normal and `-O` | each: 37 modules, 839 tests, 831 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g3 at `5af873d` (before the corrections), cloud container (Python 3.13.18, 4 CPUs), normal and `-O` | each: 39 modules, 930 tests, 922 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with the corrected stage A17g3, Docker on a loaded laptop (Python 3.13), in three parts, `-O` | 39 modules, 950 tests: 940 pass, 7 host-bound, 2 skipped, **1 error** (`test_a17f`, load-sensitive, see below; run again alone, another test of the module was red) |
| the same, normal | 950 tests: 936 pass, 7 host-bound, 2 skipped, **5 red** (one each in `test_a17d`, `test_a17g`, `test_a17g2`, `test_a17g2c`, `test_a17g3`; the first four modules pass alone). Two earlier runs of the A17g3 part stopped while the source record was being built (`STEP_NOT_ALLOWED`) |
| GitHub CI at `9eca41b`, the corrected stage (ubuntu, 3.12 / 3.13 / 3.13 -O) | each: 39 modules, 950 tests, 941 pass, 7 host-bound, 2 skipped, **0 failures, 0 errors** |
| `run_suite.py` with the later A17g3b, still as A17g3, after the fourth look (`263ed8d`), cloud container (Python 3.13, 4 CPUs), in three parts side by side, normal and `-O` | each: 39 modules, 971 tests, 963 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| GitHub CI at `a44d5b5` (ubuntu, 3.12 / 3.13 / 3.13 -O) | each: 39 modules, 971 tests, 962 pass, 7 host-bound, 2 skipped, **0 failures, 0 errors** |
| GitHub CI at `c389091`, with the held folder and SHA-256 servers (ubuntu, 3.12 / 3.13 / 3.13 -O) | each: 39 modules, 1004 tests, 995 pass, 7 host-bound, 2 skipped, **0 failures, 0 errors**; FLINT, JSON schema and the proofs in Lean green in jobs of their own |
| `run_suite.py` with stage A17g3b (`69f9e7c`), cloud container (Python 3.13, 4 CPUs), in three parts side by side, normal and `-O` | each: 42 modules, 1127 tests, 1119 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g2j, cloud container (Python 3.13, 4 CPUs), in three parts side by side, normal and `-O` | each: 44 modules, 1188 tests, 1180 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| `run_suite.py` with stage A17g2k, cloud container (Python 3.13, 4 CPUs), in three parts side by side, normal and `-O` | each: 48 modules, 1251 tests, 1243 pass, 7 host-bound, 1 skipped, **0 failures, 0 errors** |
| GitHub CI at `69f9e7c` (ubuntu, 3.12 / 3.13 / 3.13 -O) | each: 42 modules, 1127 tests, 1118 pass, 7 host-bound, 2 skipped, **0 failures, 0 errors**; all other jobs green |

**Host-bound tests.** Seven `test_a15b` replays check archived jobs whose recorded `runtime_identity()`
(Python version, machine, path and SHA-256 of the system `libgmp`, hashes of the native libraries) belongs to
the host that produced them. On any other host they fail closed with `RUNTIME_IDENTITY`, by design. They are
listed in [`ci/host_bound_tests.txt`](ci/host_bound_tests.txt); `run_suite.py` counts them as `HOST_BOUND`
only if the failure names that marker, otherwise as a real failure.

**Load-sensitive tests.** Worker operations run under wall-clock budgets (for example a query: 2 s CPU,
5 s wall). Under CPU starvation an operation ends `FAILED` instead of `COMMITTED`, and resume tests then stop
with `OPERATION_NOT_COMMITTED` / `STEP_NOT_ALLOWED`. Reproduced deliberately: `test_a17d` passes 12/12
unthrottled and fails 2/12 under `docker run --cpus=0.25`. Treat a red resume test on a loaded machine as
unproven until it is rerun alone; making these budgets load-independent is open work.

A single region proof (A6 profile) and its independent verification:

```sh
python -B grid_generate.py examples/companion-8.json 3 > cert.json
python -B grid_verify.py   examples/companion-8.json cert.json
```

Stage-specific workflows (workspace ledger, resume, transfer, adaptive design) are documented in the stage
READMEs: [`A17d`](engine/A17d_README.md), [`A17e`](engine/A17e_README.md), [`A17f`](engine/A17f_README.md),
[`A17g`](engine/A17g_README.md), [`A17g3b`](engine/A17g3b_README.md), [`A17g4`](engine/A17g4_README.md). Benchmark scripts regenerate measurement files: run them in a working copy.

## Repository layout

```
engine/              A3 ... A17g, byte-identical delivery (code, tests, examples, proofs, logs, audits)
  SHA256SUMS         manifest over all 693 delivered files
  A17g2_SHA256SUMS   manifest of the additive stage A17g2 (docs/ADR-002)
  A17g2b_SHA256SUMS  manifest of the additive stage A17g2b
  A17g2c_SHA256SUMS  manifest of the additive stage A17g2c
  A17g2d_SHA256SUMS  manifest of the additive stage A17g2d
  A17g2e_SHA256SUMS  manifest of the additive stage A17g2e
  A17g2f_SHA256SUMS  manifest of the additive stage A17g2f
  A17g2g_SHA256SUMS  manifest of the additive stage A17g2g
  A17g2h_SHA256SUMS  manifest of the additive stage A17g2h
  A17g2j_SHA256SUMS  manifest of the additive stage A17g2j
  A17g2k_SHA256SUMS  manifest of the additive stage A17g2k
  A17g3_SHA256SUMS   manifest of the additive stage A17g3 (superseded)
  A17g3b_SHA256SUMS  manifest of the additive stage A17g3b
  A17g4_SHA256SUMS   manifest of the additive stage A17g4
  A*_README.md       per-stage documentation
  A*_AUDIT.md        per-stage audit and falsification notes
  A*_PR_NR.tsv       positive and negative results per stage
  CG_*.tsv           formula, method and compliance registers
formal/              proofs in Lean, how to run them, the record of the last run
docs/ADR-001_...     why the delivery is kept byte-identical
docs/ADR-002_...     how a later stage adds files: its own pinned manifest
docs/ADR-003_...     how a frozen, measured or pre-registered stage is corrected
docs/ADR-004_...     proposed: capped single-epoch profile in the A17g planner
docs/ADR-005_...     better vectors in a second search, accepted for the partition certificate
docs/ADR-006_...     accepted: single-use activation and a project-wide resource contract (A17g3, A17g3b)
docs/ADR-007_...     a planned search and a proven bound for the partition certificate (A17g2j)
docs/ADR-008_...     which epsilon to compute next, chosen by forecast (A17g2k)
docs/ADR-009_...     proposed: the planned search in jobs and workspaces, as a profile of its own (A17g4)
docs/registers/      the rest of the formula and method register (F32-F54, M21-M41, M84, M86), the 28 controls and their topics
docs/models/         small checked models behind design documents, no engine code
docs/ROADMAP.md      report priorities against the repository state
scripts/run_suite.py one interpreter per test module, per-test report, host-bound classification
ci/                  host_bound_tests.txt, engine_manifest.sha256, stage_manifests.sha256,
                     native_rebuild.sh + native_buildinfo.txt
.github/workflows/   CI: manifest check, byte-identical native rebuild, run_suite.py on Linux (3.12, 3.13, 3.13 -O),
                     FLINT and JSON schema, the Tk consoles, the proofs in Lean
```

## Lineage

| Stage | Focus |
|---|---|
| A1 ... A5 | exact cell classification, Bernstein bounds, fixed-policy Pareto DP |
| A6 ... A9 | polynomial and coupled region certificates, rational basis recovery |
| A10 ... A14 | integer arithmetic, native micro-benchmarks, norms, checker/gate/qualification |
| A15 ... A16d | cache, replay, crash recovery, authority and query workers |
| A17 ... A17c | Studio GUI, experiments, sweeps, transfer reports |
| A17d | authenticated workspace ledger, reserve-before-perform |
| A17e | exact perturbation transfer, detached replay, proof export |
| A17f | resume at durable operation boundaries |
| A17g | strict execution-profile binding, adaptive Pareto planner, round comparison |
| A17g2 | pre-registered profile study, midpoint repeat, transfer-aware objective (prototype, analysis only) |
| A17g2b | analytic oracle for certified cells, measurement read-back, reaudit of review round R6 (analysis only) |
| A17g2c | exact arithmetic demand per role, cost model per probe, pre-registered test of the capped single-epoch rule (analysis only) |
| A17g2d | calibrated cost model (leave-one-family-out envelope), second pre-registered test on unseen families, erratum for the A17g2b area bounds (analysis only) |
| A17g2e | rational area bounds for clipped and overlapping disks, remaining A17g2b area rows (analysis only) |
| A17g2f | area reference without shared transcendental code (second pi identity, exact alternating series, disk-in-rectangle closed form, pi-free strip quadrature); four rows without a verdict decided (analysis only) |
| A17g2g | exact cell reference and closed-form area for overlapping disks, pre-registered engine study, decision whether any vector certifies a cell (analysis only) |
| A17g2h | better vectors for the partition search with exact exclusions, upgrade of existing certificates, bounded runner, registered comparison with the delivered search |
| A17g2j | planned partition search: a guess plans, only the plan is proved; proven lower bound for every sound partition; three registered rounds, one of them with a falsified hypothesis |
| A17g2k | which epsilon next: a forecast of the cells of a run, every batch tried, advice with exact replay; registered comparison of four rules with one falsified hypothesis |
| A17g3 | project ledger, first version; superseded by A17g3b, do not use |
| A17g3b | project ledger: single-use activation, fixed project limits, Git state continuity under review (HOLD); erratum for A17g3 |
| A17g4 | the planned search in jobs, workspaces and projects as a derived profile; a search that ends before the calls or seconds of a job run out; five registered rounds with three falsified hypotheses in two of them, and twice 400 random claims over all allowed inputs |

## Limits worth knowing

- The worker runner trusts local workers; it is not a sandbox.
- Keys and pins are the operator's responsibility; old APIs remain callable.
- The planner's objective is an **opportunity proxy** (sum of interval widths), not expected information gain;
  in the recorded real adaptive case the gain was zero. A17g2 traced that zero to the 9-probe profile (the
  same candidate gains 9 of 18 at 17 probes) and showed that the sum is not additive over coupled candidates.
- A profile with several epochs does not improve a result; epochs keep one operation below its caps. A deep
  single epoch can fail at the arithmetic cap, and failed reservations are not refunded.
- Archive integrity is not authenticity.

## Citation

See [`CITATION.cff`](CITATION.cff).

## Licence

Apache-2.0, see [`LICENSE`](LICENSE). © 2026 Coworker Research / Coworkerz.
