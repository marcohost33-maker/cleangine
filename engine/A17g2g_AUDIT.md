# A17g2g audit and falsification notes

## Claims under test

1. "The certified cells of the engine are correct on models whose disks overlap." Not falsified
   in 42 registered runs (H1, H2).
2. "The engine can certify cells that lie in the union and in no single disk." This was the
   working assumption when the stage was planned. **Falsified during exploration** and then by
   reading `cg_generate.schur`; the registered hypothesis H3 is its negation and was not
   falsified (0 of 246 certified INSIDE cells; 124 different boxes).
3. "A17g2b found no certification slack, so the resolution model only has to describe where the
   search splits" (roadmap, item 3). **Falsified for direct sums**: 3.8 % of the engine width
   over the 33 distinct partitions is area the reference decides on the same leaves; on models with a Jordan
   block 6.2 to 7.6 %.
4. "For sums with a Jordan block nothing comparable to the pair witness is available" (first draft
   of the README). **Falsified by the post-hoc analysis**: every INSIDE slack cell there has a
   vector certificate.

## Errors made and corrected while building the stage

- **Depth-first search would have made `cover` incomplete.** The first version used a stack.
  A box that is open only near a cusp is then followed along its covered boundary pieces, and a
  three-disk test with positive common area returned "undecided" at 4096 boxes. Both searches
  are breadth first now; the completeness argument in the module header needs that order.
  Tests: `test_the_search_is_breadth_first`, `test_limit_counts_examined_boxes`.
- **A symmetric model on a symmetric domain shows nothing.** The first exploration model had its
  lens axis on a grid line of the bisection, so no cell could straddle it and no joint cell
  appeared at any profile. The registered domains place the axis off the dyadic grid of the
  domain. This is a choice of design made before the held-out runs and it favours finding joint
  cells; H4 says "at least one run", not a rate.
- **Wrong expectations in the first test draft** (nine failures): a disk leaving the test
  domain, an irrational centre distance in a "known value", a box whose top edge left the
  union, and the belief that three circles through one point are always undecidable for
  `common_area_zero`. They are decided when the common point becomes a corner of the bisection
  (each box with that corner meets one disk in measure zero only), and undecided when it never
  does; both cases are tests now.
- **One label in the module header.** The header of `a17g2g_union.py` marks both `cover` and
  `lens_union` with CG-F87. In the register the cover decision is the method CG-M64 and CG-F87
  is the lens formula. The header is left as it is because the digest of the module is part of
  the registration.

## Errors found in a second review, after the held-out runs

- **Runs were counted as if they were different results.** 42 runs hold 33 distinct partitions, so
  sums over runs count some cells twice or three times. The registered summary stays as registered;
  all documents give the distinct figures too, and
  `test_forty_two_runs_are_thirty_three_partitions` recomputes them. The 63 runs quoted below are
  runs, not distinct partitions either.
- **The review claim on the CG-F82 mutant had been dismissed too broadly**; see the corrected table
  row below.
- **Exploration that was not disclosed.** Before the stored exploration there were ad hoc engine
  pilots: diag(-1/2, 1/2) on [-2, 2]^2 at eps 1 and 3/4, diag(-15/16, 15/16) on four domains, and
  the A17g2b model diag(-2, 1) at eps 3/4. The remark on symmetric domains comes from these pilots,
  not from the stored file. The zoomed domain of model H6 was changed before the registration after
  its reference area had been seen (no engine output). No registered model was run before the
  registration.
- **Not every hypothesis was a risky one.** H3 follows from the code, H6 holds by construction, H2
  largely follows from H1, and two zoomed domains are fully covered by the union. The README says so.

## Post-hoc analysis of the vector certificates

`a17g2g_ceiling.py` was written after all of the above. Its status is explanation, not registered
evidence. What protects its answers:

