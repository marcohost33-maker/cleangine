# A16c — Single Local State Authority (13.12.2026)
Release HOLD. Trusted Linux/POSIX, one authority database at a canonical path, cooperating local clients and trusted filesystem. Inherits A16b and GMP runtime. Not a distributed service, hardware monotonic counter, access-control boundary, or full sandbox. No external packages added.

## Start
`sha256sum -c SHA256SUMS` and `python -B -m unittest -q test_a16c`. All operations below use a separately stored key and the independently retained latest authority head. Never use example test keys for actual data. The authority key is 32 random bytes; no live key is included. Protect both key and database, including temporary files, as private data. HMAC authenticates, but does not encrypt.

```
python -ESsB a16c_authority.py keygen /trusted/cg-key.bin
python -ESsB a16c_authority.py init authority.sqlite --key /trusted/cg-key.bin --claim examples/companion-4.json --total 120 500 500 100000000
python -ESsB a16c_authority.py reserve authority.sqlite --key /trusted/cg-key.bin --head LATEST_HEAD --kind compute --args-json a16c_examples/compute.json
python -ESsB a16c_authority.py perform authority.sqlite --key /trusted/cg-key.bin --head RESERVED_HEAD
python -ESsB a16c_authority.py reserve authority.sqlite --key /trusted/cg-key.bin --head LATEST_HEAD --kind query --args-json a16c_examples/query.json
python -ESsB a16c_authority.py perform authority.sqlite --key /trusted/cg-key.bin --head RESERVED_HEAD
```
Replace the placeholders with the appropriate returned head, preserve it externally after each successful transition. Example query is bound to the example claim. Total fields in order: probes, CPU seconds, wall seconds, metered arithmetic calls. Nonzero limits required. Reservation, RUNNING, and terminal transitions change the authority head. Query data still represents stored evidence, no fresh replay. Retrieve durable receipt by `receipt authority.sqlite --key ... --head LATEST_HEAD --index 1`. Status and receipt access authenticate and validate the ledger, not math anew.

## Maintenance
Reserve `replay` or `backup` using `a16c_examples/replay.json`. For backup, perform with `--destination new-inner-archive.sqlite`. Publication occurs AFTER authority commit; if output fails, reservation stays charged, status COMMITTED means the proof was accepted, not that a file was delivered. Inspect destination and receipt before retry. Backup is an inner A15c archive, **not a backup of the A16c authority ledger**. Never adopt it as a replacement writer for an existing A16c lineage. Restore-check uses the same profile and seconds plus `expected_sha256` in args, then perform with `--source archive.sqlite`. It validates the archive against the current inner head and never changes the active image or authorizes a writer. No automatic replacement of the authority DB.

## Controlled adoption of an existing standalone A15c/A16 store
Retire all other writers first. Independently establish latest source head and exact source DB SHA-256. Use `adopt new-authority.sqlite --key ... --source old.sqlite --head SOURCE_HEAD --sha256 SOURCE_DB_SHA256`. The source must be a standalone nonpending store with the inherited matching runtime. Its original limits and reserved totals become the immutable baseline; no new budget. Before any compute/query/backup, reserve and perform replay; failed replay retains charge and adoption remains REPLAY_REQUIRED. Only a successful replay enables normal operations. The source stays unchanged. Do not adopt copied A16c authority inner images: their outer maintenance ledger is absent. A15 raw JSON remains A16b archive-only, not migrated.

## Interruption
A crash may leave RUNNING or RESERVED. Use `recover-status` only with the known adjacent/reservation head, then explicitly approve current authenticated state and use `abandon` with its head. No automatic rerun or refund. `abandon` requires the same operation lock as perform. Commit requires CAS at the current RUNNING head. A stale result cannot publish via this API. SQLite transaction + local lock only; another database copy or legacy writer can still form a divergent lineage. Complete authority rollback with old trusted pin is undetectable. A separate latest anchor is required. No physical crash/power-loss proof.

## Budget and storage scope
Outer ledger includes original baseline + all new compute and maintenance reservations, including failures/abandonment. Compute includes A15c historic pre/post replay. Query reserves CPU/wall (no arithmetic meter). Replay/backup/restore-check reserves one replay profile plus per-call wall budget. No complete accounting of supervisor, status/receipt/admission, SQLite, temp space, backup delivery, or process tree; reservations are not measured consumption. Logical caps: 128 outer events, 4 MiB metadata, 48 MiB inner image, 64 MiB main authority DB; lower inherited caps can bind earlier. Journal and temporary space excluded. Cap failure during finalization can leave RUNNING, requiring explicit recovery. Key management/authority-level backup/restore still open. Trusted directories/local FS only; not hostile path hardening. No Windows qualification.

## Reproduce
`python -B -m unittest -q test_a16c`; `python -B -O -m unittest -q test_a16c`; `python -B -m unittest -q test_a16b`. `python -B benchmark_a16c.py` in a separate working copy overwrites measurement/demo files. New runtime code hash binds selected modules, not a complete trusted boot chain. Lean/FLINT/R30/physical recovery and target integration remain open.
