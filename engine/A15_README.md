# A15 – integrated two-verifier commit runtime
Linux/POSIX, Python 3.13.5 tested, trusted local directory, inherited compiled GMP binaries (rebuild on compatible Linux with native/build.sh and native/build_tensor.sh if needed). No new dependency. A14 baseline preserved. A15 creates NEW job files; do not reuse A13 checkpoint paths. Job binds code and observed native dependencies; example replay requires compatible exact runtime identity. Never interpret HOLD as release approval.

```sh
sha256sum -c SHA256SUMS
python -ESsB -m unittest -v test_a15
python -ESsOB -m unittest -v test_a15
python -ESsB -m unittest -v test_a14
python -ESsB a15_job.py examples/companion-4.json my_a15_job.json --work 17 --cpu 15 --seconds 30 --ops 20000000 --total 68 180 120 240000000
# repeat without --total, optionally pass --expected-job <last job_sha256>
python -ESsB a15_job.py examples/companion-4.json my_a15_job.json --inspect --replay
python -ESsB benchmark_a15.py 0 8
python -ESsB benchmark_a15.py 8 16
python -ESsB benchmark_a15.py 16 24
python -ESsB benchmark_a15.py 23 24 5
python -ESsB a14_qualify.py
```
Each epoch reserves 3× per-worker CPU/selected arithmetic limit and one common wall allowance. Budget is reservation, not measured usage. For production do not run untrusted code or expose service; limits are not sandbox. Historical replay is separate and not yet budgeted. Weighted cache accounting is not RSS. See A15_AUDIT.md, A15_MEASUREMENTS.json and A15_PR_NR.tsv.
