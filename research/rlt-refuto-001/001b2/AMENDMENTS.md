# Amendments to the 001B2 contract

[registration.json](registration.json) and [README.md](README.md) stay as registered in `a2a3179`.

## Amendment 001, 2026-12-25

Before the candidate commit and the formal run. Data: [amendment-001.json](amendment-001.json).

**What was registered.** Replay on the corrected revision accepts a project audit whose saved compiled modules for one edit were overwritten (`damaged-project-separation`), because replay should take nothing from them (H4).

**What happens.** Replay exits 1: "the goals do not rebuild". For project separations, the corrected revision still loads the compiled modules saved in the run. The prediction was untested: it was registered from a log that had been read before that row was written.

**Consequence.** The registered expectation is kept, and its check reports **FAIL**. **H4 is therefore not met for project separations.** The check stops being required, so that exit 0 means "the recorded behaviour was reproduced", and the new required check `findings.F-015` asks for exactly the behaviour above. Exit 0 must not be read as "every hypothesis holds": `results.json` gives each hypothesis its own verdict.
