# RLT-REFUTO-001 upstream reproducibility requests

Registered 2026-12-22 after independent 001A acceptance. The upstream issues were filed by `thinkthoughts`; both were open with zero comments when registered.

| Issue | Scope | Status at registration |
| --- | --- | --- |
| [pae-labs/Refuto#2](https://github.com/pae-labs/Refuto/issues/2) | F-003: availability of planted-edit audit extension needed for Errata protocol | OPEN; response pending |
| [pae-labs/Errata#1](https://github.com/pae-labs/Errata/issues/1) | Pinned source and replay configuration for Refuto.Stage0 helpers required by 38 of 65 Lean witnesses | OPEN; response pending |

The accepted required baseline (100/100 VPS checks) and the 12 replayed certificates are separate from these reproducibility limitations. See the [001A evidence](./001a/REPORT.md), [addendum 001](./001a-addendum-001/) and [addendum 002](./001a-addendum-002/). This outreach register is outside all sealed evidence directories. No upstream response or future integration is assumed.

Any supplied artifacts should be pinned and independently replayed before a new coverage claim is made.

## Upstream response — 2026-12-23 UTC

[Refuto #2 maintainer response](https://github.com/pae-labs/Refuto/issues/2#issuecomment-7978777056) announced publication of the internal planted-edit audit extension. [PR #4](https://github.com/pae-labs/Refuto/pull/4) merged at 04:11:12 UTC (merge commit `8d1a2deb5302bd6e453f259e4fe511d2abb26cd2`, tree `ab293887d317f4f311a0fb5487345433f8a72b67`). The subsequent upstream main tip observed was `9dc763badfea1d962d331778aef183c69902e806` (tree `ee4920c0c3831a06e74b02a60ea86832275c5be8`), incorporating PR #5's wheel-test maintenance correction.

- F-003: upstream has published the implementation; independent acceptance on the merged revision is outstanding. The PR explicitly reports no real-Lean planted audit and #2 remains open pending end-to-end Linux reproduction.
- All ten Errata recipes use `selection = "hand"`; the default `"all"` is supported only for seymour and two-degenerate, which supply generated recipes.
- The newly public audit/replay generates its own `Refuto.Fuzz.Cand.*` certificates. Frozen `Refuto.Stage0.*` witness helpers are separate and were not released by PR #4. Errata #1 remained open with no comments when checked.

Recommended next acceptance: pin the exact merged revision (and separately account for subsequent changes), preserve 001A, first reproduce a minimal real-Lean planted audit and replay, then a bounded Errata development on Linux. Report proof-survival, reference fidelity, findings, replay, resource use, and unsupported cases separately. Do not equate successful certificate replay with replay of the frozen witnesses or full paper benchmark reproduction.
