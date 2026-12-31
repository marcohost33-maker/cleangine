# ADR-009: The planned search in jobs and workspaces, as a profile in its own directory

Status: **proposed, implemented as an option by stage A17g4** (2026-12-31). It answers the question of ADR-007 the way that ADR recommends. Merging
the stage is the owner's decision to offer it; nothing existing changes and nothing uses it by itself.

## Context

The search of A17g2j gives better certificates from fewer probes, but only as a standalone run. Whatever has limits, a ledger, a workspace or a
project (A15 to A17g3b) runs `a9_search`. The generator is named in two lines of `a15_worker.py`. It cannot simply be exchanged there:

- delivered files are frozen (ADR-002), and archived jobs name their digests;
- every layer binds the files in its own directory by digest and starts its workers from there: the job (`runtime_identity`), the store and the authority
  (`code`), the workspace and the reports. That is wanted. A result has to name the program that made it.

## Options

| option | for | against |
|---|---|---|
| edit the delivered worker | two lines | breaks ADR-002 and every archived job |
| copy the stack under new names | no new idea | 22 modules, 2400 lines twice, every correction to be made twice |
| exchange the generator in the running process | short | workers are processes of their own, and the ledger would store digests of files that are not what ran |
| a switch in a new worker, job, store, authority, workspace | one stack for both | the same copy, and one more input that decides what a result means |
| **derive a directory: the delivered files byte for byte, a few lines exchanged, every digest recorded** | all delivered checks run unchanged and bind what really runs; the difference is six short replacements that can be read | files are produced when they are needed; one more program between user and command |

## Decision

1. The last option, `engine/a17g4_profile.py`. The six replacements are in `EDITS`; each delivered text must occur exactly once. The digests of all
   64 files are in `A17g4_PROFILE.json`. Anything else is neither built nor accepted.
2. **The name is part of what is authenticated.** Jobs, plans, reports and workspaces of the profile have schema names of their own. These names are inside the
   content that digests and keys cover, so no separate marker can be dropped or exchanged. Each profile refuses the other's plans, jobs and
   workspaces, before a start is counted.
3. **Limits and reservations are the delivered ones.** Both verifiers, the receipts and the no-refund rule stay as they are.
4. **The directory is not state.** `run` makes a private one for each command and removes it. The contents do not depend on the place, so workspaces
   made with one copy open with every other.
5. **The project ledger of A17g3b is the same file in both profiles.** One project can limit cases of both.
6. The delivered search is not part of the directory. There is no fallback: a planned run that fails is a failed run.
7. **The search ends with a certificate before the calls of the job run out** (`engine/a17g4_search.py`). In the first registered round one job of 160 was lost
   because the search knew a limit of probes only. Raising the limit of a job was not considered further, because it is a new contract for every project.
8. Only this search is offered, not the one of A17g2h (ADR-007).

## Consequences

- A profile, once merged, never changes. Another generator, or another decision rule (ADR-008), is another record with other names.
- Results of both profiles cannot be mixed in one decision of A17g: `decide` reads workspaces of its own profile only. An existing project stays with
  the delivered profile or starts again with new workspaces.
- What the search reports about its plan (confirmed, or stopped by probes or calls) is not stored; a job knows three fields of the generator report. Whether
  the plan was confirmed can be seen by repeating the run.
- The four Tk consoles are not part of the profile.
- Certificates that prove more take longer to verify. For n = 8 the independent verifier used up to 2.7 of its 4 s of CPU time. On a host half as fast, some
  jobs with n = 8 would fail by time, which this stage did not try.
- **ADR-004 (capped single epoch) is not needed in this profile.** Its purpose was one epoch instead of several where the arithmetic limit
  allows it. Here one epoch of 33 probes is enough; the measurement is in `engine/A17g4_README.md`. For the delivered profile ADR-004 stays open.

## Questions for the owner

- Use the planned profile for new projects? **Recommendation: yes, with one epoch of 33 probes.** This is the consequence that was registered for the case that
  H1 to H5 are not falsified. Round 1 had falsified two of them; after the correction round 2, with 160 other claims, falsified none: all plans completed, the interval is
  64 % narrower at the same reservation and 37 % narrower than with three delivered epochs, on no claim wider. The verifiers need more CPU time for it.
- If yes: can ADR-004 be closed as no longer needed?
