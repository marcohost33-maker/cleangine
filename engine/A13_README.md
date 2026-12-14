# Cleangine A13 — Structured Norm Engine

Local Linux x86-64 development candidate; RELEASE HOLD. Based on the exact A12 ZIP (SHA-256 d0e8568332cd9b0092d9c2a8b096bd79c128ad6c1d589522f6096b61f59ea813). Existing A12 files unchanged, except the baseline manifest is retained under A12_SHA256SUMS.txt. A13 job schema is intentionally new; do not reopen A12 jobs as A13. A12 remains a separate executable reference. No new native library or dependency. A13 requires the existing GMP runtime and libraries in the package.

```sh
sha256sum -c SHA256SUMS
python -ESsB -m unittest -v test_a13
python -ESsOB -m unittest -v test_a13
python -ESsB -m unittest -v test_a12
python -ESsB a13_job.py a10_examples/claim.json my-a13-job.json --work 17 --total 65 32 120 16000000
python -ESsB a13_job.py a10_examples/claim.json my-a13-job.json --inspect --replay
```

Run paired benchmarks with `python -ESsB benchmark_a13.py 0 16`, `16 24`, and `23 24 7`. Fresh worker processes, alternating pair order and fixed CPU affinity. Initial combined command timed out during repetitions; four complete pairs and a separate three-pair continuation retained. Optimized unittest launches do not change the supervisor's fixed worker flags. Cache counts and arithmetic counts are operational telemetry, not proof claims. See audit for mathematical proof, limitations, transfer and roadmap.
