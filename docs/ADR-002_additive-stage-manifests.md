# ADR-002: A later stage brings its own pinned manifest

Status: accepted · Date: 2026-12-14

## Context

ADR-001 imported the A17g delivery byte-identical under `engine/` and decided that future work is
additive: a new stage adds files and its own manifest, and rewrites no historical file.

The manifest check then knew one manifest only. It rejects every file in `engine/` that
`engine/SHA256SUMS` does not list, and it must: an unlisted `engine/json.py` would shadow the
standard library for every test module. As a result no new stage could add a single file without
either editing `engine/SHA256SUMS` (which changes the pinned A17g delivery) or weakening the
inventory rule.

The engine modules import each other by flat module name and read examples by relative path, so
a new stage has to live in `engine/` next to the code it builds on.

## Decision

1. `engine/SHA256SUMS` and its pin `ci/engine_manifest.sha256` stay as delivered. They are never
   regenerated.
2. A stage adds a manifest `engine/<STAGE>_SHA256SUMS` in the same line format
   (`<sha256>  ./<path>`). It lists exactly the files the stage adds.
3. Every stage manifest is pinned by one line `<sha256>  <STAGE>_SHA256SUMS` in
   `ci/stage_manifests.sha256`. Both pin files live under `ci/`. `.github/CODEOWNERS` requests the
   owner's review for a change there, but it does not enforce one: the `main` ruleset requires no
   code-owner review and no approval (measured 2026-12-15). The checker below proves only that
   files, manifests and pins agree with each other; a pull request that changes a stage file, its
   manifest and its pin consistently passes it. Whether such a change is legitimate is decided by
   the owner at merge. That merge gate, together with this checker and the required CI checks, is
   the control that carries the rule.
4. `scripts/check_manifest.py` fails closed on
   - a stage manifest without a pin, or with a different hash than its pin,
   - a stage manifest that another manifest lists,
   - a stage that lists a file the base delivery or another stage already lists,
   - a stage that adds a top-level module, package or extension named like a standard library
     module (a listed `engine/json.py` shadows the standard library just like an unlisted one),
   - a stage that adds a native binary (`.so`, `.pyd`, `.dll`, `.dylib`, or ELF/Mach-O content);
     the native rebuild job reproduces only the two libraries of the base delivery,
   - any file in `engine/` that no pinned manifest lists.
5. While a stage is under review, its manifest and pin change together with its files. With the
   merge the stage is delivered; from then on its files follow the same rule as the base
   delivery: later work adds a new stage and does not edit them.

## Consequences

- The A17g audit trail stays verifiable with the original manifest and nothing else.
- Adding a stage touches two places the merge review has to read: the stage manifest and one pin
  line.
- A stage cannot replace or re-pin a delivered file, not even with a correct hash.
- Corrections to a delivered document (for example a register entry) are written as an additive
  correction file in the next stage. The delivered file keeps its bytes.
- The rule is covered by tests in `scripts/tests/test_scripts.py`; each guard has a test that
  fails when the guard is removed. Checked on 2026-12-15 by removing each guard line in turn
  (one mutant per guard line, every mutant caught by a named test).

## Limits

Without `--delivered` the checker compares the tree with itself. It has no history then, so removing a
delivered stage completely (its pin line, its manifest and its files together), or re-pinning it under a
new hash, is not detected. Since 2026-12-25 CI also compares the pins with those of `main` before the
change (`--delivered HEAD^1`), and both fail. The reason was a real case: A17g3 was merged while a second
pull request was still editing it, and nothing but this convention stood against that edit.

These are not detected and rest on the owner's merge review (point 3):

- A merge that ignores a red `manifest` job, and a push to `main` with several commits, of which only the
  last one is compared with the one before.
- A pull request that weakens `scripts/check_manifest.py` itself. The `manifest` job runs the
  checker from the pull request, so it certifies the rules that pull request brings.
- The standard library names come from the interpreter that runs the check (CI: Python 3.12). A
  name added to the standard library in a later version is not known to it.

## Alternatives considered

- Regenerating `engine/SHA256SUMS` per stage: rejected. The pin would move with every stage and
  no longer identify the A17g delivery.
- A second directory per stage: rejected for now. Flat imports and relative example paths would
  need path manipulation in every module, or a package layout, which is a separate decision
  (ADR-001, consequences).
