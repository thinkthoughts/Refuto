# Reply for pae-labs/Refuto#6

Prepared for the repository owner to post. Not posted at the time of sealing. The reply starts below the line.

---

Thank you for the quick and thorough fix. We tested `5abbb99` with our own cases and real Lean on two Linux machines, and we can confirm that it corrects the problem we reported.

**Confirmed on both machines**

- **Original script, unchanged:** replay of the altered run exits 0 at `9dc763b` and 1 at `5abbb99`. Both revisions accept the untouched run.
- **Our own forgeries:** we altered 23 certificates across planted definitions and separations, and project definitions, open statements and separations. `5abbb99` rejects all 23, each for the reason we expected. `9dc763b` accepts 21 of the same files.
- **What they cover:** replaced statements, a wrong proof added with the kernel check switched off, a forged report, a changed frame, and a valid refutation at a different object than the recorded one.
- **Planted edits:** a faithful edit relabelled as detected, with another edit's compiled modules, was accepted before and is rejected now.

**Regression.** We also reran our earlier acceptance contract, including Errata `seymour` end to end. On the first machine the outcomes match our earlier results, apart from the intended change. On the second, the full run failed two regression checks: three tests in your default suite exceeded the AF_UNIX path limit, because our harness used long temporary paths. With shorter paths the default suite passes there in both checkouts (1177 passed, 176 skipped). We record the first run as failed and the rerun separately.

**Still open from our side**

- After a failed replay, a planted run keeps failing even when the original certificate is restored, because `recheck.tsv` from the failed replay is read first. This is older than the fix.
- The two reporting points from #2 are unchanged: `undetected` can cover a claim that was never tested, and `refuto result` leaves out discrepancies certified in the definitions step.
- We have one related observation about replay of project audits, and would like to send it to you privately. Which channel do you prefer?

We did not test agent-mode certificates, frozen published readings or exported runs. The same project team ran both machines with the same harness, so please read this as our confirmation and not as a third-party audit.
