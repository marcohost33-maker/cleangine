# Cleangine Assurance A9 — Linux local release candidate

Python standard library only; Linux/POSIX local trusted filesystem. Run in the extracted directory. The original A8 files are preserved; `A8_SHA256SUMS.txt` verifies their bytes. This is a scoped candidate, not a production release or a sandbox.

```sh
sha256sum -c SHA256SUMS
python -ESsB -m unittest -q test_a9
python -ESsOB -m unittest -q test_a9
python -ESsB a9_runner.py examples/companion-4.json ./checkpoint.json --work 17
python -ESsB a9_runner.py examples/companion-4.json ./checkpoint.json --work 16
python -ESsB a9_inspect.py examples/companion-4.json ./checkpoint.json
```
`--expected-parent DIGEST` optionally requires an exact prior checkpoint digest. Use the same claim, including depth and maximum leaves, for resume. A new claim requires a different checkpoint. Each invocation performs one bounded epoch; `operation.status` is COMMITTED or UNCHANGED. The operation telemetry is not an independent measurement. `receipt.transition` is the stored receipt; the current transition is in `operation.current_transition`. Inspection independently rechecks the final partition, not an unavailable historical parent. To retain full history, archive each committed checkpoint externally. Three example chains are in `checkpoint_chain/`.

Options: `--work` 1–769 (per epoch), `--seconds` 1–120 (shared worker deadline), `--memory-mib` 64–2048 (per worker address space), `--cpu-seconds` 1–120 (per worker CPU), `--input-bits` 16–512 (admission only). Defaults 17/30/256/15/256. This is not a total arithmetic intermediate-bit limit, aggregate RSS, end-to-end hard real-time guarantee, or process-tree sandbox. File and directory sync may extend elapsed time; process startup and parent preflight are not fully bounded by the kernel limits. Local same-directory atomic replace, advisory single-writer lock. Do not use on untrusted/multi-host directories. A timeout before commit preserves the prior checkpoint; a directory fsync error after rename reports COMMIT_DURABILITY_UNCERTAIN_RECHECK. No signing or rollback protection without an externally trusted expected digest.

Benchmark on a copy: remove only the A9 measurement outputs on that copy if generating a new series. `python -ESsB benchmark_a9.py 0 8`, `8 16`, `16 20`, `20 24`, then `python -ESsB benchmark_a9.py` completes repeated and runner comparisons using the 24 persisted rows. Preserve original evidence. A7 optimality remains a separate mode. Native FLINT, Lean, Windows, R30 originals, storage crash tests, consumer integration and release approval remain open.
