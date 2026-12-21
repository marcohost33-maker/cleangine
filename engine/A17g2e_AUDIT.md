# Cleangine A17g2e — checks, changes and limits
21.12.2026 · RELEASE HOLD

## Scope
Two area enclosures, one evaluation of stored rows, tests and documents. No delivered file, stored
measurement, pre-registration or erratum is edited; no engine run is made or repeated. The four added
verdicts extend the scope of A17g2b (`NOT_SUPPORTED` was correct for its oracle); they are not a
correction in the sense of ADR-003.

## Changes to the first version of the code
The two enclosures were proposed as a contribution and reviewed before they entered this stage. On valid
inputs the results are unchanged (2223 random comparisons, both options, all equal). Changed:

| Finding | Remedy |
|---|---|
| `disk_rectangle` accepted a `Fraction` with fixed-width integer parts. With NumPy 64-bit parts, the disk (0, 0, r^2 = 4) and the rectangle [2^32, 2^33] x [0, 1], which are far apart, it returned the area 2^32 instead of 0, because 2^32 squared wraps to 0 | numerator and denominator must be built-in `int`; test `Refusal.test_numbers` |
| `enclose` failed on the same input with an `AttributeError` instead of a refusal | same check, one function for both modules |
| `disk_rectangle` had no size limit and no shape check for its arguments | 1024-bit limit and reasons `DISK_SHAPE`, `RECTANGLE_DOMAIN` |
| a `Fraction` built from a foreign `numbers.Rational` with built-in `int` parts keeps a negative denominator or a common factor. `disk_rectangle((0, 0, r^2 = 1/-1), [-2, 2] x [-2, 2])` returned the area 16, and `enclose` for the unit disk centred at 1/-1 returned 0 with `TARGET_REACHED` instead of an interval around pi | `RATIONAL_NONCANONICAL` unless the denominator is positive and the parts are coprime; test `Refusal.test_noncanonical_fractions` |
| `a17g2e_archive.evaluate`, called directly, converted interval ends and bounds of any type, `float` and `bool` included | canonical strings only; test `Archive.test_guards` |
| a branch for an empty support window could not be reached once separated disks are dropped | removed |

## Checks run
- **Independent reference** in the test module: closed-form integration of the boundary arcs in 90-digit
  decimals, no code shared with the stage or the A17g2b oracle, itself checked against textbook areas.
  It is accurate, not rigorous. A bound may pass it by 10^-45 times the domain area (taken as at least 1),
  but by no more than 10^-20 of the reference value or 10^-75, whichever is larger, so that a lost tiny
  disk is seen. The module calls it 312 times; counted per call: contact of a disk with an edge (3), with
  a corner (4), with another disk from outside (3) and from inside (2); repeated (2), nested (36) and
  concentric (11) disks; the rectangle inside one disk (11) and covered only jointly (8); centres outside
  the domain (162); squared radii from 10^-61 to 10^40 (radii from about 3·10^-31 to 10^20); coordinates
  of 10^80; up to 64 disks.
- **Stage A17g2f** (another author; on main before this stage): its closed form `fine` shares no pi,
  arctangent or cap code with the oracle. Against it, 69 random geometries without positive overlap (60
  single disks in any position, 9 unions): every pair of enclosures intersects, and both together span less
  than 1.5·10^-55. This checks the frozen primitives in positions beyond the stored rows. Its `slices` is
  the strip method of CG-F72 in separate code: 40 random unions with overlap, all intersect, 33 of them with
  identical rationals. That is agreement of two implementations of one method, not a second method.
- **Rounding direction:** strips of width 2^-40 with 32-bit roots, where a root rounded to the wrong side
  leaves the enclosure.
- **Wider run outside the repository** with a second program of the same method: 1504 strip enclosures and
  241 disk-rectangle enclosures, 0 violations.
- **Guard removal:** 122 single mutations, each caught by an assertion of the named test written against
  it: 83 for guards removed, comparisons tightened or loosened, reversed or swapped, roots and caps rounded
  to the wrong side; 23 for the canonical-number checks; 16 for tiny disks, the precision used and
  reported, options passed on, the upper bound of the strip guard, the shape of disks and domain, and
  each archive digest.
- **Review mutations:** a list of 32 written by the reviewer, run against the whole module: 28 caught by
  an assertion, 1 by an error, 3 survive. The three (lower clamp removed, upper clamp removed, axis case
  narrowed) leave every bound valid and only wider. Before this round 13 of the 32 survived, two of them
  with wrong bounds: a disk of radius below 10^-15 or 10^-25 dropped to area 0 passed the absolute
  tolerance of 10^-45.
- **Equivalent mutations, not counted:** `near * near >= r2` against `>`, `far * far < r2` against `<=`,
  and `h > l`, `h > end` against `>=`. In each case equality contributes a section of length zero.
- **Comparison with A17g2f, mutated:** 10 further mutations of caps, signs, shifts, section bounds and
  sums; the comparison alone catches 8. The other 2 (an outer root rounded down by at most 2^-64, a lower
  sum left at its first value, which stays valid) are caught by other tests of the module.
- `test_a17g2e` in normal mode and with `-O`: 27 of 27 pass (Python 3.12 and 3.13, Windows; the module needs
  neither `fcntl` nor the native libraries).
- **Full suite on Windows** (Python 3.12, 3.13, 3.13 with `-O`; one interpreter per module as in CI): 8 of
  32 modules run. 24 stop at import (`fcntl`, `resource`) and one `test_a5` test expects LF line ends; the
  engine needs Linux. Each run gives 216 records, 191 pass, 25 failures of the host; the same run on main
  before this stage (Python 3.12) gives 189, 164 and the same 25. **The full suite on Linux was not run by the author.**
  CI on the pull request is the first full run.

## Limits
- Trust base: `a17g2b_oracle` for square roots, pi and caps (frozen, used unchanged) and Python integers.
- The invariant checks inside `enclose` detect inconsistent strip bounds; they do not prove them.
- The strip method converges slowly at vertical tangents. Use `a17g2e_rectangle` for disks without
  positive overlap.
