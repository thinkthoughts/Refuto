# RLT-REFUTO-001C-R1: sparse-checkout portability correction

Registered and written 2026-12-26 as [amendment 002](amendment-002.json) to 001C. This is a candidate: its acceptance waits for the VPS run.

- **What happened.** Two VPS executions of the original candidate gave 10 PASS and 2 BLOCKED. Git 2.34.1 left the Lake configuration files out of the sparse checkout. Both executions stay recorded as BLOCKED.
- **Cause.** Our harness relied on a Git default (F-017). Neither Errata nor openai/math is at fault.
- **Correction.** The three Lake files and the two source directories are now named one by one, with cone mode switched off. A preflight compares the checkout with the pinned commit's own file list, and names anything missing before Lake runs.
- **Unchanged.** The registration, every acceptance criterion, the sealed `001c/` directory and its harness, which R1 imports. The expected outcome stays 22 PASS and 1 BLOCKED (`helpers.frozen`), exit 3.
- **Tested here.** Only the checkout and the preflight, on Git 2.43.0: a complete checkout passes, and one without the Lake files is caught. No Lean ran. **It has not been tested on Git 2.34.1.**
- **Open item.** The digest of the corrective retest was received incomplete (35 of 64 digits), and is recorded that way.