- each answer carries a rational witness checked by the delivered `check_leaf` or `point_pd`; the
  floating-point search can only lose an answer (`test_a_bad_proposal_costs_an_answer_never_a_wrong_one`);
- CG-F89 and the corner identity of CG-F90 are tested as exact rational identities with code that
  does not use the engine;
- against the union reference and the delivered classifier, 4 380 random boxes on direct sums and
  792 on dense matrices gave no contradiction (ad hoc sweep before the last search step was added;
  a smaller sweep is in the tests, a seeded one with 480 boxes is stored).

A code review of the pull request found three defects in this module. None changed a stored answer:
the result file was regenerated and differs only by the new field `skipped_runs`.

- UNDECIDED where three eigenvalues meet, for example three disks with a common point, because only
  two eigenvectors were mixed. The span of all nearly lowest eigenvectors is searched now. A sweep
  aimed at such boxes then still left 11 of 2 185 open (weights too coarse, axis-parallel steps stuck
  at kinks); random directions closed them: 0 of 3 126.
- Absolute thresholds in the eigenvalue routine made small problems undecidable (scale 1e-8). They
  are relative now; scales 1e-8, 1 and 1e6 give the same answers.
- Held-out files with incomplete or unanalysed runs made the script fail. Such runs are skipped and
  counted.

The review also found that `a17g2g_study.py` would lose finished runs if a reference computation
failed late in a series. That file is part of the registration and is not changed (NR13).

A second automated review (2026-12-22) had two findings, both confirmed:

- The 173 certified cells of the 33 distinct partitions had been called distinct. They are 124
  different boxes; partitions share boxes. The 9 witness cells are 9 different boxes.
- The registered rule for H5 counts leaves that `check_leaf` rejects. In `a17g2g_study.witnesses` that
  counter cannot rise, because `check_leaf` raises FALSE_VECTOR and only UNION_WITNESS_REJECTED is
  caught. A rejection would turn the run into an analysis error and remove it from the evaluation.
  The held-out file has 42 analysed runs and no analysis error, so none was hidden and the verdict on
  H5 stands. The file is registered and not changed (NR14); a test shows the behaviour.

At first this weakness was only written down. ADR-003 asks for more in class A (analysis of stored
rows): a corrected analysis beside the registered one. `a17g2g_recheck.py` is that analysis. Checking
the whole class and not only H5 showed that no registered rule reacts to a run that is missing, broken
off or not analysed. The corrected rules do, for every hypothesis. All seven verdicts are unchanged on
the stored data. A first draft of the module lost a counterexample if the same run had a second fault;
a test now covers that. The next automated review found the same class once more: a reported interval
that disagrees with its cells was only noted, even if it missed the reference. Cells and reported
interval are now judged separately, also when the cells cannot be read. A further review found that the
module stopped on exactly the runs it is meant to recover, because the registered runner drops the field
`witness` when an analysis raises. The tests had only altered stored rows; they now also use the output of
one real run with a forced bad leaf, and remove every field of a run in turn. Claims and references are
bound to the design. The opposite error was found next: a cover search that ends at its limit
(UNDECIDED) counted as a conflict, and a run with a foreign claim could support an existence claim. Now
an undecided class refutes nothing, a foreign claim gives no facts, a reference with exchanged bounds is
a problem and no counterexample, and an existence claim needs an example from a run read in full. The
decision rule is compared with an enumeration of all completions of the withheld runs, 3456 patterns: it
gives a verdict only if every completion agrees. The registered evaluations of A17g2c and A17g2d do not have the weakness: they
count their 7 and 10 failed runs as evidence.

CodeQL reports the file mode 0o644 of the study output (`a17g2g_study.py`, line 269). This is the
alert that ADR-003 already classifies for A17g2b and A17g2c (public, non-secret output, opened with
`O_EXCL`): dismissed there with that reason, and the alert itself is an owner action.

