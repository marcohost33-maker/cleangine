# A15b local operation
Linux/POSIX, Python 3.13.5, original A15 compiled GMP dependencies. Start from trusted package and independent expected digest. No installation or network required on compatible local runtime. Original A15 files unchanged. New entrypoint is opt-in.

```sh
sha256sum -c SHA256SUMS
python -ESsB -m unittest -v test_a15b
python -ESsOB -m unittest -v test_a15b
python -ESsB -m unittest -v test_a13 test_a14 test_a15
python -ESsB a15b_replay.py examples/companion-4.json a15_examples/job.json --expected-job cbbaa851d9d568d1e967608e2b1ac87f366acde204150f8ca9a4093c67cd641b
python -ESsB benchmark_a15b.py 4 7
python -ESsB crash_a15b.py
```
For a new job, initialize with A15 under its documented reservation contract; retain its returned job_sha256 in a trusted independent store. Then use `a15b_replay.py CLAIM JOB --expected-job PIN --resume --work 17` to replay and CAS-resume. Defaults: audit 15 CPU seconds, 30 wall seconds, 20M selected calls, 8192 conservative bits, 256 MiB address space. CLI resume uses same limits separately for audit and A15 epoch; Python API supports separate audit_profile. Audit is not part of persistent A15 worker reservations. A15 example budget is fully used and cannot be resumed further. Do not blindly replace the trusted expected pin with a digest read from an unexpected job. Review interrupted reservations before approving recovery. This profile provides no authentication, full process sandbox or production release. See audit and measurements.
