# RLT-REFUTO-001B1: independent acceptance of the upstream planted-audit release

Registered 2026-12-22, before the acceptance harness was written. [registration.json](registration.json) holds the pins, fixtures, budgets, goals and expected outcomes; this file holds the rules.

## Question

Does `refuto audit` with a `[planted]` table, as released in [Refuto PR #4](https://github.com/pae-labs/Refuto/pull/4), run end to end with real Lean on Linux, and do its results mean what they say? Upstream reports that this was not run.

## Disclosure

The workflow was rehearsed before registration, on the fixtures here and on one Errata development, to learn its file formats and choose budgets. The expected outcomes below therefore restate rehearsed behaviour: the formal run and the VPS run test reproducibility, not prediction. The Errata labels (`instance_false`) were visible throughout; this is a calibration, not a blind evaluation. The rehearsal already showed three things that the formal run must confirm or withdraw: a claim with no usable candidate is still labelled `undetected`; `refuto replay` accepts a certificate whose statement was replaced by `True`; one timing test failed once in a full suite run at the PR #4 revision and then passed 30 of 30 alone.

## Revisions

| Name | Commit | Why |
| --- | --- | --- |
| baseline | `7fa4b50a` | accepted in 001A |
| pr3 | `0ec16153` | merged between the baseline and PR #4; absent from the request, so identified on its own |
| pr4 | `8d1a2deb` | the release under acceptance; every audit runs here |
| pr5 | `9dc763ba` | must differ from pr4 only in `tests/install/test_wheel.py`; its suite and wheel tests run separately, and it serves as the second, fresh environment for replay |

## Outcomes that are reported apart

1. **Statement preservation**: the theorem's elaborated statement is the same expression before and after the edit. The project definitions it reaches are compared too, so a statement can be unchanged as text while its meaning has moved.
2. **Proof rebuild**: whether the original proof compiles under the edit, by our own build, compared with Refuto's `proof` column. A proof that stops compiling refutes nothing.
3. **Kernel acceptance**: plain Lean accepts the certificate, using only `propext`, `Classical.choice` and `Quot.sound`.
4. **Goal correspondence**: the certificate proves the goal written by hand in the registration.
5. **Discrimination**: the same certificate is rejected against the unedited definitions.
6. **Independent replay**: `refuto replay` from a second checkout with an empty work directory; and items 3 to 5, in a freshly built project, with no Refuto code.
7. **Provenance**: commits, trees, digests, and the frozen recipe and reference used byte for byte.

One kernel is used throughout: Lean 4.34.1. Nothing here is cross-kernel verification.

## Statuses

`PASS`, `FAIL`, `UNSUPPORTED`, `TIMEOUT`, `INCONCLUSIVE`. An edit labelled `undetected` by the tool is reported as:

- a control that raised no false alarm, if the registration lists it as faithful or equivalent;
- `INCONCLUSIVE` in every other case. A search that ends without a finding shows nothing about correctness, and a detection rate on eight edits of one development is not a benchmark result.

Exit status: 0, every required check is PASS; 1, a required check is FAIL; 3, no FAIL but a required check is something else; 2, the run could not start, with the missing tool or resource named and nothing else reported.

## Required checks

- **Identity**: the four revisions, the Errata commit, recipe and reference; pr5's only change; the sealed 001A manifests and both addenda unchanged and complete; the fork's `main` unchanged; this branch only adds files under `research/rlt-refuto-001/001b1/`.
- **Harness**: the F-001 and F-007 regression controls below.
- **Development**: locked install, ruff, mypy, build and the default suite at pr4 and pr5; both installed-wheel Lean tests at both; Lean-marked checker tests at pr4. One known timing test has its own registered rule.
- **Positive control** (`fixtures/parity`, `fixtures/planted`): every row and separation as registered, with both a detected edit that keeps the proof and one that breaks it.
- **Negative controls**: as registered. Each tampered run must fail replay.
- **Calibration**: Errata `seymour`, `selection = "hand"`, recipe and frozen reference verbatim, both steps, 60 s per edit and step. The identity run and the two equivalent edits must raise nothing; at least one discrepancy must be certified. Each discrepancy that is not found is INCONCLUSIVE and does not fail the run.
- **Certificates**: every `Refuto.Fuzz.Cand.*` certificate of the control and the calibration passes items 3 to 6.

## Harness corrections

- **F-001**: the 001A check knew one message (Codex missing). The cause is now classified as `codex-absent`, `codex-version`, `codex-incomplete`, `passed` or `unexplained`; the last is a FAIL. Controls: recorded messages of each kind, including the VPS message for 0.178.0.
- **F-007**: missing tools and insufficient disk or memory are all listed by name before anything runs, the exit status is 2, and no later stage reports. Controls: the acceptance command run with bubblewrap hidden, with uv hidden, and with both hidden.

## Limits

- `Refuto.Fuzz.Cand.*` certificates are made during the run. They are distinct from Errata's frozen `Refuto.Stage0.*` witnesses, 38 of which still need helpers that PR #4 does not contain ([Errata #1](https://github.com/pae-labs/Errata/issues/1)). No frozen witness is counted here.
- `seymour` is the one Errata development that builds from a slice of Mathlib. The other nine import all of it and are out of the resource policy: UNSUPPORTED here.
- Model-driven search is not run.
- The development is reduced to the audited theory and its comparator, with our own `lakefile.toml` and a pinned Mathlib slice.
