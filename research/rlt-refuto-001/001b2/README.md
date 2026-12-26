# RLT-REFUTO-001B2: independent post-fix verification of F-009

Registered 2026-12-25, before the acceptance harness was committed. [registration.json](registration.json) holds the pins, fixtures, cases and expected outcomes; this file holds the rules.

## Question

Upstream confirmed F-009 ([issue #6](https://github.com/pae-labs/Refuto/issues/6)) and merged a correction ([PR #7](https://github.com/pae-labs/Refuto/pull/7), `5abbb99`). Does `refuto replay` now reject a certificate that does not match its claim, for the right reason, while it still accepts honest runs? Does everything accepted in 001B1 still hold?

## Disclosure

Upstream's change and tests were read, and the cases below were rehearsed, before registration. The outcomes therefore restate rehearsed behaviour, and the formal and VPS runs test reproducibility. The full 001B1 regression was not rehearsed on the corrected revision, apart from replaying one earlier Errata run; its registered outcome is a prediction.

## Hypotheses

- **H1.** Our original script, byte for byte, shows the defect at `9dc763b` and its absence at `5abbb99`.
- **H2.** Both revisions accept every untouched run, including runs that the affected revision wrote.
- **H3.** The corrected revision rejects each registered forgery, and names the registered reason.
- **H4.** Replay on the corrected revision takes nothing from the compiled edits saved in a run.
- **H5.** The 001B1 stages give the same outcomes as in 001B1, except the one registered change.
- **H6.** F-008 and F-010 are outstanding. PR #7 does not claim to address them.

## Method

The affected revision writes three runs from the synthetic fixtures. Each case changes a new copy of a run, and **the same bytes** go to both revisions. The five kinds of mechanical certificate are covered: planted definitions, planted separation, project definitions, project open statement, and project separation.

| Mechanism in PR #7 | Cases that need it |
| --- | --- |
| Certificate frame | changed-reference, added-import, changed-report |
| Clean verification against the rebuilt type | weakened, other-claim, unchecked-kernel, forged-report |
| Recorded assignment | other-object, reworded |
| Edits rebuilt from the saved recipe | forged-detection, changed-recipe, and three runs with damaged compiled output, which must be accepted |

`reworded`, `added-import` and `changed-report` are true refutations. Rejecting them is a statement about the file, not about the mathematics.

## Our own check

It uses no Refuto code, and it does not believe what a certificate prints. In a freshly built project, each certificate is compiled to a Lean module, and then other processes judge the module:

1. **Artifact integrity**: the file's digest is the one recorded for the untouched run.
2. **Kernel acceptance**: `leanchecker` replays the module through the kernel.
3. **Goal correspondence**: a new Lean file proves the goal written by hand in the registration from the certificate's theorem.
4. **Permitted axioms**: `propext`, `Classical.choice` and `Quot.sound` only.

The four are reported apart, and each forgery has a registered pattern. All of this is one kernel, Lean 4.34.1.

## Outcomes of a replay

| Outcome | Condition |
| --- | --- |
| ACCEPTED | exit 0 |
| REJECTED | exit 1, no traceback, and a message with the registered reason; for a certificate, also its key |
| INCONCLUSIVE | anything else, including a traceback, a sandbox failure, or exit 1 for another reason |
| TIMEOUT | stopped by our time limit |

An infrastructure failure is therefore never a rejection. Two controls check this: a replay without a sandbox, and one that we stop. Exit statuses of the replays inside the original script are recorded apart from the script's own status, and the altered run is then replayed again directly.

Check statuses are `PASS`, `FAIL`, `INCONCLUSIVE`, `UNSUPPORTED` and `TIMEOUT`. Exit status: 0, every required check is PASS; 1, a required check is FAIL; 3, no FAIL but a required check is something else; 2, the run could not start, with each missing tool or resource named.

## Regression against 001B1

The sealed 001B1 harness runs unmodified, with the corrected revision in the place of PR #4 and a second checkout of it in the place of PR #5. Its contract and history stay as they are: each outcome is compared with the sealed 001B1 result of the same name. Registered change: `findings.F-009`, from PASS to FAIL, because that check passes when the defect is present. Any other difference is a FAIL here, except for the two registered searches that may or may not finish in time.

## Limits

- Agent-mode certificates, frozen readings of published statements, `refuto replay RUN TARGET_SET`, exported runs, and `object-not-rebuilt` and `other-version` certificates are outside this contract. Upstream tests some of them.
- Upstream's tests run as part of the regression. They are not counted as independent evidence.
- Replay trusts the saved references, plan and recipe, the project and the toolchain, as upstream documents. Changes to those are outside F-009.
- Nothing here is cross-kernel verification, and a search without a finding shows nothing.
