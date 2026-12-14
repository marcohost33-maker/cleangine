# Cleangine A12 — scaled polynomial performance engine

Local Linux x86-64 candidate, RELEASE HOLD. A11 kept unchanged, including its native PD library. A12 uses the same mathematical partition certificate schema but a new job schema/runtime profile; do not reopen an A11 job as A12. The generator uses denominator-cleared integer margin coefficients and tensor contraction; the A11 verifier (including the separate A8 real Horner reference) is unchanged. Automatic routing uses GMP at tensor dimension >=9, Python otherwise. This is a fixed heuristic, not a learned or universally optimal policy. The Python route is not an automatic fallback for a failed GMP call. GMP system libraries are not bundled. Inspect licensing before redistribution.

```sh
sha256sum -c SHA256SUMS
python -ESsB -m unittest -v test_a12
python -ESsOB -m unittest -v test_a12
python -ESsB -m unittest -v test_a11
# optional local rebuild, creates a new runtime subject
sh native/build_tensor.sh
python -ESsB a12_job.py a10_examples/claim.json my-a12-job.json --work 17 --total 65 32 120 16000000
python -ESsB a12_job.py a10_examples/claim.json my-a12-job.json --inspect --replay
```

Measurements: `python -ESsB benchmark_a12.py 0 8` (also 8 16 and 16 24); `python -ESsB benchmark_a12.py 23 24 7`; `python -ESsB benchmark_tensor_a12.py`; `python -ESsB profile_a12.py a11` and `a12` in separate fresh processes. The profiler is diagnostic, not a speed benchmark. Full runner benchmark fixed CPU affinity and alternated pair order. No physical hardware/platform qualification or formal proof. Resource reservations and selected arithmetic meter from A10/A11 remain conservative but not exhaustive; no production release. Native and Python tensor arithmetic share a mathematical algorithm; the independent verifier does not use the new transform.
