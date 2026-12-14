# ADR-001: Import the A17g delivery byte-identical under `engine/`

Status: accepted · Date: 2026-12-14

## Context

Cleangine was developed in stages A1 to A17g outside of version control (local sandbox runs,
review bundles in the project's exchange folder). Every stage was delivered as an archive with a
`SHA256SUMS` manifest. The A17g archive (`Cleangine_Studio_A17g_2026-12-14.zip`, 694 files) contains
all code, tests, examples, proofs, logs, measurements and audits of A3 to A17g. Its manifest
`SHA256SUMS` lists 693 entries.

The modules import each other by flat module name and tests read example files by relative path.

## Decision

1. The archive content goes **unchanged** into `engine/`. `engine/SHA256SUMS` must keep verifying.
2. `.gitattributes` sets `* -text` so Git never converts line endings and the manifest holds on
   every checkout.
3. New repository-level files (README, licence, policies, CI, ADRs) live **outside** `engine/`.
4. Future work is **additive**: a new stage adds files and its own manifest. It does not rewrite
   historical files.
5. CI verifies the manifest and runs the full suite on Linux (normal and `-O`).

## Consequences

- The flat layout with 694 files in one directory stays as delivered. Reorganising it into a
  package would change the bytes and break the manifest and the historical audit trail. It is a
  separate, versioned decision.
- Windows is not a supported platform (`fcntl`, `resource`).
- The original R30 source, the Lean/Lake/FLINT qualification and the other gates in
  `engine/A17g_RELEASE_GATES.json` remain open. This import changes none of them.
