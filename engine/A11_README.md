# Cleangine A11 — native exact verifier pilot

A11 preserves A10 and adds a separate Linux x86-64 GMP positive-definiteness verifier. It is a local development candidate, RELEASE HOLD. No network is required for the installed dependencies. The optional FLINT adapter is not qualified in this environment; absence does not silently switch an A11 run to Python. A10 remains the explicit portable reference mode.

Requirements: Python 3.13 (tested), Linux /proc, g++ with C++17, GMP and GMP C++ runtime and development headers (tested GMP 6.3.0). The package contains the locally compiled shared object and its complete project source, but not the GMP system libraries. Verify the package first. For other environments build from source and create a NEW job; the binary is platform-specific. Check the applicable GMP licensing and deployment obligations before redistribution. Existing jobs are runtime-bound, not a portable checkpoint format.

```sh
sha256sum -c SHA256SUMS
python -ESsB -m unittest -v test_a11
python -ESsOB -m unittest -v test_a11
python -ESsB -m unittest -q test_a10
# if rebuilding intentionally (changes the integrity subject):
sh native/build.sh
# use new job path for the native profile
python -ESsB a11_job.py a10_examples/claim.json my-a11-job.json --work 17 --total 65 32 120 16000000
python -ESsB a11_job.py a10_examples/claim.json my-a11-job.json --work 16
python -ESsB a11_job.py a10_examples/claim.json my-a11-job.json --inspect --replay
```

A11 uses the original A10 generator; the verification worker swaps only its positive-definiteness kernel. Inspection replay uses the pure Python verifier. All A10 budget semantics and limitations still apply. The native kernel checks integer input size, symmetry and exact divisibility, charges four selected arithmetic operations per elimination update and enforces conservative intermediate bit bounds. GMP internals and conversion/OS overhead are not fully metered. Runtime identity includes the compiled library, source and mapped GMP dependency file hashes; this is not authentication or a trusted software loader. The native library is loaded by the trusted supervisor for identity checks, outside worker limits. Do not use untrusted binaries.

Benchmark: `python -ESsB benchmark_a11.py 0 24` (split as 0 8, 8 16, 16 24); `python -ESsB benchmark_a11.py 3 4 7`; `python -ESsB benchmark_native_a11.py`. Raw JSONL retained. The microbenchmark includes denominator clearing and native boundary conversion, with selected integer metering but without the Fraction monkeypatch used in the full runner. Four fixed SPD fixtures, 31 paired repetitions each; not a general throughput claim. The full runner includes verification and persistent job overhead; CPU affinity fixed, order alternated, no hardware matrix or energy measurement.

The optional `flint_positive_integer` function is an independent leading-principal-minor oracle using python-flint. Its test skips explicitly when the module is unavailable. It is not integrated into production verification, and its internal arithmetic is not metered. Do not treat it as qualified until the real backend is exercised.
