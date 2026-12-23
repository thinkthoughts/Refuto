# Reply for pae-labs/Refuto#2

Prepared for the repository owner to post. Not posted at the time of sealing. The reply starts below the line.

---

Thank you for releasing the planted audit so quickly. We can confirm an end-to-end Errata run with real Lean on Linux, at the PR #4 merge (`8d1a2de`), on two machines.

**Setup.** Errata `seymour` at `db737b0`, with the published recipe and frozen reference unmodified, `selection = "hand"`, both steps, mechanical search, and 60 s per edit and step.

| Hand edit | Result on both machines |
| --- | --- |
| `two-cycles-allowed`, `in-neighbors`, `good-strict`, `good-reversed` | discrepancy certified |
| `second-may-be-first`, `second-any-predecessor` | nothing found within the budget; we count these as inconclusive |
| `loops-allowed`, `second-may-be-self` (equivalent) | nothing found, as expected |
| unedited development | nothing found, as expected |

- **Replay:** `refuto replay` passes in place, and from a second checkout at `9dc763b` (PR #5).
- **Separate certificate check:** every generated certificate also passes in plain Lean without Refuto. Each uses only the standard axioms, proves a goal we wrote by hand, and is rejected against the unedited definitions.
- **Statement step:** every hand edit of `seymour` breaks the original proof, so there was nothing to separate there. The step worked as documented on a small control project.
- **Our acceptance contract:** all 196 required checks passed on both machines (Ubuntu 24.04 and 22.04). The full contract took 62 to 83 minutes and peaked at about 5.7 GB of memory and 6.2 GB of disk.

**`undetected` can cover a claim that was never tested.** In `checks/planted.py`, `search-incomplete` is decided over all claims together. If every candidate for one claim fails to elaborate, but another claim has one usable candidate, the edit is labelled `undetected` and the definitions step exits 0. We hit this with a Mathlib-free project that had no `ℕ` notation, a requirement we could not find in the guide. The statement step judges each claim separately and correctly refused the same project. Judging each claim separately in the definitions step too would fix it.

**Reporting.** `refuto result` lists the statement step's separations, but leaves out discrepancies certified in the definitions step. They appear only in `planted.tsv`.

We also have an observation about what `refuto replay` checks in an altered run directory. It does not affect the results above. We would like to send you the details directly; which channel do you prefer?

This covers one of the ten developments. The frozen `Refuto.Stage0` witnesses are a separate matter and still depend on pae-labs/Errata#1.
