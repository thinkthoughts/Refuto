# RLT-REFUTO-001B1 report

Status: developer run complete, waiting for independent VPS acceptance. The rules are in [README.md](README.md), frozen at `ecfe52a` before the harness existed. The run used candidate `1716cd5f3dec137d8c11b7573bbc5841faa815d3`, cloned from GitHub and run as an unprivileged user.

**Result: exit 0; all 196 required checks PASS.** Other checks: 20 PASS, 4 INCONCLUSIVE, 8 UNSUPPORTED, 1 FAIL (F-012, an outcome that the contract asked for). Evidence: [results.json](evidence/results.json), manifest `a103a3593aebe14ec5c86585de7e695ba540b14fbd1636e98c33f6c3ff9aa499`.

## What was established

The planted audit released in PR #4 runs end to end with real Lean on Linux, on a small control and on Errata's `seymour` development, with the published recipe and frozen reference byte for byte.

| Edit (`seymour`) | Hand label | Statement expression | Original proof | Definitions search, 60 s | Status |
| --- | --- | --- | --- | --- | --- |
| identity | control | same | compiles | nothing found | PASS |
| loops-allowed | equivalent | same | breaks | nothing found | PASS as a control |
| second-may-be-self | equivalent | **changed** (F-012) | breaks | nothing found | PASS as a control |
| two-cycles-allowed | discrepancy | same | breaks | certified | PASS |
| in-neighbors | discrepancy | same | breaks | certified | PASS |
| good-strict | discrepancy | same | breaks | certified | PASS |
| good-reversed | discrepancy | same | breaks | certified | PASS |
| second-may-be-first | discrepancy | same | breaks | nothing found | INCONCLUSIVE |
| second-any-predecessor | discrepancy | same | breaks | nothing found | INCONCLUSIVE |

- Every hand edit of `seymour` breaks the original proof, so the statement step had nothing to separate there: 8 UNSUPPORTED. The evidence that this step works comes from the control, where the edit `accepts-odd` keeps the proof and is separated.
- A broken proof refutes nothing. `loops-allowed` is equivalent to the original and still breaks it.
- Four certified out of six is a calibration result with visible labels on one development. It is not a detection rate.

## Certificates

28 `Refuto.Fuzz.Cand.*` certificates were generated: 19 for the control, 9 for `seymour`. For each one, in a freshly built project and with no Refuto code:

- plain Lean 4.34.1 accepts it, using only the standard axioms;
- it proves the goal written by hand in the registration;
- the same proof is rejected against the unedited definitions.

`refuto replay` also passed in place, and from a second checkout (PR #5) with its own environment and an empty work directory. That second replay used the same project build. All of this is one kernel, on one machine. Frozen `Refuto.Stage0.*` witnesses were not run; 38 still need unpublished helpers.

## Controls

A false reference and an unusable claim are refused with exit 2. Replay rejects a deleted certificate, `sorry`, an extra axiom, a hidden row and a changed project. It accepts a weakened statement (F-009), which our goal check rejects.

## Development checks

Locked install, ruff, mypy, build, the default suite (1160 passed, 158 skipped) and both installed-wheel Lean tests pass at PR #4 and at PR #5. PR #5 changes only `tests/install/test_wheel.py`. PR #3 (`0ec1615`), which lies between the baseline and PR #4, changes the hypotheses check and is recorded separately. Lean-marked checker tests at PR #4: 10 passed, 13 skipped.

## Findings

Details are in [findings.json](findings.json).

| | Severity | Finding |
| --- | --- | --- |
| F-008 | medium | `undetected`, exit 0, when a claim had no usable candidate |
| F-009 | medium | replay accepts a certificate whose statement was replaced by `True` |
| F-010 | low | `refuto result` omits definitions-step discrepancies |
| F-011 | low | the `ℕ` notation requirement is undocumented |
| F-012 | low | Errata `second-may-be-self` changes the theorem's elaborated statement |
| F-013 | low | one unexplained failure of a timing test |

F-003 is resolved for mechanical audits. F-001 is now classified by cause, and F-007 is corrected in this harness; both have regression controls.

## Resources

Measured on 2 CPUs with 8 GB of memory and no swap: 64 min in all, of which the `seymour` audit took 20 min; peak disk 6.2 GB. Sampled peak memory was 5.1 GB; some short-lived or sandboxed processes could not be read, so this is a lower bound. A rehearsal measured as root gave 5.5 GB. The command requires 12 GB of free disk and 6.5 GB of available memory.

## Departures from the contract

- The rehearsed harness first required each edit to leave the statement expression the same. `second-may-be-self` showed that this is an outcome, which the contract asks to report, so it became one before the candidate was frozen. The registration did not change.
- Memory is measured as proportional set size, because 001A's figure counted shared pages more than once.

## Limits

One development out of ten; the other nine import all of Mathlib and are outside the resource policy. Model-driven search was not run. Expected outcomes for the controls restate rehearsed behaviour, as the contract discloses.
