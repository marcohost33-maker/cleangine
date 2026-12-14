# Cleangine A16c — State Authority / Maintenance Ledger / Adoption
13.12.2026 — PASS_SCOPED, RELEASE HOLD.

## Actual changes
A16b allowed two copies with the same inner head to diverge, and maintenance was metered per call only. A16c places the current A15c SQLite image and an HMAC-bound outer ledger in ONE SQLite transaction. Private staged inner databases are disposable and not authoritative. Every compute/query/replay/backup/restore-check operation uses a persisted reservation, RUNNING transition and CAS terminal transition. Compute success publishes the verified image; failure keeps the previous image. Maintenance cannot change the image. All reservations remain charged. Receipts are stored, including query response and recovery proof, with digest and claim/head/profile checks. Status and receipts do not freshly replay math.

The implementation uses SQLite DELETE journal / synchronous EXTRA / BEGIN IMMEDIATE and domain-separated HMAC-SHA256, external head compare, stable local operation lock. Fencing is enforced at the canonical authority commit boundary, not at all possible legacy writers or copies. Source integrity is not source authenticity without key and external pin. A monotonically increasing sequence is local to one authority, not hardware-backed. Authority copy rollback and fork experiments deliberately demonstrate this boundary. TUF is an analogy for externally trusted versions, not implemented TUF conformance.

## Migration and recovery
One-time adoption accepts a pinned standalone A15c store with expected raw SHA and no pending event. Historical reservations and original limits are preserved, and the authority is blocked pending a separately reserved full dual replay. Failed adoption replay is charged and leaves REPLAY_REQUIRED. Source unchanged. Actual continuation tested. Legacy A15 JSON remains archive-only. Explicit retirement of other writers is required; no automatic global activation or duplicate adoption prevention. A16c backup is inner archive only. Restore-check validates that archive against the current inner head but does not switch the writer. It cannot replace a full authority backup: the new outer maintenance ledger is not in that archive. Delivery is separate from the authority transaction; failures retain charged proof and require checking destination. Full authority DB backup and controlled reactivation remain P0.

## Resource contract
For each field k, outer reserved = imported baseline + sum of new reservations (including FAILED and ABANDONED) <= original limit. Inner compute reservations <= outer reserved. Query uses CPU/wall budgets only. Maintenance reserves replay CPU/selected arithmetic and per-call wall limit. Supervisor/SQLite/admission/status/receipt/temp space/delivery not exhaustively metered. 128 events, 4 MiB metadata, 48 MiB inner image, 64 MiB main DB (journal excluded); inherited limits may bind sooner. Output/metadata cap failure can leave RUNNING, never auto-refund. No physical memory or end-to-end time guarantee.

## Actual validation
520/520 inherited A16b manifest entries preserved. 32 A16c test methods normal and -O; 26 A16b regression methods. Real SIGKILL after persisted RUNNING before inner reserve; original image and charge retained, re-run refused, explicit abandon successful. Two competing reservations on same authority: one accepted. Same key, two copies, same starting head: fork possible. Stale pin and tampered blob rejected. Wrong query claim rejected before debit. Recomputed response and outer MAC with wrong source binding rejected. Real replay operation-limit failure, injected compute failure and backup delivery failure leave reservations charged. One additional test harness bug used a stale test head after abandon; corrected by preparing request before transitions, retained failure log. Python multiprocessing fork emitted a deprecation warning; tests completed, not a deadlock guarantee.

## Measurements (Python 3.13.5, SQLite 3.46.1, CPU 0)
9 paired one-epoch compute runs, three each Companion4/Grcar4/Diagonal1; all certificate bytes and reservations equal. A15c median 684.358 ms, A16c 650.754 ms, median paired overhead 1.01047x; 4/9 faster, no general speedup claim. 7 paired bounded query runs on same Companion4 inner state: identical responses, direct A16b median 114.595 ms, A16c 139.399 ms, median paired overhead 1.21112x. Three charged backup/restore-check pairs, unchanged inner head, median 206.337/205.395 ms. Example 14 operations = 42 transitions; CPU reserve 96s, wall reserve 190s, selected arithmetic 34M, probes17; inner compute reserve 22s/35s/10M/17. These are reservations, not consumption. No full-system perf or durable physical outage claim. No claims of formal Lean/FLINT proof.

## Transfer
CodeFactory: local transactional authority, reservation and result publish; VeroMode: state transitions and pinned commit; GlobalArchiv: adoption/archival distinction; Validator Engine: receipt binding; Q-Forge/LiouScope/Forschungsengine: persisted computation + maintenance reservation; 3D-Factory/3D-GameEngine: single authoritative state and disposable workspaces. Candidate modules only, no target repo changes.

## Research references (accessed during work)
- SQLite transaction semantics: https://www.sqlite.org/lang_transaction.html
- SQLite sync and journal options: https://www.sqlite.org/pragma.html
- Atomic commit scope and assumptions: https://www.sqlite.org/atomiccommit.html
- Backup API: https://www.sqlite.org/backup.html
- Kleppmann on storage-enforced fencing: https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html
- Python HMAC comparison: https://docs.python.org/3/library/hmac.html
- TUF trusted-version rollback principle: https://theupdateframework.github.io/specification/latest/

## Next gate
P0 full outer authority backup/restore and trusted independent monotonic anchor; canonical single-writer deployment and crash qualification, full supervisor/storage budget. A17 Studio can use the scoped local API without exposing legacy write entry points, but production release remains HOLD. A14b Lean/FLINT not installed. Windows, physical crash, original R30, actual target integrations open. No pushes or Drive changes.
