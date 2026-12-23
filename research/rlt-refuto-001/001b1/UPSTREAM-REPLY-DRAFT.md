# Draft for pae-labs/Refuto#2 — not posted

To be posted only after VPS acceptance, by the repository owner. Fill in the VPS line first.

---

Thank you for releasing the planted audit so quickly. We ran it end to end with real Lean on Linux at the PR #4 merge (`8d1a2de`), and it works.

- **Errata `seymour`**, `selection = "hand"`, published recipe and frozen reference unmodified, both steps, mechanical search, 60 s per edit and step: exit 0 in 20 minutes on 2 CPUs. The identity run and the two equivalent edits raised nothing. Four of the six discrepancies were certified; `second-may-be-first` and `second-any-predecessor` were not found within that budget, which we count as inconclusive.
- **Replay** passes in place, and from a second checkout at `9dc763b`.
- All 28 generated certificates (9 here, 19 from a small control project) also pass a separate check with plain Lean: standard axioms only, and each proves a goal we wrote by hand.
- Every hand edit of `seymour` breaks the upstream proof, so the statement step has nothing to separate there. We saw it work on the control project.
- VPS: _to be filled in_

Two things you may want to look at:

1. **`undetected` can hide a claim that was never tested.** In `checks/planted.py`, `search-incomplete` is decided over all claims together. If every candidate of one claim fails to elaborate but another claim has one usable candidate, the edit is labelled `undetected` and the audit exits 0. We hit this with a Mathlib-free project that lacked the `ℕ` notation, which the guide does not mention. The statement step handles the same case correctly, per claim.
2. **`refuto replay` does not compare a planted certificate's statement with its goal.** Replacing one definitions-step certificate by `theorem <same name> : True := trivial` still replays with exit 0. `sorry`, extra axioms, deleted files and edited rows are all rejected.

Smaller: `refuto result` does not list discrepancies found by the definitions step.

We have run one of the ten developments. The frozen `Refuto.Stage0` witnesses are separate and still depend on pae-labs/Errata#1. Contract, harness and evidence: https://github.com/thinkthoughts/Refuto/tree/rlt-refuto-001b1/research/rlt-refuto-001/001b1
