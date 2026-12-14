# Cleangine Assurance A8 — local reference
Python standard library. Run from this directory. A7 policy and all previous files preserved (A7_SHA256SUMS.txt).

```sh
python -B -m unittest -q test_a8
python -OB -m unittest -q test_a8
python -B -m unittest -q test_a3 test_a4 test_a5
python -B -m unittest -q test_a6 test_a7
python -B run_a8.py examples/companion-6.json 65 60
python -B run_a8.py examples/householder-8.json 65 60
python -B benchmark_a8.py
python -B repeat_a8.py companion 4 5
```
A8 is a soundness-only, probe-budgeted heuristic, not the A7 complete Pareto mode. It can be worse at the same maximum leaves. A8 does not independently attest work telemetry and does not provide a hard realtime or OS sandbox. Use A7 for its fixed-bank Pareto claim. No native FLINT / Lean / R30 / Windows qualification. Synthetic data only, no production release. Re-running benchmarks writes new measurements: work on a copy of the archive, retain original evidence.
