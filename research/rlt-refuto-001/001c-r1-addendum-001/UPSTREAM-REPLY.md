# Reply for pae-labs/Errata#1

Prepared for the repository owner to post. Not posted at the time of sealing. The reply starts below the line.

---

Thank you for publishing the helper modules and the replay script. We tested `v1.1.0` (`d49e1e2`) on two Linux machines, and the missing-dependency gap we reported is resolved for everything we tested.

- **Release data:** all 151 checksums match. Of the previous 141 entries, 140 are unchanged, and the other is `NOTICE`.
- **Inventory:** we get the same counts from the frozen data: 65 witnesses, 60 negations and 5 re-proofs, with 38 naming a helper. All 65 need their helper module, as you say.
- **Replay:** `seymour/in-neighbors` passes on both machines against the pinned upstream commit, with its control (17 instances) and all seven negative tests. Each negative test fails for the reason its name suggests.

Two notes:

1. We could not confirm that the helper modules are byte-identical to Refuto `8d6d290`, because we could not find that commit in the public repository. If you can publish it, or its file hashes, we can check that part too.
2. The negative tests accept any failure as a rejection, so a broken build would pass all seven. Checking the expected reason for each would close that.

We replayed one of the 65 witnesses, with the same harness on both machines. From our side, the missing-dependency report is resolved and this issue can be closed.
