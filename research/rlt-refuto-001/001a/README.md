# RLT-REFUTO-001A: baseline reproduction

Independent reproduction of the registered Refuto, Corrigenda and Errata baselines. The plan is
[plans/RLT-REFUTO-001.md](../../../plans/RLT-REFUTO-001.md). This directory adds files only; it changes nothing upstream wrote.

| File | Purpose |
| --- | --- |
| `registration.json` | Pinned identities, expected results, selected cases and budgets, fixed before the recorded run |
| `goals/` | Goal statements written by hand, used to check what each certificate proves |
| `calibration/` | Reduced Lake project, bindings and edit recipe for the `seymour` calibration |
| `harness/accept.sh` | The acceptance command; it runs `harness/rlt001a.py` (Python 3.14, standard library only) |

## Acceptance

Prerequisites: Linux x86_64, Git, [uv](https://docs.astral.sh/uv/), bubblewrap with unprivileged user namespaces, GNU sed and
`taskset`. Run as an ordinary user. The harness installs the pinned Lean toolchain if it is missing, after checking its digest.

```bash
harness/accept.sh /path/to/new-workspace                 # required baseline
harness/accept.sh /path/to/new-workspace --calibration   # adds the seymour calibration
```

| Exit | Meaning |
| --- | --- |
| 0 | Every required check is PASS. Other checks can still be UNSUPPORTED, TIMEOUT or INCONCLUSIVE; read them. |
| 1 | A required check is FAIL |
| 2 | The harness could not start, or the sandbox or toolchain is unusable |
| 3 | No FAIL, but a required check has no verdict |

`refuto test` exits 1 on the bundled example by design. The harness records that as expected and does not confuse it with a failure.

## What the check dimensions mean

- **identity, artifact-integrity, provenance**: the files are the registered ones. This says nothing about the mathematics.
- **kernel-acceptance**: Lean's kernel accepts a proof of whatever statement it carries.
- **certificate-validity**: Refuto's replay rebuilds its own goal and the proof checks against it.
- **goal-correspondence**: the certificate also proves a statement written by hand, without Refuto.
- **coverage**: counts and what was or was not exercised. A search without a finding is INCONCLUSIVE, never a proof of correctness.
- **finding**: the reported behaviour was reproduced. PASS here means "seen again".

All proof checking uses Lean's own kernel. Checking with a second kernel belongs to 001C.
