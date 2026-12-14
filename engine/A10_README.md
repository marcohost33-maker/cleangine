# Cleangine Assurance A10 — conservative local job budgets
Python 3.13.5 tested, Linux local trusted single-writer filesystem, standard library only. No dependencies or network. A9 source is preserved. This is a candidate, not a sandbox or production release.

```sh
sha256sum -c SHA256SUMS
python -ESsB -m unittest -q test_a10
python -ESsOB -m unittest -q test_a10
python -ESsB a10_job.py a10_examples/claim.json my-job.json --work 17 --total 65 32 120 16000000
python -ESsB a10_job.py a10_examples/claim.json my-job.json --work 16
python -ESsB a10_job.py a10_examples/claim.json my-job.json --inspect --replay
```
Total fields: requested cell probes, reserved worker CPU seconds, reserved epoch wall seconds, selected arithmetic-call allocations. Defaults per epoch: 17 probes, two workers each 4 CPU seconds, 30 seconds shared deadline, two workers each 2,000,000 metered calls, conservative intermediate-bit bound 8192, 256 MiB address space per worker. All reservations count, including failure, no-change and abandonment; no refund. `--expected-job` pins the complete prior job state; `--expected-parent` pins only the current mathematical certificate. Preserve a trusted external digest if rollback detection is required. Existing limits are immutable. Max 32 epochs, 32 MiB job JSON, 8 MiB certificate. Use a new job path for a new claim. `--inspect` checks structure and bindings, `--inspect --replay` checks every committed mathematical transition and complete historical receipt. Replay costs are outside job reservations. The example job has already consumed its total allocation; use a new path for new computation.

`--ops` and `--bits` restrict selected Fraction method invocations/constructors and explicit integer kernels (Bareiss, real Gram dot products, LCM, de Casteljau). Counts include comparisons, constructors and selected integer operations; not FLOPs, arbitrary Python instructions, all integer operations, or universal bit complexity. The worker fails rather than round or accept a partial unsupported proof. `--cpu`, `--memory`, `--seconds` are per worker or shared epoch as described; supervisor overhead, OS scheduling, storage sync and external replay are not part of a strict system-wide budget. Job digest is not signed. No external service or Windows qualification.

Benchmark: `python -ESsB benchmark_a10.py 0 8` (then 8 16 and 16 24). Run on a fresh copy; preserve original evidence. Original A9 files checked by `sha256sum -c A9_SHA256SUMS.txt`. A10 does not replace A7 policy-optimal mode or A9. 
