# RLT-REFUTO-001 — project status (2026-12-26)

Research by Dan Hawkley with AI-assisted test development; executed on separate Linux machines using the same registered harnesses. This is not an unaffiliated third-party or separate-kernel audit.

| Stage | Standing | Evidence |
|---|---|---|
| 001A | Accepted required baseline: 100/100 VPS checks, 12 replayed certificates | [Acceptance addendum](https://github.com/thinkthoughts/Refuto/blob/e3127e15ed1f6606e39edd2adce351b083521540/research/rlt-refuto-001/001a-addendum-002/ADDENDUM.md) |
| 001B1 | Accepted: 196/196 required checks, 28 certificates checked under plain Lean for kernel, goal and axioms; one Errata development | [Acceptance addendum](https://github.com/thinkthoughts/Refuto/blob/9035ec039fef312885a4debcf7a45c20fb35d49a/research/rlt-refuto-001/001b1-addendum-001/ADDENDUM.md) |
| 001B2 | Scope-qualified acceptance: original VPS 140/142, two environmental failures resolved by separate pytest retest; H4 remains FAIL | [Acceptance addendum](https://github.com/thinkthoughts/Refuto/blob/4162baf19f45b5b6d4a9ed27f3168b32a2bdea37/research/rlt-refuto-001/001b2-addendum-001/ADDENDUM.md) |
| 001C-R1 | Scope-qualified acceptance: 22 PASS, 1 BLOCKED, 0 FAIL, exit 3; single witness and controls | [Acceptance addendum](https://github.com/thinkthoughts/Refuto/blob/22dcc3515fc66c04c68e3bccb8fe4ecb957c3f42/research/rlt-refuto-001/001c-r1-addendum-001/ADDENDUM.md) |

## Upstream outcomes

- [Refuto issue #2](https://github.com/pae-labs/Refuto/issues/2) closed after publication of the planted-audit extension in [PR #4](https://github.com/pae-labs/Refuto/pull/4) and a Linux end-to-end run.
- [Refuto issue #6](https://github.com/pae-labs/Refuto/issues/6) confirmed F-009 (certificate-to-claim correspondence); maintainer-authored [PR #7](https://github.com/pae-labs/Refuto/pull/7) fixes it at `5abbb9936ce8aa7b93cf6d761fcb93e158a6c887`. The unchanged original reproducer accepts unmodified controls on both revisions, accepts the altered case before the correction and rejects it after; all 23 additional registered altered certificates are rejected by the corrected revision. This is replay verification, not a Lean kernel-soundness claim.
- [Errata issue #1](https://github.com/pae-labs/Errata/issues/1) led to [PR #2](https://github.com/pae-labs/Errata/pull/2) and [v1.1.0](https://github.com/pae-labs/Errata/releases/tag/v1.1.0). Independently checked all 151 release digests, 140 unchanged previous entries (NOTICE changed), ten published helpers, 65 witness-spec rows (60 negations, five positive re-proofs), and one actual witness, `seymour/in-neighbors`, with a 17-instance control and seven reason-specific negative tests. The remaining 64 witnesses have not been replayed by RLT. Historical helper identity to `8d6d290` remains BLOCKED. The upstream issue is open as of this date.

## Boundaries and open work

- F-015: related project-audit replay observation; coordination pending, no technical reproduction details published here. F-008 and F-010 remain outstanding; F-014 is a replay-state observation.
- F-016 (temporary socket paths) and F-017 (sparse-checkout portability) were RLT harness defects; their original outcomes are preserved and corrective retests recorded. F-018 is a minor harness diagnostic issue.
- No full 65-witness campaign, cross-kernel replay, agent-mode coverage or unregistered claim of complete verification. Hash identity, statement correspondence and kernel acceptance are separate.
- Canonical evidence is the immutable linked addenda; this status index does not change any previous seal or upstream main branch.

Research page: https://rlt-fro.now/RLT-REFUTO-001/
