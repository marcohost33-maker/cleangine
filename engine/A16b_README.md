# A16b — Runtime & Recovery Qualification (2026-12-13)
Trusted local Linux/POSIX only. Requires the inherited A16 runtime and GMP libraries. No network, no target repository writes. Verify `sha256sum -c SHA256SUMS` then `python -B -m unittest -v test_a16b`. A16 source preserved. SQLite 3.46.1 measured with Python 3.13.5. DELETE journal, no WAL migration.

## Backup and restore (create-only)
Stop scheduling writes and finish/explicitly abandon outstanding reservations first. Save the latest authenticated head in an independently trusted location, and keep the 32-byte key separately. A backup is not a new state transition. A backup receipt is not a signed freshness oracle. Example:
```
python -ESsB a16b_recovery.py backup run.sqlite backup.sqlite --key /trusted/key.bin --head LATEST_HEAD
python -ESsB a16b_recovery.py restore backup.sqlite recovered.sqlite --key /trusted/key.bin --head LATEST_HEAD --sha256 BACKUP_DATABASE_SHA256
```
Use the backup receipt's `database_sha256`, independently retain it. Restore refuses overwrite, pending states, source or destination backup sidecars, wrong head, wrong key, inconsistent schema, hash mismatch and failed fresh math replay. Existing file and original ledger unchanged. With no committed snapshot the receipt says NO_SNAPSHOT, not fresh math. Backup captures the pinned SQLite read transaction using Online Backup. Restore copies only a standalone backup into private staging and checks the exact file hash before opening it. SQLite integrity check, authenticated state, structural validation, and separate bounded dual replay must pass before create-only publication by hard link. Files created mode 0600. Directory fsync failure after link is explicitly ambiguous; inspect destination before any retry. No overwrite or automatic recovery in place. Assumes trusted directories, local hard-link-capable FS, trusted SQLite engine, cooperating processes; not adversarial filesystem protection. Backup isn't encrypted, may contain sensitive data and free pages. No key bytes in outputs or backup. A fresh replay is bound to the staged state; the receipt does not activate a writer.

**Before using a restored store for writes**, retire the original and all other writable copies and use an independently managed latest head. Two copies of the same authenticated state can fork. No distributed fencing or hardware monotonic counter. Old backup + old valid head still accepted. Recovery never silently reanchors or refunds budget. No automatic physical-outage guarantee.

## Bounded Consumer
```
python -ESsB a16b_query.py --db run.sqlite --key /trusted/key.bin --head LATEST_HEAD --request request.json --cpu 2 --seconds 5 --memory 128
```
Same A16 response nested in an envelope, separate usage observation, worker RLIMIT_CPU/AS/FSIZE, wall timeout and bounded output. Input validation in parent; no total supervisor limit, no sandbox. Per-call budgets only, not persistent charges. Does not freshly verify mathematical proof. Query uses original A16 transaction (may lock). No automatic retries. For repeated fast UI use, direct A16 query is faster; policy choice must preserve explicit scope.

## Legacy archival transfer, not writable migration
```
python -ESsB a16b_legacy.py examples/companion-4.json a15_examples/job.json legacy.json --expected-job KNOWN_A15_JOB_DIGEST
```
Exact raw claim/job bytes encoded as hex, fresh bounded historical dual replay, binding and archive self-digest, create-only publication. No new ledger, no automatic resume. Requires matching legacy runtime; use original independently retained job digest, not one recovered blindly from an unexpected file. This export is not an A15c store and cannot be passed to A16 as such. Runtime migration of old A15 ledgers remains open: preserve all reservations and authentic evidence without double-counting or granting new compute. Large archival envelopes require supervisor memory; not a global memory guarantee.

## Reproduce
`python -B benchmark_a16b.py` writes measurements and demonstration receipts (test-only key, no live store). Run in a separate copy. `python -B -O -m unittest -v test_a16b`; `python -B -m unittest -v test_a16`. Restore/backup tests do not simulate power loss. Lean, FLINT, Windows, target integrations, R30 original, external monotonic head service and persistent maintenance budget remain open. RELEASE HOLD.
