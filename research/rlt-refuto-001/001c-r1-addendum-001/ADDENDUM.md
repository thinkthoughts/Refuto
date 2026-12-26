# RLT-REFUTO-001C-R1: acceptance addendum 001

**Accepted with limited scope** by Dan Hawkley (thinkthoughts) on 2026-12-26, after an independent VPS run of candidate `7705dd961886c21bcb93a44640695c77bc35d94b`: **22 PASS, 1 BLOCKED, 0 FAIL, exit 3**. This is the outcome that R1 stated in advance. The BLOCKED check stays BLOCKED, and the acceptance leaves it out.

The registration, the acceptance criteria and the sealed directories `001c/` and `001c-r1/` are unchanged. Data: [acceptance.json](acceptance.json).

## Runs

| | Developer run 2 | VPS, original candidate | VPS, corrective retest | VPS, R1 |
| --- | --- | --- | --- | --- |
| Executed by | Claude | the operator | the operator | the operator |
| Outcome | 22 PASS, 1 BLOCKED | **10 PASS, 2 BLOCKED** | **10 PASS, 2 BLOCKED** | 22 PASS, 1 BLOCKED |
| Time | 258 s | not reported | not reported | 546 s |
| Peak memory | 2,135 MB | | | 2,059 MB |
| Disk used | 3,402 MB | | | 3,385 MB |
| Manifest, SHA-256 | `b4db13a52e45372c…` | `55e1980715317b10…` | `14d64e87fca4c893…` | `18568769c6d108ba…` |

Full digests are in `acceptance.json`. It also completes the retest digest that amendment 002 recorded as cut off. Both blocked runs remain recorded as BLOCKED. VPS figures are as the operator reported them, and the operator verified the full R1 manifest in `/home/dan/r1cr1.es5FCO`.

## Accepted

For Errata `v1.1.0` (`d49e1e2b0c82884b5c1b3ab559ac803b8a95a497`):

1. The release's identity, its 151 checksums, its unchanged previous data, its inventory of 65 witnesses and its exported specification.
2. The replay of `seymour/in-neighbors` with genuine Lean, its unedited control, and all seven negative tests, each rejected for its registered reason.
3. **The missing-helper finding of 001A is resolved within this scope.**
4. The F-017 correction, which works on Git 2.34.1.

## Not accepted

- **Helper provenance stays BLOCKED.** That the ten modules are byte-identical to Refuto `8d6d290` rests on the maintainer's statement. In this run the clone of Refuto exited 128, so the run itself shows nothing about that revision. The evidence that it is not public comes from earlier runs, whose clones succeeded and could not locate it.
- The other 64 witnesses, the other three toolchains, and any second kernel.

This run also showed a small defect of our harness, registered as **F-018**: it describes a failed clone in the words meant for an absent revision. The status, BLOCKED, is right in both cases.

## Limits of independence

Claude wrote the contract, the harness, the correction and this addendum, and has not read the VPS logs. The VPS run is independent in machine, operator and execution, and uses the same harness. The proof was judged by the maintainer's script.

## Upstream communication

[UPSTREAM-REPLY.md](UPSTREAM-REPLY.md) replaces the draft in `001c/`. It has not been posted at the time of sealing.
