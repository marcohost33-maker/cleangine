# Registers

| file | content |
|---|---|
| `CG_FORMULAS_METHODS_REST.tsv` | formulas and methods that no stage of `engine/` holds, each with its code and its check |
| `CG_CONTROL_TOPICS.tsv` | the 28 controls in eleven topics, with state and next step |
| `CG_CONTROLS_C13_C28.tsv` | the texts of controls C13 to C28, word for word. C01 to C12 are in `engine/CG_COMPLIANCE.tsv` |

`scripts/tests/test_registers.py` checks that every number exists once and has its text, and that code and checks exist.

## Where the control texts come from

C13 to C22 are from the matrix of the stages A9 to A17d, C23 to C28 from the one of A17e to A17g. Another reviewer took them from the
workbook of the project on 2026-12-25; both copies are identical byte for byte. They describe the state at the time they were
written: C16, C25 and C28 name an anchor and a project budget as open, which A17g3 has built since then (not accepted yet), and C28 names Lean
and FLINT, see `formal/README.md`. The texts are not changed; the present state is in the topics.

## Logging under the Swiss data protection ordinance (C03, C13, C27)

Not legal advice, and nothing here says that the ordinance applies to a use of Cleangine.

- C13 names 29 October 2025. That is the date of the decision; the change is in force since **1 December 2025**, and that is the date that counts for the
  transitional rule.
- Federal bodies: for processing planned or begun before, the assessment of logging is due by the end of 2026, and logging, where it turns out to
  be needed, by the end of 2029. There is no such period for processing that had to be logged before.
- Private bodies are not covered by that rule. They have a duty of their own under Art. 4(1), for sensitive data on a large scale or high-risk
  profiling if other measures are not enough.

Read through summaries of the [Federal Administration](https://www.bj.admin.ch/de/datenschutz) and of
[datenrecht.ch](https://datenrecht.ch/en/dsv-protokollierungspflicht-fuer-bundesorgane-per-1-12-2025-eingeschraenkt/), not in the official text
(SR 235.11), which has to be read before relying on it.
