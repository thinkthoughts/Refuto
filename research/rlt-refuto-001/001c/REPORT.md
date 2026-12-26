# RLT-REFUTO-001C report

Status: developer run complete, waiting for the independent VPS replay. Rules: [README.md](README.md), registered at `aa8ffbb` before execution, with [amendment 001](amendment-001.json). Final run: candidate `176f1053b19bd40dbb29838a109f1ddaac66a909`, from a fresh clone.

**22 PASS, 1 BLOCKED, 0 FAIL (exit 3).** The missing-helper finding of 001A is **resolved within the tested scope**: the ten helper modules are published, all 65 witnesses resolve to them, and the recommended witness replays.

| Part | Outcome | Result |
| --- | --- | --- |
| Release identity | PASS | annotated tag `v1.1.0` is `d49e1e2b0c82884b5c1b3ab559ac803b8a95a497`; `v1.0.0` is untouched |
| Checksums | PASS | 151 of 151 match our own computation |
| Previous data | PASS | 140 of 141 previous entries are unchanged; the other is `NOTICE` |
| Helper modules | PASS / **BLOCKED** | ten are present; identity with Refuto `8d6d290` cannot be checked, since that revision is not public |
| Inventory and specification | PASS | 65 = 60 + 5; 38 name a helper; all 65 need one ([details](SPECIFICATION.md)) |
| `seymour/in-neighbors` | PASS | `¬ cycle3_first_zero`, kernel-accepted, standard axioms; 10.5 s |
| Control | PASS | all 17 instances of the unedited `seymour` |
| Negative tests | PASS | 7 of 7, each rejected for its registered reason |

## Runs

| | Run 1 | Run 2 |
| --- | --- | --- |
| Candidate | `a5f287d` | `176f105` |
| Outcome | 9 PASS, 1 FAIL, 2 BLOCKED | 22 PASS, 1 BLOCKED |
| Run manifest | `8e891c048b794637…` | `b4db13a52e45372c4787bb3e0a5b1a157022e5092b274a721d4c661c25be3fc4` |

Run 1 is kept in [evidence/run-1](evidence/run-1). Its FAIL and one BLOCKED were errors of our harness: it missed helpers reached through `open`, and its sparse checkout lacked upstream's patch files. No expected outcome changed.

## Resources

Run 2 took 258 s on 2 CPUs: 195 s to fetch the pinned packages and Mathlib modules, 14 s to build the target, and 38 s for the replay command. Peak sampled memory was 2.1 GB, and the disk used was 3.4 GB. The temporary path had 19 characters.

## Time budget

The budget ran from 13:52:27 to 14:22:27 UTC. All verification ended at 14:03:58. A lookup that then tried to find `8d6d290` stalled outside our control until after the limit. **Findings, specification notes, this report and the seal were therefore written after the budget, at about 15:10 UTC.** Nothing was executed after the limit apart from checking files already produced.

## Limits

- One witness of 65, one control, one of four toolchains, and one Lean kernel. The other 64 witnesses are not covered.
- The proof was judged by the maintainer's script. Our own code checked the release data and the reasons of the rejections.
- The same author wrote the contract, the harness and this report, after reading the script. Independent acceptance needs the VPS replay.
