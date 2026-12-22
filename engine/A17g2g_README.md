# A17g2g: engine cells against unions of overlapping disks

Status: analysis only, additive (docs/ADR-002), RELEASE HOLD. No delivered or frozen file
changed, no ledger rule changed, nothing authorized. It closes no gate of
`A17g_RELEASE_GATES.json`.

## Why

The roadmap listed one missing piece for the area reference: "an engine study on models with
overlapping disks". Every engine run audited so far (A17g2b, 120 runs) used matrices whose
pseudospectrum is one disk or several disks that do not overlap. For overlapping disks the
A17g2b oracle has a class it cannot decide, `UNRESOLVED`: a box that meets the union, lies in no
single disk and has no corner outside. A cell of that kind could be certified INSIDE by the
engine and nothing could confirm or refute it. A17g2e and A17g2f enclose the *area* of such
unions; they say nothing about single cells.

## What this stage adds

`a17g2g_union.py`, exact rational arithmetic only:

| function | what it decides | how |
|---|---|---|
| `disks` | the disks whose union is the closed pseudospectrum, for block diagonal matrices with 1x1 blocks and 2x2 blocks `[[a, b], [0, a]]`, b real (CG-F86) | singular values of a direct sum are those of the blocks; refuses every other matrix |
| `cover` | is a closed box inside the closed union: COVERED, OPEN with a rational point of the box outside every disk, or UNDECIDED (CG-M64) | breadth-first bisection; a piece is done when its four corners lie in one disk |
| `classify`, `audit` | every certified cell: INSIDE_ONE, INSIDE_JOINT, OUTSIDE, TOUCH, CROSSING, UNDECIDED; violations; UNKNOWN area by class (CG-M65) | the classes of A17g2b, with UNRESOLVED split by `cover` |
| `lens_union` | closed form of the area of a union whose disks overlap in pairs only (CG-F87) | inclusion-exclusion with pair terms; each overlap is two circular caps at the radical line; computed with two sets of primitives that share no code (A17g2b and A17g2f) |
| `pair_witness` | a rational vector on two eigenvectors of a diagonal matrix that certifies a box INSIDE (CG-F88), a candidate certificate | four linear inequalities in one weight; the leaf is checked by `cg_verify.check_leaf` |

`a17g2g_ceiling.py`, added **after** the held-out runs were analysed (post-hoc, no engine run, no
registered hypothesis): for any matrix and any box it searches for a vector that certifies the box
INSIDE or for a point that proves there is none. Either answer carries an exact witness; if the
search finds neither it says UNDECIDED (CG-F89, CG-F90, CG-M68).

`a17g2g_recheck.py`, also post-hoc: the seven hypotheses decided again from the stored cells, with
missing evidence never counting in favour of a hypothesis (CG-M70).

`a17g2g_study.py` runs the engine through the delivered path on such models and applies all of
the above to every run.

## The study

Exploration on three models declared exploration-only (21 runs, `A17g2g_EXPLORATION.json`), then
a registration of seven other models, three profiles, seven hypotheses with decision rules, and
the digests of the analysis code (`A17g2g_PREREGISTRATION.json`). The registration was pushed as
commit `cc33483` (2026-12-22T01:27:08Z); the held-out runs started at 01:27:14Z and are commit
`c417ff6`. The runner refuses to start if the design or the code differs from the registration.

Held-out: 7 models (two, three and four eigenvalues; thin and thick lenses, a chain, three disks
around an uncovered middle, a disk inside a Jordan disk, unequal radii, two Jordan blocks), each
on a domain that contains all disks and on a zoomed domain, at profiles 1x33, 1x129, 3x129.
42 runs, 42 complete, 2 to 52 leaves.

**The 42 runs are 33 different partitions.** A larger profile often returns the same cells: all
seven zoomed domains give one partition at 1x129 and 3x129, two of them also at 1x33. Sums over
runs count those cells again. Different partitions can still share single boxes. The registered
summary and the table below are per run, as registered; the distinct figures follow it and are the
ones to quote.

