# Cleangine Assurance A6 — Polynomial Region Certificates

13.12.2026 | local reference lane | PASS_SCOPED / RELEASE HOLD

A6 extends A5 with a new, separate fixed-grid region-proof profile. All inherited Python files are byte-identical to the A5 package. A5's full Pareto solver and A3–A5 wire formats remain available and unchanged. A6 is not a claim of global optimality or of native/formal qualification.

## Offline execution (Python 3.10+, standard library)

From a freshly extracted directory:

```sh
python -B -m unittest -q test_a3 test_a4 test_a5 test_a6
python -OB -m unittest -q test_a3 test_a4 test_a5 test_a6
python -B run_a6.py examples/companion-8.json 3 30
python -B run_a6.py examples/householder-8.json 3 30 examples/householder-8-basis.json
python -B grid_generate.py examples/companion-8.json 3 > cert.json
python -B grid_verify.py examples/companion-8.json cert.json
python -B benchmark_a6.py --k 2 --all --repeat 1
python -B benchmark_a6.py --k 3 --repeat 1
python -B benchmark_a6.py --k 2 --id householder-8 --repeat 31
```

Grid `k` means 2^k cells on each axis (k=0..3), with `2*k <= claim.depth` and `4**k <= claim.budget`. The optional real rational orthogonal basis is a candidate hint, not trusted input. The Householder fixture hints use the known construction of the benchmark; no automatic basis-discovery claim. The verifier checks orthogonality and recomputes the transformed matrix and polynomial residual. Grid rows use a fixed x-major/y-minor ordering. The entire cover and exact fractions are reconstructed. UNKNOWN is retained when no proof is available. No claim of completeness of the classifier or optimum over all partition trees.

A6 uses a trusted exact proof kernel shared by candidate acceptance and verification; the proposal recurrence itself is separate. The verifier does not import `poly_generate`. The subprocess runner is for trusted local workers, not an OS sandbox. A5 still supplies independently reconstructed fixed-policy DP optimality when that is required. Native FLINT and Lean are not installed or qualified in this environment.

The 20 saved benchmark certificates in `proofs_k2/` and `proofs_k3/` were reverified after fixing factor-list validation. `runner_example.json` is a real full two-worker run. `MEASUREMENTS.json` summarizes raw benchmark observations, not hypothetical speedups. `A5_baseline.zip` is the unchanged A5 archive. `SHA256SUMS` checks delivered bytes, not independent origin. No repo writes, Drive uploads or releases.
