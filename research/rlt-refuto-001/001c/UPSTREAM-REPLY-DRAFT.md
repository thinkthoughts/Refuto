# Draft for pae-labs/Errata#1 — not posted

To be posted by the repository owner after the VPS replay. Fill in the marked line first. The reply starts below the line.

---

Thank you for publishing the helper modules and the replay script. We tested `v1.1.0` (`d49e1e2`), and the gap we reported is closed for everything we tested.

- **Release data:** all 151 checksums match. Of the previous 141 entries, 140 are unchanged, and the other is `NOTICE`.
- **Inventory:** we get the same counts from the frozen data: 65 witnesses, 60 negations and 5 re-proofs, with 38 naming a helper. All 65 need their helper module, as you say.
- **Replay:** `seymour/in-neighbors` passes on Linux against the pinned upstream commit, with its control (17 instances) and all seven negative tests. Each negative test fails for the reason its name suggests.
- **Independent run:** _to be filled in from the VPS replay_

Two notes:

1. We could not compare the helper modules with Refuto `8d6d290`, because that commit is not public. If you can publish it, or its file hashes, we can confirm that part too.
2. The negative tests accept any failure as a rejection, so a broken build would pass all seven. Checking the expected reason for each would close that.

We replayed one of the 65 witnesses. From our side the missing-dependency report is resolved.
