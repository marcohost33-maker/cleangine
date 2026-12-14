# Cleangine Assurance A7 — Adaptive polynomial proof and coupled Bernstein margin

13.12.2026 | PASS_SCOPED / RELEASE HOLD | Python standard library, offline

A7 adds a separate certificate profile and leaves A6 payload files unchanged. A6_baseline.zip preserves the complete source release. The old SHA256SUMS is retained as A6_SHA256SUMS.txt. See A7_AUDIT.md for mathematical assumptions and limits.

## Run from extracted directory

```sh
python -B -m unittest -q test_a3 test_a4 test_a5 test_a6 test_a7
python -OB -m unittest -q test_a3 test_a4 test_a5 test_a6 test_a7
python -B run_a7.py examples/companion-6.json coupled 60
python -B run_a7.py examples/householder-8.json coupled 120 examples/householder-8-basis.json
python -B a7_generate.py examples/companion-4.json coupled > cert.json
python -B a7_verify.py examples/companion-4.json cert.json
python -B benchmark_a7.py --all --k 2
python -B benchmark_a7.py --id companion-4 --k 2 --repeat 9
```

`a6` mode = adaptive A5/A6 policy, `coupled` adds strict coupled Bernstein positivity. Both use the same declared witness bank and optimize under the claim depth and leaf budget. `grid_generate.py` remains the faster fixed-grid mode. `run_a7.py` uses trusted local child processes with bounded output and a common deadline; no OS sandbox or full resource isolation is claimed. All claims use the existing cg-a3-claim-v1 contract, dimensions 1–8, depth 0–6, leaf budget 1–128. Candidate basis hints are optional and validated exactly; automatic basis discovery is not included.

The verifier independently reconstructs baseline labels and the DP front, checks both split axes and rejects missing/extra nodes. Generator and verifier share the exact polynomial proof kernels, and separate direct matrix evaluation tests check them. Optimality is for the declared bank, deterministic classification order and stop-on-classified policy, not all mathematical proofs. No claim of bank exhaustiveness. The semantic digest identifies the claim/policy/front, not the full proof map. The certificate digest and bank digest identify the concrete supplied evidence; they are not external attestation. No Lean or native FLINT qualification. No writes to original repository or Drive.
