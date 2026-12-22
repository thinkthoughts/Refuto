# RLT-REFUTO-001A: baseline reproduction report

**Status: candidate evidence complete; independent VPS acceptance pending.** 2026-12-22 · RLT-FRO / thinkthoughts

Every required check passes: 105 of 105, exit 0. The other 24 checks are 10 PASS, 6 UNSUPPORTED and 8 INCONCLUSIVE.
The bundled example reproduces as documented and its 12 certificates replay. The calibration ran within budget and yielded no detection result.

| Item | Identity |
| --- | --- |
| Candidate (harness, goals, registration) | `3155a19dd4044eac5e9605ab1c60b52a3ff4115b` |
| Corrigenda evidence | `1b6034f0784ba7894e0915e8b4299e7ae05d87d2` |
| Errata evidence | `fe9e10839b012212be9f1433c278aee873f32615` |
| Refuto evidence | the commit that adds this report; `MANIFEST.sha256` seals this directory |

## 1. Registered identities

All three registered commits have the registered trees. On 2026-12-22 each fork's main and each `pae-labs` main equalled its registered
commit. The research branches only add files under `plans/` and `research/rlt-refuto-001/`, and the baseline checkouts were unmodified after every stage.

## 2. Refuto development checks

| Check | Result |
| --- | --- |
| `uv sync --locked`, ruff, mypy, `uv build` | PASS |
| Default test suite | 1,077 passed, 158 skipped, 0 failed; every skip is a Lean test |
| Upstream CI's two installed-wheel Lean tests | 2 passed |
| Lean tests of the checker (`tests/kernel`) | 10 passed, 13 skipped (extra toolchains or Mathlib) |

**Coverage gap.** The remaining Lean-marked tests were left out of the recorded run. An exploratory full Lean run was stopped early for time
after roughly 115 of 1,235 tests; its one failure is finding F-001.

## 3. Bundled example

`refuto test` exits 1, the documented verdict for a blocking finding. It reports 12 certificates, 6 of them blocking.

| Row | Outcome | What it shows |
| --- | --- | --- |
| `three_not_even` | refuted | The project's `IsEven` accepts 3 |
| `main_contract` at the original definitions | proved | Index 1 is allowed by `n ≤ 10` |
| `main_contract` under `admissible-reject-1` | separation | The theorem holds without guaranteeing index 1 |
| `bounded` | vacuous | No number is below 2 and above 5 |

## 4. Independent replay

| Layer | Question | Result |
| --- | --- | --- |
| Refuto replay, same workspace | Does each proof check against the goal Refuto rebuilds? | 12 expected, 12 checked, 0 failed, 0 unsupported |
| Refuto replay of the export, second clone, empty work directory | Does it hold in a clean environment? | 12, 12, 0, 0 |
| Plain Lean, none of Refuto's Python | Does Lean's kernel accept each certificate under the three standard axioms? | 12 of 12 |
| Goals written by hand with definitions unfolded | Does each certificate prove the intended statement? | 12 of 12 |
| `leanchecker` on the compiled solution, original and edited | Does the compiled module replay through the kernel? | 2 of 2 |

Four runs under two users gave identical rows, axioms and certificate keys.

**Limits.** Every layer uses Lean 4.34.1's own kernel, so a kernel defect would be shared; a second kernel belongs to 001C. The plain-Lean layer
still elaborates the helper code that Refuto wrote into each certificate file. The hand-written goals cover the bundled example only, and
their author had read Refuto's reference first. A separation shows that the retained theorems leave a property open. Whether that is a
defect is a reader's judgement.

## 5. Benchmarks

Integrity, counts, exclusions and provenance pass for both. Details are in each repository's
`research/rlt-refuto-001/001a/REPORT.md`.

- **Corrigenda**: 220 held out, 144 scored, 76 excluded. All 220 diffs, parents and toolchains match upstream history. Labels are model-written,
  and upstream records that human mathematical verdicts are still to come.
- **Errata**: 100 edits and 10 controls. All 10 snapshots match the pinned upstream commits. 38 of 65 Lean witnesses need unpublished helper modules.

## 6. Calibration

The `seymour` development was built offline on a narrow Mathlib slice (about 2.6 GB on disk, against 8,530 modules for all of Mathlib).

- The unedited control builds with standard axioms and raised no false alarm. Four definition searches stopped at their budget: INCONCLUSIVE.
- Two frozen witnesses replay against their edited definitions: PASS.
- All three edits break the published proof, so Refuto had no surviving edit to search: UNSUPPORTED.
- The calibration therefore lacks a positive control for Refuto on a Mathlib development. The `two-degenerate` control meant for that needs all of Mathlib.

## 7. Findings

Full entries with reproduction steps are in `findings.json`. All were reproduced against unmodified baselines.

| ID | Repository | Finding | Severity |
| --- | --- | --- | --- |
| F-001 | Refuto | A Lean test fails rather than skips without the Codex CLI | low |
| F-002 | Refuto | References bind to the directory name; the guide says package name | low |
| F-003 | Refuto, Errata | The planted-edit audit mode is unpublished | medium |
| F-004 | Corrigenda, Errata | `--sandbox auto` falls back to no sandbox silently | low |
| F-005 | Corrigenda | Two exclusions hold only under single-file scope | medium |
| F-006 | Refuto | Separation searches ignore `-t` and take up to 900 s each | medium |

## 8. Blockers for later stages

1. **Errata witness replay**: 38 files wait on the `Refuto.Stage0.*` helpers. Upstream would need to publish them.
2. **Errata protocol**: rerunning it needs the unpublished planted mode, or an adapted reference registered for each development.
3. **Edit selection for 001B**: the roadmap calls the edits "proof-preserving", yet all three tested here break the published proof. Register a
   survival check before counting separations.
4. **Mathlib-wide cases**: Corrigenda items, the `two-degenerate` control and the 8 evaluation developments import all of Mathlib, across Lean
   v4.17.0, v4.22.0, v4.32.0, v4.33.0-rc2, v4.33.1 and v4.34.1. Measure one toolchain at a time before committing 29 GiB of disk to it.
5. **Upstream reporting**: six findings are drafted; filing any issue awaits approval.

## 9. Resources

Measured on 2 CPUs, 7.8 GiB RAM and no swap, as an unprivileged user.

| | Required baseline | With `--calibration` |
| --- | --- | --- |
| Time | about 19 min | 43 min |
| Workspace | about 3.2 GB | 5.9 GB |
| Lean toolchain, if missing | 3.0 GB, plus 0.6 GB during installation | same |
| Free space the harness asks for | 7 GB | 12 GB |

The harness reports a peak of 9.7 GB, a sum of resident memory that counts shared pages repeatedly; the run fit in 7.8 GiB. A VPS with
29 GiB free, 15 GiB RAM and 8 GiB swap has room for both modes.

## 10. Environment notes

- `elan` could not install Lean here: the workspace's network policy blocks its release index. The harness fetched the official archive and
  verified SHA-256 `47bf4bbd…e4e4`; two official download addresses served identical bytes.
- The first formal candidate was replaced after review; see `superseded/`.
- No model was used for proof search. The harness, goals and reports were written with AI assistance (Claude).
