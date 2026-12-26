# RLT-REFUTO-001C: bounded verification of Errata v1.1.0

Registered 2026-12-26, before execution. Data: [registration.json](registration.json). Wall-clock budget: 30 minutes from 13:52:27 UTC, including this file.

## Question

Our inventory in 001A found that 38 of 65 Lean witnesses need `Refuto.Stage0.*` helpers that were not published ([Errata #1](https://github.com/pae-labs/Errata/issues/1)). Does Errata v1.1.0 supply them, and does one witness replay with them?

## Disclosure

Before registration, the tag was resolved, and the release diff, the maintainer's comment and the replay script were read. The expected reasons of the negative tests come from the script's source. No digest, count or replay had been checked. The counts are the maintainer's, except that the diff shows `NOTICE` changed; its entry is therefore expected to be the one of 141 previous entries that differs.

## Criteria

| Part | PASS when |
| --- | --- |
| Identity | the annotated tag `v1.1.0` resolves to the full registered commit |
| Checksums | our own computation matches all 151 entries |
| Unchanged data | 140 of the previous entries have the same digest, and only `NOTICE` differs |
| Helpers | all ten modules equal their counterparts at Refuto `8d6d290`. **BLOCKED** if that revision is not publicly available; no other source is substituted |
| Inventory | 65 Lean witnesses: 60 negations and the five named re-proofs; 38 name a helper; for all 65, the target instance is declared in the development's helper module |
| Specification | the exported file agrees with one built by our own code from the frozen data |
| Replay | the command exits 0; the witness, one control and seven negative tests pass, each negative test **for its registered reason** |

The script accepts any failure as a passed negative test. A failure for another reason, such as a broken build, is INCONCLUSIVE here.

Statuses: PASS, FAIL, INCONCLUSIVE, BLOCKED (a needed input or resource is missing). Exit status: 0, all PASS; 1, any FAIL; 3, otherwise.

## Limits

- One witness of 65, one control and one toolchain. Nothing is concluded about the others.
- The replay uses the maintainer's verifier and one Lean kernel. Our own code checks the release data, not the proof.
- The upstream project is a sparse checkout at the pinned commit, with the precompiled Mathlib modules that the target imports.
- Temporary paths are kept to 40 characters or fewer (F-016).
- F-015 is outside this work. Independent acceptance needs the VPS replay.
