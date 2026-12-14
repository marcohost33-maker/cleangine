# Cleangine A16b — Audit and implementation
Date: 2026-12-13. Scope: A16 recovery roadmap, original A16 archive checked 504/504 manifest entries and preserved. New modules a16b_recovery, a16b_query, a16b_query_worker, a16b_legacy. No modification of inherited mathematical kernels.

## Decisions and results
- SQLite online backup against an authenticated pinned read transaction; standalone staging; integrity_check + expected head/HMAC + fresh dual replay on the staged copy. Restore requires exact expected backup hash and head. Publication is atomic create-only link + fsync, not atomic update of two external files. Failures before publish leave existing destination unchanged. fsync after link can be ambiguous; no automatic deletion.
- Pending RESERVED/RUNNING states rejected for backup and restore. The source may advance after read transaction finishes; receipt identifies captured state, not latest at publication.
- Backup/restore preserve outer state and reservations. A restored database is not permission to run parallel writers. Tests demonstrate old+old pin accepted and two copies can reserve divergent states. Independent latest head and exclusive writer management are still essential.
- Bounded A16 query dedicated worker limits and exact response binding; no fresh replay, no persistent charging, no global supervisor bound. Actual lock-induced timeout tested.
- Legacy transfer verified archival envelope preserving exact bytes; not writable migration. No claim of a complete legacy ledger mapping. No automatic key rotation, code-profile migration or reanchoring.
- Tests: 26 methods normal and optimized; 20 A16 regression methods normal. 9 backup/restore roundtrips (3 each at 0,1,2 committed epochs), all equal state and byte-identical backup/restore pairs. 9 paired direct/bounded query runs, equal response. Fixed CPU affinity. One synthetic Companion-4 model; not hardware qualification. Initial benchmark failed on incorrect receipt telemetry field `usage` instead of `worker_usage`, corrected and full series rerun. Raw measurements in A16b_MEASUREMENTS.json. Linux worker RSS is rusage observation, not exact heap or global limit.
- Python 3.13.5, SQLite 3.46.1. Lean/Lake and python-flint not detected. No formal qualification, physical outage, Windows or original R30 replay. No deployment or target repo change.

## External references and application
- SQLite Online Backup API https://sqlite.org/backup.html — consistent snapshot, do not copy live raw DB.
- SQLite corruption scenarios https://www.sqlite.org/howtocorrupt.html — avoid raw copy during transaction, handle journal sidecars.
- SQLite PRAGMAs https://www.sqlite.org/pragma.html — integrity_check; inherited DELETE/EXTRA policy. Integrity check does not prove math, authenticity or freshness.
- Python sqlite3 https://docs.python.org/3/library/sqlite3.html — backup progress callback, connection and timeout. Deadline checks are cooperative around DB calls and separate replay/worker limits, not strict hard whole-operation deadline.
- SQLite atomic commit https://www.sqlite.org/atomiccommit.html — OS/fs assumptions; no physical outage claim.

## Open items and transfer
P0 persistent maintenance quotas and external monotonic anchor/fencing, P0 mapping old inner/outer reservations for runnable migration, P1 platform/physical fault testing, P1 Lean/FLINT, P1 A17 offline Studio. Can transfer create-only verified backup/recovery to GlobalArchiv, CodeFactory and VeroMode; scoped query envelope to Q-Forge, LiouScope, Research Engine, Validator and 3D-Factory. These are candidates not deployed integrations. Privacy: backup unencrypted; separate key/head, local restricted permissions, data retention policy remains operator responsibility. Release HOLD.
