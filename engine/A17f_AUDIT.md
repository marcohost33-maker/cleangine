# A17f audit | 2026-12-14

## Findings and corrections
A17d `perform` operates a complete case via A17c `run`; pre-existing partial case folders reject retry. A17e reconciliation permits an already complete case with independently retained report and register pins, not intra-case continuation. A17f adds one explicit operation per call, authenticating workspace and case heads, exact event-prefix arguments and resource contracts before continuation. Uses original W.write and W.verify_case at finalization, preserving existing schema and A17e evidence export. Failed/abandoned or running authority events are not retried. Historical partition explicitly flagged if a newer compute is committed. No additional scientific certificates manufactured by recovery.

## Verification
- 659 A17e manifest entries verified before and after implementation.
- 18 new test methods normal and optimized; 32 existing A17d/e methods fresh normal. Real SIGKILL after durable reserve; simulated interruption after inner reserve before register finish, and after report publication before workspace commit. No physical power interruption or SIGKILL during native computation.
- 11 actual Tk actions under Xvfb, including create/reserve/start, 4 per-epoch steps, finalize, inspect, export, verify. Actual visible output and screenshot. Initial screenshot capture via ImageMagick failed due to missing X11 delegate, switched to Pillow, full smoke reran successfully. No Windows or accessibility certification. New console is separate from original Studio editors.
- 5 paired complete 2-epoch cases (3 diagonal, 2 Companion4), fixed single CPU, alternating order; identical final certificate digests, exact intervals and reservation vectors. Medians A17d 1938.336102 ms, A17f 2117.698471 ms; median paired ratio 1.167510445513025. Small sample, no general performance claim; elapsed includes step validation, excludes human/UI and post-run comparison. No assertion of identical authority receipt bytes or runtime telemetry.

## Design evidence
SQLite atomic commit applies at a single database boundary; the separate register and workspace require explicit recovery (https://www.sqlite.org/atomiccommit.html). Tk long operations use worker thread and result queue; UI widgets on main thread (https://docs.python.org/3/library/tkinter.html#threading-model). Plan, run and artifact provenance are distinct (https://www.researchobject.org/workflow-run-crate/requirements); full profile conformance not claimed.

## Open gates
Partial creation, RUNNING worker recovery, FAILED/ABANDONED cases (no retry), proof/export maintenance global accounting, external pin retention and independent monotonic anchor, keys inside case sessions, same-user bypass, native Windows/mobile, Lean/FLINT, SBOM/licenses, hardware power-loss, target repository integration, original R30. A17f status checks do not freshly replay maths; detached verify uses A17e fresh dual replay. No autonomous adaptive scheduling. No remote writes in this round. RELEASE HOLD.
