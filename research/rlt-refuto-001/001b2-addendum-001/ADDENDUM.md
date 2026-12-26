# RLT-REFUTO-001B2: acceptance addendum 001

**Decision, 2026-12-26: accepted with limited scope**, on the original VPS run and a corrective retest taken together.

**The original VPS run failed its contract, and that verdict stands:** 140 required checks PASS and 2 FAIL. The retest is separate evidence and does not turn that run into 142 of 142.

The sealed directory `001b2/` stays byte for byte as committed in `746bb4786733804f84f6034da251d4a6aca2df92`, with the registration frozen at `a2a3179`. The data of this addendum is in [acceptance.json](acceptance.json).

## The runs

| | Developer run | Developer rehearsal | Original VPS run | Corrective retest on the VPS |
| --- | --- | --- | --- | --- |
| Executed by | Claude, in its workspace | Claude, same machine | the operator | the operator |
| Scope | full contract | full contract | full contract | default pytest suite, two checkouts |
| Required checks | 142 PASS | 142 PASS | **140 PASS, 2 FAIL** | outside the contract |
| Time | 6,288 s | 6,070 s | 9,055 s | 68.87 s and 58.17 s |
| Manifest, SHA-256 | `5395e67b0ee3a4a9…` | `787ddf25eefc3293…` | `6ed9d79228d8743909eae157ee2bad27406af2472fac4d5086738cb6f6a6e547` | `53d1fd4c8698727d75a3bf41ce10cfea7d5eaa60ab374fe86b622e209cfe4f1a` |

VPS figures are recorded as the operator reported them. That evidence stays on the VPS, in `/home/dan/rlt-refuto-001b2.mk6GgC` and `/home/dan/refuto-b2-retest.ofvgWg`.

## The two deviations

The operator traced both unregistered regression differences to one cause: AF_UNIX socket paths longer than the system allows, in three pytest tests on each of the two checkouts. In this contract `pr4` and `pr5` name two checkouts of the *corrected* revision `5abbb99`. They are not Refuto PR #4 and PR #5.

From the harness, the two differing rows are `pr4.pytest` and `pr5.pytest`, and the two failed required checks are `regression.outcomes` and `regression.required`, which both read those rows.

| | Default suite, `pr4` | Default suite, `pr5` |
| --- | --- | --- |
| Against the registered criteria | FAIL. An unregistered difference is a FAIL, and the only registered rerun rule covers another test. | FAIL, for the same reason |
| Corrective retest | 1,177 passed, 176 skipped, exit 0 | 1,177 passed, 176 skipped, exit 0 |
| Compared with the developer run | the same counts | the same counts |
| Adjudication | environmental deviation, resolved by the retest | environmental deviation, resolved by the retest |

The explanation is consistent with the harness. It puts the temporary directory inside the workspace, so a longer workspace name makes every socket path longer. The prefix was 40 characters on the VPS, and 22 and 26 in the two developer runs. The retest shortened the paths, and kept the test selection and locked dependencies. The operator reports that the source status was unchanged across each retest, and that all 14 manifest entries verify.

This is registered as **F-016, a defect of our own harness**: it neither bounds nor checks the length of its temporary path, and its start-up check does not name the problem. The workspace suggested in our own instructions gives a prefix of 36 characters, so it carried the same risk.

## H5

H5 says that the 001B1 stages give the same outcomes as in 001B1, except the one registered change.

- **As registered, in the original VPS run: FAIL.** This is kept.
- **On the combined evidence: supported.** The only two unregistered differences have an identified environmental cause, and both suites pass once that cause is removed. The original run reported no other unregistered difference.

The retest was registered before it ran, but after the failure had been diagnosed. It is corrective evidence, and weaker than a complete run that passes at the first attempt. It covered the default suites and no other stage.

## What is accepted

The combined evidence justifies acceptance of the following, at `5abbb99`:

1. **F-009 was independently reproduced on the VPS at `9dc763b`, and PR #7 corrects it.** The checks for the original script (H1), the untouched runs (H2) and the 23 forged certificates (H3) are all required, and all are among the 140 that passed in the original run. The retest plays no part in this.
2. **The registered 001B1 regression shows no change that is attributed to the correction**, apart from the registered one. This relies on the retest for the two default suites.

## What is not accepted

- **H4 remains FAIL.** Replay takes something from the compiled edits saved in a run, for the separation of a project audit.
- **F-015 remains OPEN.** Its dedicated independent reproduction is pending. Its details are kept for the maintainer.
- **F-008 and F-010 remain outstanding**, and F-014 remains open. PR #7 does not claim to address them.
- Agent-mode certificates, frozen published readings, `refuto replay RUN TARGET_SET`, exported runs, and `object-not-rebuilt` or `other-version` certificates were outside the contract.
- One Lean kernel was used, so nothing here is cross-kernel verification.

## Limits of independence

- **Same author.** Claude, an AI model, wrote the contract, the harness, the developer evidence and this adjudication, and had read upstream's change and tests before registering. No third party has reviewed the work.
- **Same harness.** The VPS run is independent of the developer run in machine, operator and execution. It uses the same harness and fixtures, so an error of design in them would appear in both.
- **Same project.** The VPS operator is the project's owner and reported F-009.
- **Reported evidence.** This adjudication rests on the operator's figures and diagnosis. The author has not read the VPS logs, results or retest registration. The names of the failed checks are inferred from the harness, as marked in `acceptance.json`.

## Upstream communication

[UPSTREAM-REPLY.md](UPSTREAM-REPLY.md) replaces the draft in `001b2/`. It has not been posted at the time of sealing.
