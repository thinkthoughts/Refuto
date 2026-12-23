# RLT-REFUTO-001B1: acceptance addendum 001

**Status: ACCEPTED** by Dan Hawkley (thinkthoughts) on 2026-12-23, after an independent VPS run.

This addendum updates the "waiting for independent VPS acceptance" status in [the 001B1 report](../001b1/REPORT.md). The sealed directory `001b1/` stays byte for byte as committed in `380df367d81f71dd2546a05ccbc63e7de2ad7eb9`; its manifest has SHA-256 `c69ec5700dc7ecfc24d0a8ff61603bb3f002e93c11d365d06043861c48f7c04b`. The 001A seal and both of its addenda are unchanged too.

## Three runs of the same harness

| | Developer run | Rehearsal of the acceptance command | Independent VPS run |
| --- | --- | --- | --- |
| Commit | `1716cd5` | `380df36` | `380df36` |
| System | Ubuntu 24.04.5, bubblewrap 0.9.0 | the same machine | Ubuntu 22.04.5, bubblewrap 0.6.1 |
| Exit | 0 | 0 | 0 |
| Required checks | 196 PASS | 196 PASS | 196 PASS |
| Other checks | 20 PASS, 4 INCONCLUSIVE, 8 UNSUPPORTED, 1 FAIL | the same | the same |
| Time | 3,858 s | 3,731 s | 4,950 s |
| Peak memory (sampled) | 5,067 MB | 5,103 MB | 5,705 MB |
| Peak disk | 6,163 MB | 6,156 MB | 6,143 MB |
| Run manifest, SHA-256 | `a103a3593aebe14e…` | `533ab102c2073daa…` | `18fd11f0b3a9d3054132e1b3ea8c95ce7ca4da51bfa84217f435dd656ecc1376` |

The VPS figures are recorded as the operator reported them. The operator verified the run manifest on the VPS, where that run's evidence and log remain. Run manifests differ between runs because they cover times and paths.

## What the VPS run confirms

- **Errata `seymour`, hand edits:** `two-cycles-allowed`, `in-neighbors`, `good-strict` and `good-reversed` were certified. `second-may-be-first` and `second-any-predecessor` are INCONCLUSIVE. The equivalent edits `loops-allowed` and `second-may-be-self` raised no alarm. This is the developer run's result, edit for edit.
- **Certificates:** every generated certificate passed the independent kernel, goal and discrimination checks.
- **Findings:** F-008, F-009 and F-010 were reproduced.
- **F-001:** classified as `codex-version`, the cause confirmed for this machine in 001A addendum 002. The developer machine gives `codex-absent`, so both classes have now been seen in real runs.

## Reading the numbers

- The one optional FAIL is the registered statement check for `second-may-be-self` (F-012): that edit changes the theorem's elaborated statement.
- The 8 UNSUPPORTED rows are the statement step on `seymour`, where every hand edit breaks the original proof. A broken proof refutes nothing.
- Four of six is a calibration with visible labels, on one development. It is not a detection rate.
- All runs use one kernel, Lean 4.34.1.

## Upstream communication

[UPSTREAM-REPLY.md](UPSTREAM-REPLY.md) replaces the draft in `001b1/`. At the time of this addendum it has not been posted. Reproduction steps for F-009 are kept out of this addendum for coordinated discussion with the maintainer.

## Running 001B1 again

Use commit `380df367d81f71dd2546a05ccbc63e7de2ad7eb9`. The `identity.branch` check requires that the branch adds files only under `001b1/`, so it reports FAIL at later commits, including this one.
