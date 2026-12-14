# Security policy

## Supported versions

| Version | Status |
|---|---|
| A17g (current `main`) | supported for security reports |
| A3 to A17f | historical, kept byte-identical inside `engine/`; no fixes |

Cleangine is research software under **RELEASE HOLD**. There is no production release.

## Reporting a vulnerability

Please use GitHub's **private vulnerability reporting** ("Security" tab, "Report a vulnerability").
Do not open a public issue for security problems. If that form is unavailable, open a public issue
titled "security contact" **without any details**, and we will arrange a private channel.

- This is a one-person research project: we aim for a first answer within 7 days and an
  assessment within 30 days, on a best-effort basis.
- Coordinated disclosure: we ask for up to 90 days before publication and will credit you unless you
  prefer otherwise.
- Good-faith research that respects this policy, stays on your own systems and copies of the code, and
  does not access other people's data is welcome; we will not pursue it.

## Scope and known limits

The engine is a local, offline tool. The following are documented limits, not vulnerabilities:

- The worker subprocess runner is for **trusted local workers**. It is not an OS sandbox.
- Workspace keys and pins are the **operator's responsibility**. There is no key isolation or
  encryption at rest yet (release gate `key_isolation_and_encryption: OPEN`).
- There is no protection against a full rollback with an old pin, and historical APIs remain callable.
- Global resource limits (CPU, memory, process tree) are open (`global_resource_limits: OPEN`).
- Archive integrity (`SHA256SUMS`) shows that bytes are unchanged, not who made them.
- `engine/native/libcg_gmp.so` and `libcg_tensor.so` are **prebuilt binaries** loaded with `ctypes`.
  Their sources and build scripts sit next to them (`bareiss.cpp`, `tensor.cpp`, `build*.sh`); CI
  rebuilds them from source on a pinned Debian image with a fixed snapshot.debian.org toolchain
  (`ci/native_rebuild.sh`, versions in `ci/native_buildinfo.txt`) and requires byte identity
  (job `native-rebuild`).
  If you do not want to trust the shipped bytes, run the build scripts yourself before using the engine.

Reports that bypass a gate the documentation claims to enforce (for example: a verifier
accepting a certificate it should reject, or A17g `strict_records` accepting a case whose
executed profile differs from its plan) are in scope and welcome.