The completeness statement for n >= 3 rests on the convexity of the joint numerical range of three
Hermitian matrices, credited to Au-Yeung and Poon (1979). It was seen in search excerpts of later
papers; the original was not read. No stored answer depends on it.

## Independent checks of the reference

| what | against what | result |
|---|---|---|
| disk model of direct sums (CG-F86, CG-F57) | `cg_verify.point_pd`, the exact positive-definiteness test of the Gram matrix; 169 grid points for each of the 10 models | equal at every point, inside and outside points present for every model |
| classes | the A17g2b oracle on 600 random boxes | same class where the oracle decides; its UNRESOLVED split into INSIDE_JOINT and CROSSING |
| classes | sampling 81 rational points per box on 400 random boxes | no contradiction; every OPEN answer carries a point of the box outside all disks |
| cover decision | `pair_witness`, an algebraic certificate that shares no code with it; 600 random boxes | every box with a witness is INSIDE_ONE or INSIDE_JOINT; every INSIDE_ONE box has a witness |
| closed form | itself with the other set of primitives; the A17g2e strip enclosure; the A17g2f slices | all meet on 7 held-out and 3 exploration geometries and in the unit tests |
| closed form | literature values: two unit disks at distance 1 give 4 pi/3 + sqrt(3)/2; the general overlap formula with arc cosines for five pairs of radii | agree to 1e-11 (float comparison of an exact enclosure) |
| stored results | recomputation from the stored claims and cells | audit, verdicts, witnesses, summary and hypothesis verdicts identical for 63 runs |
| engine run | one exploration run repeated inside the test suite | same cells, interval, audit, verdicts and witness as stored |

The comparison with the strip enclosures has teeth: a wrong radical line, a dropped pair term, a
skipped triple test and a wrong cap in either set of primitives each leave the strip enclosure
(`test_the_comparison_has_teeth`).

## Mutation and guard removal

Single-token mutants (comparison moved by one, `+`/`-`, `*`/`+`, `and`/`or`, `min`/`max`,
`any`/`all`, `==`/`!=`, dropped `not`, `/ 2` to `/ 3`, `F(0)` to `F(1)`), one at a time, each in
a copy of the directory, run against `test_a17g2g`.

`a17g2g_union.py`: 244 mutants, 212 caught, 32 survived. Of the 32, 19 change only docstring
text. 13 are equivalent or defensive, each for a stated reason:
`elif s > 0` after `s == 0` was handled (1); `s >= 0` where `s == 0` already fails the product
test (2, `_apart` and `_within`); `min` to `max` in the choice of the bounding disk, any of the
three disks bounds the common part (1); `t >= 0` at t = 0, where both branches enclose half the
disk (1); the post-condition `UNION_LENS_GEOMETRY`, unreachable for inputs that passed `_apart`
and `_within` (3); `s < 0` at s = 0, which the next test rejects anyway (1); a wider neighbour
set, which only adds triple tests that return True (1); `k > j` for an index that is never equal
(1); the post-condition `UNION_LENS_ORDER` (2).

`a17g2g_study.py`: the two tests that bind the file digest were left out of the sweep, because
they fail on every mutant. 109 mutants, 84 caught, 25 survived; all 25 change label, hypothesis
or rule text, which the digest in the registration protects and no behaviour test reads.

Guard removal (each `need(...)` replaced by a no-op, one at a time): 14 of 14 detected in
`a17g2g_union.py`, 7 of 7 in `a17g2g_study.py`.

The first sweep left 60 survivors in the union module; 28 of them were real gaps in the tests
(domain edges on each side, off-axis centres, limit boundaries, a weight interval of one point,
the interval arithmetic of `audit` with OUTSIDE cells). The tests were extended before the
registration was written; the module did not have to change.

## Review input of 2026-12-21 checked against the repository

A review round of 2026-12-21 (another reviewer, own reimplementation, repository bytes marked
unverified by that reviewer) made three statements about earlier stages. Each was checked here
against the bytes.

