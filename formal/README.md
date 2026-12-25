# Proofs in Lean

Status: checked, for the statements in the two files. RELEASE HOLD. This is no proof that the Python or C++ code is right.

| file | content |
|---|---|
| `../engine/formal/Cleangine.lean` | five lemmas, delivered with stage A14 as a candidate that had never been compiled. Unchanged |
| `CheckerLemmas.lean` | 21 theorems for what the note of A14 names as open |
| `LEAN_RUN.json` | the last run: digests of both files, Lean version, number of theorems and constants, axioms, second pass of the kernel |
| `part/Mathlib.lean` | which modules of Mathlib are needed |

First run on 2026-12-25 with Lean 4.37.1 and Mathlib 4.37.1. The five lemmas of A14 were accepted **as delivered**, without a correction. In
`sqrt_enclosure` the assumption `0 ≤ l` turned out to be unnecessary. All theorems use the three standard axioms of Lean at most (`propext`,
`Classical.choice`, `Quot.sound`); Lean itself lists that for every constant of the two modules, helpers included (12 and 136). `leanchecker` sent both
modules through the kernel a second time.

## What is proven now

| in the code | theorem |
|---|---|
| a lower bound of the Bernstein coefficients bounds the polynomial on the whole cell (CG-F33) | `bernstein_cell_lower`, from `bern_nonneg` and `bern_sum` |
| `isqrt(p*S*S // q)` encloses the root (CG-F35; `poly_cert.sqrt_bounds`, `a14_checker.sqrt_bounds`) | `isqrt_encloses` |
| elimination with positive pivots, stop at the first that is not (CG-F36; `a14_checker.positive`) | `pivots_iff`: yes exactly for the positive definite matrices |
| the real matrix of twice the size (`a14_checker.gram`) | `form_realMatrix`: its form is `|Mv|^2 - eps^2 |v|^2` |
| OUTSIDE at a point | `outside_sound`: the rational test says yes exactly if `|Mv| > eps |v|` for **every** complex `v` that is not zero, also with irrational parts |
| INSIDE at a point by a margin (CG-F32) | `inside_of_margin`: the vector is not zero, and `|Mv| < eps |v|` |
| cells made by halving | `cells_area`, `cells_cover`, `cells_disjoint`: the areas add up, no point is missed, no inner point is counted twice |

## What is not proven

- That the Python functions compute what the theorems speak of. `scripts/tests/test_lean_definitions.py` writes the definitions
  again in Python and compares them with the functions of the code on random cases. That is agreement on these cases, no proof.
- That the coefficients the code computes are the Bernstein coefficients of the margin (change of basis, scaled Horner beyond `horner_step`).
- The kernel in C++ (Bareiss, Sylvester's criterion), the closed forms `AFFINE` and `JORDAN`, transfer, windows, planning, workspaces.
- `L <= area <= U` as a statement of measure theory. The three theorems on cells are what it rests on.

## Repeat the run

The toolchain is fixed by two paths of the Nix store. A path names a build with all its inputs, and `cache.nixos.org` signs the content
(65 packages, 7.4 GB unpacked; nixpkgs revision `cdaea047fcab9e534ffff5011e32872ec500665d`).

```sh
LEAN=/nix/store/r8bqjw1nji9hj150pi1kc00nxq8j5j7k-lean4-4.37.1              # sha256:05l9mvcxzl9b2fc85j73p90347wipc2aiziiawicb56vrhpannzs
MATHLIB=/nix/store/z019f8bdcmi4i12qxlc7q4r2bl409pkj-lean4-mathlib-4.37.1   # sha256:0brppx9381n4yw9n9lfq0xngw1j5j71warwdcff55psihmfpz6fa
nix-store --realise $LEAN $MATHLIB --option substituters https://cache.nixos.org
LEAN_PATH=$(python -B scripts/build_mathlib_part.py $LEAN $MATHLIB /some/empty/folder) \
  python -B scripts/check_lean.py $LEAN/bin/lean --record formal/LEAN_RUN.json
```

Mathlib comes compiled but packed, and the unpacker that belongs to this Lean refuses the files. So `build_mathlib_part.py` compiles the 1275
modules that are needed from their source; about ten minutes on four cores. `import Mathlib` in the two files then means this part. With the whole
of Mathlib in `LEAN_PATH` only the last command is needed; that was not tried.

`.github/workflows/formal.yml` does the same on another machine when one of the files changes. A test in `scripts/tests` fails if a source is
changed without a new run in `LEAN_RUN.json`.
