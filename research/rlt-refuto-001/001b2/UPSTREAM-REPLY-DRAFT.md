# Draft for pae-labs/Refuto#6 — not posted

For the repository owner to post after the independent VPS run. Fill in the marked line first. The reply starts below the line.

---

Thank you for the quick and thorough fix. We tested `5abbb99` independently of your test suite, with real Lean on Linux, and it corrects the problem we reported.

**Developer results (one machine):**

- **Original script, unchanged:** replay of the altered run exits 0 at `9dc763b` and 1 at `5abbb99`. The untouched run is accepted by both.
- **Our own forgeries:** 23 altered certificates, across planted definitions and separations and project definitions, open statements and separations. `5abbb99` rejects all of them, each for the reason we expected. `9dc763b` accepts 21 of the same files.
- **What they cover:** other statements, a wrong proof added with the kernel check switched off, a forged report, a changed frame, and a valid refutation at another object.
- **Planted edits:** a faithful edit relabelled as detected, with another edit's compiled modules, was accepted before and is rejected now. Overwritten modules no longer matter.
- **Regression:** our earlier acceptance contract, including Errata `seymour` end to end, gives the same outcomes as before.

**Independent acceptance:** _to be filled in from the VPS run_

**One gap remains.** For the separation of a *project* audit, `_replay_proved` in `audit/replay.py` still uses the overlay saved in the run to rebuild the goals. If its `.olean` files are damaged, replay of an honest run fails with "the goals do not rebuild". Planted audits rebuild the edit instead. We have more detail on this path and a short script, and would like to send them to you directly. Which channel do you prefer?

**Smaller, and older than this fix:** after a failed replay, a planted run keeps failing even when the original certificate is restored, because `recheck.tsv` from the failed replay is read first.

We did not test agent-mode certificates, frozen published readings or exported runs.
