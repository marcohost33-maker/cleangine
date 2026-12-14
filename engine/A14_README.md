# Cleangine A14 – independent exact assurance gate
Linux/POSIX, trusted local inputs. No additional Python dependencies. A13 and earlier files retained verbatim; baseline manifest is A13_SHA256SUMS.txt. A14 is a post-verification gate, not the default A13 commit path. Lean and FLINT are NOT_RUN.

```sh
sha256sum -c SHA256SUMS
python -ESsB -m unittest -v test_a14
python -ESsOB -m unittest -v test_a14
python -ESsB -m unittest -v test_a13
python -ESsB a14_gate.py a14_examples/claim.json a14_examples/certificate.json
python -ESsB a14_qualify.py
python -ESsB benchmark_a14.py
```
For a transition, add `--previous previous-certificate.json`. The gate accepts raw claim and certificate objects, not a wrapper or job ledger. Gate output is a new receipt with exact input binding and code digests. It is not a signature, a proof of optimality, or a formal verification result. Limit options: `--memory-mib`, `--cpu`, `--seconds`. Raw `a14_checker.py` is an unmetered library intended for trusted local use. The gate's budget is separate from A13. For Lean candidate review see formal/README.md. See A14_AUDIT.md and A14_MEASUREMENTS.json.
