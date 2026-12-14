# A15c local transactional assurance store
Linux/POSIX; uses inherited A15 GMP binaries and standard-library SQLite. No network. New stores only; no automatic migration from an A15 job. Existing A15b remains unchanged.

Run `sha256sum -c SHA256SUMS` and `python -ESsB -m unittest -v test_a15c` before use. Keep a 32-byte secret key in a separate trusted location with restricted permissions, and independently retain the latest head for each store. Do not copy the key or head to untrusted logs. Example paths must be replaced with your own. Each returned new head must be independently saved before the next operation. Never derive expected head from an unexpected store.

```sh
python -ESsB a15c_store.py keygen /trusted/key.bin
python -ESsB a15c_store.py init run.sqlite --key /trusted/key.bin --claim examples/companion-4.json --total 120 500 500 200000000
python -ESsB a15c_store.py reserve run.sqlite --key /trusted/key.bin --head HEAD_FROM_INIT --work 17
python -ESsB a15c_store.py perform run.sqlite --key /trusted/key.bin --head HEAD_FROM_RESERVE
python -ESsB a15c_store.py result run.sqlite --key /trusted/key.bin --head HEAD_FROM_PERFORM
```
The four total limits are probes, CPU seconds, wall seconds, selected arithmetic calls. `reserve` precharges the A15 three workers and one post-replay; later epochs also precharge a pre-replay. No refund, including unused allowances. `perform` changes RESERVED to RUNNING before math. New results are generated in a private temporary copy and committed with their full pre/post receipts in one SQLite transaction only after successful replay. `COMMITTED` describes an outer snapshot commit, not necessarily a changed certificate. `FAILED` preserves the previous snapshot and records the reason. No automatic retries. `status` and `result` authenticate stored evidence; neither is a fresh mathematical replay. `export` returns the stored claim and A15 job, not an attestation of freshness. The stored job's inner ledger is only a subset of the outer ledger; do not use it to bypass the new budgets.

After interrupted operation, `recover-status ... --head LAST_INDEPENDENT_HEAD` can show the current authenticated state if it is the current, immediately previous or latest reservation head. Review explicitly; no automatic reanchoring and no freshness proof. If RUNNING and no active local operation, use `abandon ... --head REVIEWED_CURRENT_HEAD`; it retains the reservation. A fresh reserve is needed for further work. A lost response may have committed; check before retry. Back up a quiescent store consistently and preserve the key/latest head independently; do not copy an active database without the SQLite backup API. No embedded real deployment key or example DB is shipped.

The same old database + old external pin can pass. Key compromise invalidates authenticity. No hardware monotonic counter, multi-host safety, full process-tree quota, physical outage qualification, encryption at rest or formal Lean/FLINT qualification. Supervisor overhead, database I/O and read-only status/export calls are outside reserved worker budgets. Historical receipts are authenticated recorded observations, not independent proof of actual historic resource use. Current store code is bound; no in-place upgrade path. RELEASE HOLD.
