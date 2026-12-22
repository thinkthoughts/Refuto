# RLT-REFUTO-001A: acceptance addendum 001

**Status: required baseline ACCEPTED** by Dan Hawkley (thinkthoughts) on 2026-12-22, after an independent VPS replay.

This addendum updates the "acceptance pending" status in [the baseline report](../001a/REPORT.md). The sealed directory `001a/` stays byte for byte
as committed in `a9f1976abbc08c3ced084ebc2cce2399cf7de2df`; its manifest has SHA-256
`e7644bbce8224d855eadd7acab7ad7d62542fa077c4305ea6a1994a98848fcce`.

## Independent replay

| Item | Result |
| --- | --- |
| Command | `ACCEPT.sh` at `a9f1976`, default mode |
| Host | Acceptance VPS, Ubuntu 22.04, bubblewrap 0.6.1 |
| Exit and time | 0, in 1,432 s |
| Required checks | 100 of 100 PASS |
| Other checks | 9 PASS, 2 UNSUPPORTED, 1 FAIL (F-001, below) |
| Sealed certificates | 12 of 12 replay; the VPS's own run found the same rows, axioms and certificate keys |
| Corrigenda and Errata evidence | Both match their pinned commits and manifests |
| Run manifest, SHA-256 | `d1c49a884ddbb79f68f7f4c500b765235416ded65e1558b482c1436d9e518663` |

The development rehearsal of the same mode had 99 required checks. The VPS adds one because it also downloaded the Lean toolchain and
verified its digest.

`evidence/vps-acceptance-console.txt` is the console transcript as supplied by the operator, cut to the output of `ACCEPT.sh`. The run's full evidence stays on the
VPS, so the run manifest digest above is recorded from that transcript.

**First attempt.** An earlier VPS attempt stopped at `host.tools` because bubblewrap was missing. It tested nothing in the baseline
and led to F-007. The accepted run used a new workspace after bubblewrap was installed.

## Scope

Acceptance covers the required baseline: identities, Refuto's development checks, the bundled example and its certificates, and benchmark
integrity, counts, exclusions and provenance. The `seymour` calibration was run in the development workspace only and gave no
detection result. The limits and blockers in the baseline report still apply, including the shared Lean kernel.

## F-001, qualified

The original wording covers one cause. The evidence supports this:

> A Lean-enabled upstream test fails instead of skipping when the Codex CLI is absent, **or when the `codex` on PATH reports a version other than 0.172.0**.

| Where | Condition | Test | Message | Status |
| --- | --- | --- | --- | --- |
| Development workspace | `codex` absent | fails | `codex is not installed` | CONFIRMED |
| Development workspace | Stand-in `codex` reporting 0.150.0 | fails | `unsupported CLI version` | CONFIRMED |
| Acceptance VPS | Not established | fails | Not captured; the text `codex is not installed` was absent | INCONCLUSIVE |

A `codex` at another version on the VPS would explain its result. That remains a hypothesis until the VPS's subject logs are read:

```bash
command -v codex && codex --version
grep -rhi CliError ~/rlt-refuto-001a/ws2/f001 --include='*.log' | sort -u
```

The FAIL came from our check, which recognizes only the "not installed" message. The upstream test did fail on the VPS, as it did in the development workspace.

## F-007, registered: a defect in our own harness

**Owner: RLT-REFUTO-001A harness. Upstream is unaffected.** Severity low, status OPEN.

When a prerequisite is missing, our acceptance command:

1. reports `host.tools` as FAIL without naming the missing program;
2. goes on to check the Corrigenda and Errata evidence it never obtained, and prints FAIL for both;
3. exits 1, a failed required check, where the README documents 2, a harness that could not start.

Reproduced with bubblewrap hidden from PATH: `evidence/f007-missing-bwrap.txt`. The defect gives no false PASS, and completed runs are
unaffected. The accepted candidate stays pinned; a correction belongs to a new candidate.

## Next

Work stops here. Stage 001B awaits separate approval. `main` is unchanged in all three repositories, and no upstream issue has been filed.
