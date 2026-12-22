# RLT-REFUTO-001A: supplementary addendum 002

**F-001's failure mechanism on the acceptance VPS is CONFIRMED.** Recorded 2026-12-22. It replaces the INCONCLUSIVE entry for the VPS in
[addendum 001](../001a-addendum-001/ADDENDUM.md); the acceptance decision and its scope stand as recorded there.

## Evidence

The operator found Codex 0.178.0 installed on the VPS and reported this message from the accepted run's subject log:

> `unsupported CLI version 'codex-cli 0.178.0'; expected 0.172.0`

This is the version-mismatch path of Refuto's `src/refuto/search/agent/binaries.py`. The message is quoted from the operator's report; the log itself stays
on the VPS.

| Where | Condition | Message | Status |
| --- | --- | --- | --- |
| Development workspace | `codex` absent | `codex is not installed` | CONFIRMED |
| Development workspace | Stand-in `codex` reporting 0.150.0 | `unsupported CLI version` | CONFIRMED |
| Acceptance VPS | Codex 0.178.0 installed | `unsupported CLI version` | CONFIRMED (was INCONCLUSIVE) |

## Consequence

F-001 stands as qualified in addendum 001: the upstream Lean-enabled test fails instead of skipping when Codex is absent or at a version other than 0.172.0.
All three observations now have an identified cause. Severity stays low.

The FAIL printed for `findings.F-001` in the accepted run came from our check, which recognizes only the "not installed" message. That limitation
remains open for a later harness candidate, alongside F-007.

## Seals

| Directory | Commit | Manifest SHA-256 |
| --- | --- | --- |
| `001a/` | `a9f1976abbc08c3ced084ebc2cce2399cf7de2df` | `e7644bbce8224d855eadd7acab7ad7d62542fa077c4305ea6a1994a98848fcce` |
| `001a-addendum-001/` | `0bbed5afac5c6b8114918207f8ccf0cca7560aea` | `f3934459749cafe9d196df88e54881fd072aaa77606d58f1d036b15773529ff2` |

Both directories stay byte for byte as sealed. Stage 001B awaits separate approval.
