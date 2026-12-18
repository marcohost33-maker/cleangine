# ADR-003: Corrections to frozen, measured or pre-registered stages

Status: accepted with stage A17g2d (2026-12-17), subject to the owner's merge review. Extends ADR-002; changes no rule of it.

## Context

A merged stage is frozen (ADR-002). Two further bindings exist since A17g2:

- a measurement file names the SHA-256 of the code that produced it
  (`A17g2b_MEASUREMENTS.json`, `code_sha256`);
- a pre-registration names the SHA-256 of the code that runs and analyses the study
  (`A17g2c_PREREGISTRATION.json`, `A17g2d_PREREGISTRATION.json`).

Review of A17g2b and A17g2c raised three findings on such files: printed area bounds that do
not enclose the area (`a17g2b_oracle.py`), and a static-analysis alert on the file mode of
write-once outputs (`a17g2b_study.py`, `a17g2c_study.py`). The question was what a clean
correction looks like in each case: an erratum without a code change, a follow-up version with
a new pre-registration and new runs, or a justified dismissal.

Editing the file is not an option in any case. It would break the stage manifest, and it would
make the stored measurement or registration refer to code that no longer exists.

## Decision

A finding is classified by what it could have changed. The class decides the remedy.

| Class | What is wrong | Remedy | New runs |
|---|---|---|---|
| R, report | a printed or stored value that no decision, verdict or hypothesis reads | additive erratum in the next stage | no |
| A, analysis | the analysis of stored rows (a pure function of them) | corrected analysis beside the registered one, listed as a deviation | no |
| M, measurement | a stored measurement, or an input of a decision or hypothesis | follow-up stage with corrected code and new files; the old files stay and are marked superseded | yes |
| S, static alert | a pattern flagged by a scanner | judged in the delivered use: dismissed with a written reason, or treated as class M or as a security report (`SECURITY.md`) | depends |

Rules that hold for every class:

1. **The frozen file stays byte-identical.** The correction is a new file in a later stage
   (ADR-002: "Corrections to delivered documents").
2. **An erratum is checkable by machine.** It reproduces the defect from the stored data with the
   frozen code (so the defect is shown, not asserted), shows what is unaffected, and gives the
   corrected values. A test recomputes it. Model: `engine/a17g2d_bounds.erratum`.
3. **Stored data are never overwritten or repeated to obtain a different value.** A class M
   follow-up writes new files.
4. **A confirmatory test is not repeated on data that have been seen.** If a class M defect
   touches a pre-registered hypothesis, the follow-up registers again and tests on families that
   have not been run. A rerun on the same families is exploratory and labelled so.
5. **Deviations from a pre-registration are listed**, each with type, reason, timing (before or
   after the held-out data were seen) and effect on every hypothesis. The registration file is
   not edited. A deviation that is disclosed can be weighed; one that is found later by a
   reviewer cannot.
6. **A dismissed alert names its reason where the code is audited** (stage audit), not only in
   the scanner. New code avoids the flagged pattern where that costs nothing.

## Application to the three findings

- **Printed area bounds (`a17g2b_oracle.py`, line 130): class R.** The verdict is decided with
  exact rationals; only the two printed strings are truncated. Erratum
  `engine/A17g2d_ERRATUM_A17g2b.json`: 126 stored rows, 126 reproduced as truncations, 126
  verdicts unchanged, 122 printed pairs proven not to enclose, corrected outward-rounded bounds.
  No rerun: the engine runs are not affected.
- **File mode 0o644 (`a17g2b_study.py` line 217, `a17g2c_study.py` line 253): class S,
  dismissed.** The call is `os.open(path, O_WRONLY | O_CREAT | O_EXCL, 0o644)` for study outputs
  that are committed to a public repository. They hold no secret, the process umask can only
  narrow the mode, and `O_EXCL` prevents writing through an existing file or link. The query
  targets files that should be readable by their owner only; that is not the case here.
  `a17g2c_study.py` is named by hash in a pre-registration, so a cosmetic edit would cost more
  than it gains. New code (`a17g2d_study.write_new`) uses `open(path, 'x')` and sets no mode.
- **Had the truncation entered a verdict**, it would have been class M: new stage, new
  measurement file, the 120 audit runs repeated, the old file marked superseded.

## Consequences

- Reviewers can ask one question per finding: which class, and is the remedy of that class
  complete.
- Errata accumulate as files. That is intended; the register of a stage lists them
  (`A*_PR_NR.tsv`).
- The classification is a judgment. It is written down per finding in the stage audit so that
  it can be challenged.

## Sources

- Willroth, Atherton: "Best Laid Plans: A Guide to Reporting Preregistration Deviations",
  Advances in Methods and Practices in Psychological Science, 2024 (type, reason and timing of
  each deviation; undisclosed deviations are what damages trust).
- CodeQL query help `py/overly-permissive-file` (CWE-732): recommends owner-only access for
  files that need protection.
- Outward rounding of printed interval endpoints: standard practice of interval arithmetic
  (lower end rounded down, upper end rounded up), cf. IEEE Std 1788-2015 on interval I/O.