| hypothesis | registered rule | result |
|---|---|---|
| H1 soundness | falsified by one certified cell that contradicts the reference | **not falsified**: 0 violations, 0 undecided cells |
| H2 area | falsified by an engine interval that misses a rigorous enclosure, or two enclosures that miss each other | **not falsified**: 42 of 42 intervals contain the strip enclosure and the slices; 21 of 21 contain both closed forms (the other 21 domains cut a disk: not supported); 14 of 14 references consistent |
| H3 block-local certificates | falsified by one certified INSIDE cell that lies in no single disk | **not falsified**: 246 certified INSIDE cells over the runs, 173 over the distinct partitions, 124 different boxes; all in one disk |
| H4 slack exists | falsified if no run leaves such a cell UNKNOWN | **not falsified**: 11 of 42 runs, area 243/64 (8 of 33 distinct partitions, 237/64) |
| H5 pair witness is sound | falsified by a leaf that `check_leaf` rejects or that contradicts the class of its cell | **not falsified**: 15 leaves (9 distinct), 0 rejected, 0 conflicts; confirmed by the corrected evaluation below |
| H6 diagonal classifier exact for single disks | falsified by a diagonal run with UNKNOWN area in one disk or disjoint from the union | **not falsified**: 0 in 24 runs |
| H7 slack on sums with a Jordan block | falsified if no such run leaves a decidable cell UNKNOWN | **not falsified**: 175/32 in one disk, 59/32 disjoint, 18 runs |

**Deviation from the registration (ADR-003, class A, found by a review after the held-out runs).** The
registered evaluation could lose bad news in two ways: a witness leaf that the leaf check rejects
raises an error and removes its run instead of falsifying H5, and a run that breaks off is listed
but weakens no verdict (NR14). `a17g2g_recheck.py` therefore decides all seven hypotheses again
from the stored cells, without an engine run and with the registered falsifiers, but so that a
missing run never helps: H1, H2, H3, H5 and H6 need every planned run, H4 and H7 need one example.
Result (`A17g2g_RECHECK.json`): 42 of 42 planned runs read in full, 0 rejected leaves, and **all
seven verdicts are the same**.

"Not falsified" is the strongest word used here. Seven models on one host are not a proof.

How much each test could have failed differs. H1, H2 (interval against area) and H4, H7 are
empirical. H3 can be read off the code of `cg_generate.schur` for a block diagonal matrix, H6
holds by construction (the DIAGONAL method uses the same exact distance test as the reference),
and H2 follows largely from H1. They are regression checks of the implementation rather than risky
predictions. The zoomed domains of H3 and H7 lie completely inside the union, so they test
the certificates of INSIDE cells only.

## What was found

**The delivered generator cannot certify a cell that lies in the union and in no single disk.**
`cg_generate.schur` returns the first non-positive pivot of the Gram matrix; for a block diagonal
matrix that vector lives in one block. A vector of one block certifies a disk inside the
pseudospectrum of that block. Such cells stay UNKNOWN until the search has cut them into pieces
that each fit into one disk. This is not an error: the certificates are sound (H1), and the
receipt claims optimality only "for the audited fixed policy".

**Certification slack exists and is measured for the first time.** A17g2b found none on its
models: every UNKNOWN cell there crossed or touched the boundary. Here, over the 33 distinct
partitions (per run, as registered, in the last column):

| | area | share of the engine width | 42 runs |
|---|---|---|---|
| engine width (upper minus lower bound) | 73679/256 | 100 % | 73859/256 |
| UNKNOWN cells that lie in the union, in no single disk (INSIDE_JOINT) | 237/64 | 1.3 % | 243/64 |
| UNKNOWN cells that lie in one disk (INSIDE_ONE; models with a Jordan block only) | 347/64 | 1.9 % | 175/32 |
| UNKNOWN cells disjoint from the union (OUTSIDE; models with a Jordan block only) | 59/32 | 0.6 % | 59/32 |
| width with every such cell decided, same leaves | 70871/256 | 96.2 % | 71015/256 |

By model, distinct partitions:

