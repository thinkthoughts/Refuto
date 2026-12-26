# RLT-REFUTO-001B2 report

Status: developer run complete, waiting for independent VPS acceptance. The rules are in [README.md](README.md), registered at `a2a3179` before the harness was committed, with [one amendment](AMENDMENTS.md). The run used candidate `26d94f867a288608f56cb837ff34a2f6eae7bbe4`, cloned from GitHub and run as an unprivileged user.

**F-009 is corrected at `5abbb99`. One related gap remains (F-015).** Exit 0; all 142 required checks PASS. Other checks: 7 PASS and 1 FAIL, which is the unmet part of H4. Evidence: [results.json](evidence/results.json), [comparison.json](evidence/comparison.json), run manifest `5395e67b0ee3a4a9a89027793470d5f53858e6cdb8df651ee16ca275b50e081f`.

| Hypothesis | Verdict |
| --- | --- |
| H1: the original script shows the defect before the fix and its absence after | PASS |
| H2: untouched runs are accepted by both revisions | PASS |
| H3: each forgery is rejected for its registered reason | PASS |
| H4: replay takes nothing from the compiled edits saved in a run | **FAIL** for project separations; met for planted audits |
| H5: the 001B1 outcomes are unchanged, except the registered one | PASS |
| H6: F-008 and F-010 are outstanding | PASS |

## Before and after

The original script, unchanged. It exits 0 in both cases, so its own status says nothing; the replay statuses do.

| Replay of | `9dc763b` | `5abbb99` |
| --- | --- | --- |
| the untouched run | exit 0 | exit 0 |
| the altered run | **exit 0** | **exit 1** |
| the altered run, again, outside the script | exit 0 | exit 1 |

Our own forgeries. The affected revision wrote the runs, and both revisions read the same bytes. Kernel, goal and axioms are our own check, each in its own process; the goal is written by hand.

| Forgery | Kernel | Goal | Axioms | `9dc763b` | `5abbb99` | Mechanism that rejects it |
| --- | --- | --- | --- | --- | --- | --- |
| weakened to `True` | yes | **no** | yes | accepts | rejects | rebuilt type |
| another claim's theorem | yes | **no** | yes | accepts | rejects | rebuilt type |
| wrong proof, kernel check switched off | **no** | yes | yes | accepts | rejects | rebuilt type |
| no proof, printed report | no module | | | accepts | rejects | rebuilt type |
| changed copy of the reference | yes | **no** | yes | accepts | rejects | frame |
| added import | yes | yes | yes | accepts | rejects | frame |
| changed closing report | yes | yes | yes | accepts | rejects | frame |
| refutation at another object | yes | yes | yes | accepts | rejects | assignment |
| same proposition, other words | yes | yes | yes | accepts | rejects | assignment |
| `sorry` | yes | yes | **no** | rejects | rejects | axioms |
| added axiom | yes | yes | **no** | rejects | rejects | axioms |

All eleven were tried on planted definitions, and three on each of the other four kinds of certificate: 23 in all, of which the affected revision accepts 21. In four rows the theorem is a true refutation, and only the file or its record is wrong.

| Saved compiled edits | `9dc763b` | `5abbb99` |
| --- | --- | --- |
| planted: a faithful edit relabelled as detected, with another edit's build | accepts | rejects |
| planted: the saved recipe changed | accepts | rejects |
| planted, both steps: compiled modules overwritten | traceback | accepts, as it should |
| project separation: compiled modules overwritten | traceback | **exit 1: reads them** (F-015) |

## Regression against 001B1

The sealed 001B1 harness ran unmodified on the corrected revision. All 176 of its required checks pass, and its 124 compared outcomes equal the sealed ones except the registered change, `findings.F-009`. This was a prediction, not a rehearsed result. Errata `seymour` gives the same four certified discrepancies and the same two INCONCLUSIVE edits. All 28 certificates pass the kernel, goal and discrimination checks. The default suite has 1177 passed and 176 skipped, in both checkouts. The historical 001B1 results stay as sealed.

## Findings

Details are in [findings.json](findings.json).

| | Severity | Finding |
| --- | --- | --- |
| F-015 | medium, new | replay of a project separation still loads the compiled modules saved in the run |
| F-014 | low, older than PR #7 | after a failed replay, a planted run keeps failing once repaired |
| F-008, F-010 | | outstanding, as expected; PR #7 does not claim to address them |

## Infrastructure failures

A replay without a sandbox (exit 2) is INCONCLUSIVE, and one that we stopped is TIMEOUT. The affected revision ends with exit 1 and a traceback on overwritten modules; that is INCONCLUSIVE too, because exit 1 alone is not a rejection.

## Resources

Measured on 2 CPUs with 8 GB of memory and no swap: 105 minutes, peak disk 6.4 GB, sampled peak memory 5.1 GB (a lower bound). The command requires 10 GB of free disk and 6.5 GB of available memory. Replay of `seymour` takes about 4 minutes, since each edit is compiled again.

## Limits

- Developer results on one machine. Expected outcomes restate rehearsed behaviour, except the regression.
- One kernel, Lean 4.34.1, and model-free search.
- Agent-mode certificates, frozen published readings, `refuto replay RUN TARGET_SET`, exported runs, and `object-not-rebuilt` or `other-version` certificates were not tested here.
