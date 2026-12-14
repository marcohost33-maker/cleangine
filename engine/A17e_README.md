# Cleangine A17e — Scientific Optimization & proof export
14.12.2026 · Offline Linux/POSIX · RELEASE HOLD.

A17d/A17c/A17b remain available unchanged. A17e is an API/CLI overlay, no new GUI. Exact rational input, dimension 1–8, up to 12 cases, common rectangular domain, inherited case/epoch limits. Run `python3 -B -m unittest -q test_a17e`. Old Studio GUI: `python3 -ESsB a17b_studio.py` (single-model UI); `a17c_studio.py` (sweep UI). See A17d_README.md for creating/reserving/performing a workspace. Retain all heads independently; keys outside workspace for CLI. No automatic retry or refund.

### New local commands
```
python3 -ESsB a17e_cli.py inspect /local/workspace --key /trusted/workspace.key --head HEAD
python3 -ESsB a17e_cli.py reconcile-completed /local/workspace --key /trusted/workspace.key --head RESERVED_HEAD --report-pin REPORT_PIN --register-pin REGISTER_PIN
python3 -ESsB a17e_cli.py export-proof /local/workspace --key /trusted/workspace.key --head HEAD --dest /local/new-proof-directory
python3 -ESsB a17e_cli.py verify-proof /local/new-proof-directory --head EVIDENCE_MANIFEST_DIGEST
```
The reconciliation command requires independently retained final report/register pins, not values extracted from untrusted files. It changes workspace state and returns a new head. The export is create-only, local and explicit; protect claims and model data. Never upload user keys or sensitive input archives. A partial folder without evidence.json is not a complete export; inspect and use a fresh destination. Proof export does not grant writer activation.

### Reproduce included real proof study
```
python3 -ESsB a17e_cli.py verify-proof A17e_demo/proof --head f7baa4100be37ddf56d1d4ad35f39334c6a9bb63e4eb136dbaa2c479d10592d1
```
Original temporary synthetic workspace and keys were removed before this proof was replayed. The archive contains exact inputs/jobs, not authority keys. The external expected digest must be trusted separately for authenticity; using the bundled value demonstrates mathematical replay of that specific package, not independent authorship. Three committed certificates over two cases are checked by two mathematical implementations. One requested epoch was unchanged. Runtime bindings may reject incompatible Python/platform/runtime versions; no silent fallback. `python3 -B demo_a17e.py /local/new-demo` creates a new experiment, `python3 -B benchmark_a17e.py` regenerates measurements in the package directory. Do not regenerate files inside a verified immutable archive if you need to retain its original manifest.

### Scope
The spectral norm threshold is exact; inclusion is sufficient, not necessary. Area bounds only, no geometric topology/global stability/physical claims. The advisory ranking is not predicted gain. Stored-receipt analysis is not a fresh replay; detached fresh replay is not historical authority authentication. Maintenance/read/supervisor budgets not global. No full platform, formal or production qualification. See A17e_AUDIT.md and A17e_RELEASE_GATES.json.
