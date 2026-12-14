# Security policy

## Supported versions

| Version | Status |
|---|---|
| A17g (current `main`) | supported for security reports |
| A3 to A17f | historical, kept byte-identical inside `engine/`; no fixes |

Cleangine is research software under **RELEASE HOLD**. There is no production release.

## Reporting a vulnerability

Please use GitHub's **private vulnerability reporting** ("Security" tab, "Report a vulnerability").
Do not open a public issue for security problems. You can expect a first answer within 7 days.

## Scope and known limits

The engine is a local, offline tool. The following are documented limits, not vulnerabilities:

- The worker subprocess runner is for **trusted local workers**. It is not an OS sandbox.
- Workspace keys and pins are the **operator's responsibility**. There is no key isolation or
  encryption at rest yet (release gate `key_isolation_and_encryption: OPEN`).
- There is no protection against a full rollback with an old pin, and historical APIs remain callable.
- Global resource limits (CPU, memory, process tree) are open (`global_resource_limits: OPEN`).
- Archive integrity (`SHA256SUMS`) shows that bytes are unchanged, not who made them.

Reports that bypass a gate the documentation claims to enforce (for example: a verifier
accepting a certificate it should reject, or A17g `strict_records` accepting a case whose
executed profile differs from its plan) are in scope and welcome.
