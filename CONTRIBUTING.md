# Contributing

Thank you for your interest. Cleangine is research software under RELEASE HOLD.

## Before you start

- Read `README.md` and `docs/ADR-001_repository-import.md`.
- Files in `engine/` are pinned by `engine/SHA256SUMS`. **Do not edit historical files in place.**
  A change is a new, additive stage (new module, new test file, new manifest), the way A3 to A17g grew.

## Development setup

Linux or macOS, Python 3.12 or newer, standard library only:

```sh
cd engine
sha256sum -c SHA256SUMS --quiet
python -B  -m unittest discover -p "test_*.py"
python -OB -m unittest discover -p "test_*.py"
```

Windows is not supported (the engine uses `fcntl` and `resource`).

## Pull request checklist

- [ ] The full suite passes in normal mode and with `-O` on Linux.
- [ ] A new guard comes with a test that fails when the guard is removed (and passes when restored).
- [ ] No historical file in `engine/` changed; new files get their own manifest entry.
- [ ] Claims in docs name their scope (what was run, where, with which result).
- [ ] No secrets, keys or personal data in commits, examples or logs.

## Security

See `SECURITY.md`. Please report vulnerabilities privately.
