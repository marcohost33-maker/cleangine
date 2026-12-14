# Contributing

Thank you for your interest. Cleangine is research software under RELEASE HOLD.

## Before you start

- Read `README.md` and `docs/ADR-001_repository-import.md`.
- Files in `engine/` are pinned by `engine/SHA256SUMS`. **Do not edit historical files in place.**
  A change is a new, additive stage (new module, new test file, new manifest), the way A3 to A17g grew.
  The stage lists its files in `engine/<STAGE>_SHA256SUMS` (same line format) and pins that manifest with
  one line in `ci/stage_manifests.sha256`; see `docs/ADR-002_additive-stage-manifests.md`. A17g2 is the
  first stage added this way.

## Development setup

Linux x86-64, Python 3.12 or newer, standard library only (macOS and Windows are not supported):

```sh
(cd engine && sha256sum -c SHA256SUMS --quiet)
python -B scripts/run_suite.py       # one interpreter per test module
python -B scripts/run_suite.py -O    # assertions stripped
```

Do not judge a change by one `unittest discover` process over all modules: stages share worker state and
wall-clock budgets (see README, Tests). A new host-bound test belongs in `ci/host_bound_tests.txt` with a
comment that names its binding marker.

Windows is not supported (the engine uses `fcntl` and `resource`).

## Pull request checklist

- [ ] The full suite passes in normal mode and with `-O` on Linux.
- [ ] A new guard comes with a test that fails when the guard is removed (and passes when restored).
- [ ] No historical file in `engine/` changed; new files get their own manifest entry.
- [ ] Claims in docs name their scope (what was run, where, with which result).
- [ ] No secrets, keys or personal data in commits, examples or logs.

## Security

See `SECURITY.md`. Please report vulnerabilities privately.