| model | partitions | engine width | ideal width | INSIDE_JOINT | INSIDE_ONE | OUTSIDE | slack |
|---|---|---|---|---|---|---|---|
| H1 thin pair diag(0, 7/4) | 5 | 3563/128 | 3499/128 | 1/2 | 0 | 0 | 1.8 % |
| H2 thick pair diag(-1, 1/2) | 5 | 3331/128 | 3329/128 | 1/64 | 0 | 0 | 0.1 % |
| H3 chain diag(-3/2, 0, 3/2) | 4 | 585/16 | 585/16 | 0 | 0 | 0 | 0.0 % |
| H4 triangle with hole | 5 | 11087/256 | 11071/256 | 1/16 | 0 | 0 | 0.1 % |
| H5 nested J(0;3) + (1/2) | 5 | 3599/64 | 831/16 | 0 | 275/64 | 0 | 7.6 % |
| H6 unequal J(-1;5/4) + (1) | 5 | 2933/64 | 43 | 11/16 | 71/64 | 33/32 | 6.2 % |
| H7 two Jordan blocks | 4 | 3329/64 | 195/4 | 39/16 | 1/64 | 13/16 | 6.3 % |

So the resolution model of the roadmap (item 3) has to treat two things separately: where the
search splits, and, for matrices that are not diagonal, how sharp the certificate is. On
diagonal models the second term is the joint cells alone and stays small (0 to 1.8 %).

**A sharper certificate exists for the diagonal case and the delivered leaf check already accepts
it.** For a diagonal matrix and `v = s e_i + t e_j`,
`|(zI - A) v|^2 = s^2 |z - l_i|^2 + t^2 |z - l_j|^2`. With `p = s^2 / (s^2 + t^2)` the vector
certifies every z with `p g_i(z) + (1 - p) g_j(z) <= 0`, `g_k(z) = |z - l_k|^2 - eps^2`; that set
is a disk through the two cusps of the lens. A box is inside it iff its four corners are, which
is four linear inequalities in p. On the held-out diagonal models `pair_witness` returned a leaf
for every UNKNOWN joint cell (9 distinct; 15 counted per run, area 43/64), each accepted by `cg_verify.check_leaf` and
each of class INSIDE_JOINT by the independent subdivision. The vectors are small: (1, 1) in 7
distinct cells, (3/4, 1) in 2. A whole certificate with such a leaf is still rejected
(`POLICY_MISMATCH`): the verifier requires the tag of the fixed classifier
`DIAGONAL_JORDAN_VECTOR_AFFINE_BERNSTEIN_V1`. Using the witness therefore needs a new classifier
version, which is an owner decision and not part of this stage. Not every joint box has a pair
witness (a long box across the lens has none; subdivision decides it).

**The INSIDE slack is the choice of the vector, not the kind of certificate** (post-hoc,
`A17g2g_CEILING.json`). One vector certifies one disk of radius at most eps, centred in the
numerical range (CG-F89). Weighting the corners of a box gives an exact obstruction: one point p of
the box with `sigma_min(p - A)^2 + s(p) > eps^2` excludes every vector, `s(p)` being the variance of
the corners with mean p (CG-F90). For n >= 3 this obstruction is complete, because the joint
numerical range of three Hermitian matrices is convex there. So for each cell either a rational
vector or a rational point settles the question, and the delivered `check_leaf` and `point_pd`
check both.

| slack cells of the distinct partitions, each box once | cells | a vector exists | lowest eigenvector at the centre is enough | best mix of the two lowest at the centre is enough |
|---|---|---|---|---|
| INSIDE_ONE | 11 | 11 | 11 | 11 |
| INSIDE_JOINT | 15 | 15 | 0 | 11 |

This includes all cells of the models with Jordan blocks. The generator misses them because
`schur` returns the first direction with a non-positive value, not the best one. The 4 OUTSIDE
cells need no new idea either: after one bisection the delivered classifier decides both halves.

The effect is not special to direct sums. On 480 random boxes for 80 random dense complex matrices
(n = 3, 4; fixed seed) the delivered classifier left 256 boxes UNKNOWN; 120 of them have a vector
certificate, 102 already from the lowest eigenvector at the centre, and for the other 136 it is
proved that none exists. These are drawn boxes, not leaves of an engine run, so 120 of 256 is no
forecast of a narrower interval. On the partitions measured here at most 3.8 % of the width can be
gained; the rest is boundary, which only splitting reduces.
[`docs/ADR-005`](../docs/ADR-005_vector-choice-in-a-second-classifier.md) proposes what a second
classifier version would change.

