# Superseded run

Candidate `c2b995d9c539a421bf1e66d5f2708b91153b6df5` completed with exit 0 and 106 of 106 required checks. Review of its details
found two statuses that claimed too much, so candidate `3155a19dd4044eac5e9605ab1c60b52a3ff4115b` replaced it and ran again in full.

| Check | In `c2b995d` | Corrected |
| --- | --- | --- |
| `calibration.replay` | PASS with 0 certificates to replay | INCONCLUSIVE, no longer required |
| `calibration.edit[...]` | INCONCLUSIVE, worded as a search without a result | UNSUPPORTED: the edit breaks the published proof, so no search ran |

The four budget-limited definition searches also gained their own INCONCLUSIVE entries. Both runs found identical example rows, axioms
and certificate keys.