| statement | check | result |
|---|---|---|
| The surviving mutant of CG-F82 in the first version of A17g2f (lower power rounded up) is not equivalent: 2310 soundness breaks on coarse grids, witness x = 1/3, q = 6 gives 21/64 > atan(1/3) | The first version (commit 4bbb1da) was fetched and mutated. Two grids: 10 695 pairs, and the reviewer's grid of 17 108 pairs (a/b with b = 2..59, 2x^2 <= 1, q = 2..15; 10 738 after reduction) | **Partly confirmed.** The witness and the point are right: a lower bound that is rounded up gives 21/64 there, and x - x^3/3 + x^5/5 < 21/64 refutes it exactly. On the repository bytes the single mutant is masked by the rounding of each term: 0 breaks on both grids, 19/64 at the witness. With both lines mutated it gives 21/64 and breaks (3 570 and 4 546 pairs). The count 2310 was not reproduced by any of four variants. In the merged code (exact partial sums since c2579be) rounding the returned sum up gives 21/64 as well; a test asserts this. An earlier draft of this table called 21/64 "correct as such"; that was wrong. |
| Coarse grids expose rounding faults that fine grids hide (method) | The merged tests already compare at q = 1..50; this stage adds an exact nesting test over grids and shows that swapped rounding directions are caught at every coarse grid tried | **Adopted** as `test_gregory_bounds_nest_over_grids_exactly` and `test_a_rounding_fault_is_caught_on_a_coarse_grid` (no floating point) |
| Before A17g2e is pushed, the absolute tolerance of its test and two wordings in its audit must change | Read against main at a91fb8f | **Already done in the merged version**: the tolerance is capped relative to the area, tiny disks are tested in three positions, the audit gives measured counts |
| The identity of CG-F81 is due to Størmer (1896) | Web search, 2026-12-22 | **Secondary evidence only.** A later review of 2026-12-22 reports an encyclopedia entry under his name with the coefficients 6, 2, 1; the page and the original were not reachable from here. The register keeps the identity with its proof and without a name. |
| (8+i)^6 (57+i)^2 (239+i) = 2 * 5^9 * 13^5 * (1+i) (factorization quoted in working notes; corrected by the review of 2026-12-22) | Integer arithmetic; search of the repository | The correct factor is 150837781250 = 2 * 5^6 * 13^6. The wrong factorization never was in this repository; `gaussian_identity` returns the product itself. A test asserts it. |

`a17g2g_ceiling.py` (guard removal included): 164 mutants, 142 caught, 22 survived. 12 are in
docstrings. 10 change nothing an answer depends on: convergence thresholds and ties (6), the sign
convention of a rotation at 0 (1), surplus start weights that are ignored (1), and the length or
sign of random steps (2). The first sweep had left 8 real gaps in the tests (centre of the cell,
limit boundary, labels, mixed argument types, last mixture), which are closed. A later sweep showed
that a start grid in the cluster search had no effect on any answer; it was removed.

`a17g2g_recheck.py` (guard removal included): 65 mutants, 59 caught, 6 survived, all 6 in docstrings.
The digest comparison was left out of the sweep, because it fails on every mutant.

## Limits

- One host, single runs, seven models. The registration fixes design and analysis code, it does
  not make the sample larger.
- The domains were chosen so that joint cells can occur (see above). The shares of slack are
  properties of these models and domains, not estimates for other matrices.
- `cover` is complete only up to contacts of measure zero; it then answers UNDECIDED. No
  held-out or exploration cell was UNDECIDED. A constructed case is in the tests.
- The exact reference covers direct sums of 1x1 and real 2x2 Jordan blocks. A triangular 2x2
  block with two eigenvalues, a 3x3 Jordan block or any coupling between blocks is refused.
- The source for the direct-sum rule is the standard remark that the singular values of a block
  diagonal matrix are those of its blocks; it is tested here, not cited as a theorem with a
  page number.