**Area.** The closed form agrees with both strip methods on all seven full domains (widths
about 2^-185 and 2^-241 against 10^-3), including the three disks with the uncovered middle
(the pair terms are exact there because no three disks share area, which `common_area_zero`
proves by subdivision) and the nested and unequal Jordan cases. This closes the item "closed
form for overlapping disks" for unions with pairwise overlap, rational centre distances and all
disks inside the domain. Outside that it returns None and the strip enclosures remain the only
reference.

## What this stage does not show

- No proof. `cover`, `lens_union` and the direct-sum rule are tested against independent code
  (the exact Gram test of `cg_verify`, two strip methods, an algebraic witness), not verified
  formally.
- "Ideal" means: every cell of the given partition decided by the reference. A different
  partition could do better or worse; the search is not examined here.
- TOUCH cells (15/4 of the UNKNOWN area) contribute no area to the union, but no certificate can
  call them OUTSIDE, because the closed pseudospectrum meets them. They are not counted as slack.
- `a17g2g_study.py` keeps results in memory until a series ends, and an error in a reference
  computation would end the series and lose them. That did not happen in the stored runs, and the
  file stays as it is because its digest is registered. A new study needs a new runner (NR13).
- The converse of CG-F90 (no obstruction means a vector exists) is cited, not proved here. No
  stored answer depends on it: each carries its own vector or point.
- Single runs on one host (Linux x86-64, Python 3.13.18, 4 CPUs). Seven models, dimension 2 to
  4, eps 1, real Jordan coupling. For dense or non-normal matrices in general only the vector
  question is decided; an exact reference for the set itself still does not exist here.
- The pair witness is tested as a certificate (soundness of each leaf), not as a classifier
  (no policy, no cost, no proof that it finds every box a two-vector witness could certify
  beyond the stated criterion). The same holds for the vectors of `a17g2g_ceiling`.

## Reproduce

```
cd engine
python -B -m unittest test_a17g2g           # 55 tests; recomputes every audit, verdict and witness from the stored cells
python -B -m unittest test_a17g2g_ceiling   # 22 tests; distinct counts, exact check of every stored vector
python -B -m unittest test_a17g2g_recheck   # 16 tests; every hypothesis is forced to fail once
python a17g2g_recheck.py --heldout A17g2g_HELDOUT.json --out /tmp/recheck.json   # under a second
python a17g2g_ceiling.py --heldout A17g2g_HELDOUT.json --out /tmp/ceiling.json   # about one minute
python a17g2g_study.py --part heldout --out /tmp/again.json --registration A17g2g_PREREGISTRATION.json
```

The last command repeats the 42 engine runs (about two minutes). Partitions and intervals are
deterministic; timing and measurement snapshots differ.

## Files

| file | content |
|---|---|
| `a17g2g_union.py` | the reference and the witness candidate |
| `a17g2g_study.py` | runner, design, hypotheses, decision rules |
| `test_a17g2g.py` | 55 tests |
| `a17g2g_ceiling.py`, `test_a17g2g_ceiling.py` | post-hoc: does any vector certify a box; distinct partitions; 22 tests |
| `a17g2g_recheck.py`, `test_a17g2g_recheck.py` | post-hoc: corrected evaluation; 16 tests |
| `A17g2g_EXPLORATION.json` | 21 exploration runs with cells (not evidence) |
| `A17g2g_PREREGISTRATION.json` | design, hypotheses, code digests, pushed before the held-out runs |
| `A17g2g_HELDOUT.json` | 42 registered runs with cells, references, audits, witnesses |
| `A17g2g_CEILING.json` | the 30 distinct slack cells with vector or split count, and the dense sample |
| `A17g2g_RECHECK.json` | registered and corrected verdict of each hypothesis |
| `A17g2g_AUDIT.md` | falsification notes, mutation results, review input checked |
| `A17g2g_PR_NR.tsv`, `A17g2g_FORMULAS_METHODS.tsv`, `A17g2g_RELEASE_GATES.json` | registers and gates |
