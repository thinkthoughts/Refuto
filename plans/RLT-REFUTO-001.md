# RLT-REFUTO-001 — independent correspondence verification

**Status: planned; no independent runtime results claimed.**  
2026-12-22 · RLT-FRO / thinkthoughts

Research basis: He et al., [Refuto: Testing Formalized Mathematics by Interpretation](https://arxiv.org/abs/2612.29792v1). This is an independent downstream study; it does not imply upstream endorsement or collaboration.

## Frozen starting points

All three fork main branches matched upstream main when pinned. Work proceeds on `rlt-refuto-001a`; main and the upstream datasets remain unchanged.

| Fork | Baseline commit | Baseline tree | License |
| --- | --- | --- | --- |
| [Refuto](https://github.com/thinkthoughts/Refuto/tree/rlt-refuto-001a) | `7fa4b50aceee4590d8d68a194021b8e4c58c5e25` | `c343a021d29ac7d0d4b2dc0d9b7508c47fcdb1ad` | MIT |
| [Corrigenda](https://github.com/thinkthoughts/Corrigenda/tree/rlt-refuto-001a) | `226225c780cc01c3d5150d5d82203d16018d3af6` | `41da4f2ccf49cf1a6caca4defee3cec518e6d02d` | Apache-2.0 |
| [Errata](https://github.com/thinkthoughts/Errata/tree/rlt-refuto-001a) | `db737b049306e207c1b3573a0de71a0f396a1091` | `db6ba4c99153d3bcfe2fc297d808dafea3f3bb76` | Apache-2.0 |

- [Refuto roadmap](https://github.com/thinkthoughts/Refuto/blob/rlt-refuto-001a/plans/RLT-REFUTO-001.md)
- [Corrigenda roadmap](https://github.com/thinkthoughts/Corrigenda/blob/rlt-refuto-001a/plans/RLT-REFUTO-001.md)
- [Errata roadmap](https://github.com/thinkthoughts/Errata/blob/rlt-refuto-001a/plans/RLT-REFUTO-001.md)

## Shared acceptance contract

- Distinguish proof acceptance, mathematical correspondence (including reference fidelity and caller/domain premises), artifact integrity, and execution replay. A checksum is not a proof; a correct Lean proof of an ill-chosen goal is not a correspondence finding.
- Pin source, dependency and toolchain versions, selected case IDs, expected obligations, input hashes, configuration, seeds, budgets, commands, environment, resource limits and artifact paths. Record exit status, stdout/stderr, timings, and certificate/goal/axiom provenance. Record any changes as a new candidate, never retroactively alter baseline evidence.
- Freeze test selection, predicates and scoring before the run. Keep target construction and verification independent of answer keys and labels; restrict search workers to explicitly allowed inputs. Record prior exposure. Replay and adjudication consume a frozen output only after discovery is sealed. No agent's prose or self-reported verdict promotes a claim to VERIFIED.
- Keep PASS, FAIL, UNSUPPORTED, TIMEOUT and INCONCLUSIVE distinct. A proved reference, a separation certificate, a refutation, a benign finding and no finding are different outcomes. Search exhaustion is INCONCLUSIVE for absence of defects; operational failure is not evidence that a claim is false. A valid separation shows underconstraint relative to retained theory/reference, not necessarily a defect in the original definition.
- Require immutable evidence manifests and fresh independent replay; retain disagreements and skipped/unavailable cases. Replay success is not equivalent to original finding validity. Compare declared scope against actual evidence and report denominators with exclusions and reasons.
- Begin with a resource-budgeted, model-free smoke run. Record wall time, peak memory/disk where available, and free space before and after. Do not warm all Mathlib caches or schedule full corpus runs until resource estimates and the smoke baseline support them. Do not delete unrelated caches.
- Preserve upstream attribution, licenses, and frozen datasets. Escalate sensitive security findings privately before publishing operational details; ordinary mathematical findings can be reported with minimal reproducible evidence.

## Program roadmap (coordination repository)

| Stage | Work | Acceptance gate |
| --- | --- | --- |
| 001A | Baseline reproduction | Pin upstream, reproduce model-free fixture and upstream checks; freeze evidence and independently replay it. |
| 001B | Certificate/goal acceptance and adversarial controls | Registered good and bad controls; report missed cases and distinguish correspondence/goal errors from kernel acceptance. |
| 001C | Independent checker feasibility | Export exactly identified supported artifacts; compare official Lean, Nanoda and OxiLean on the same dependency closure and obligation where feasible. Label unsupported cases; do not claim compatibility until demonstrated. |
| 001D | RLT-RV integration | Map evidence to pinned requirements and independent reviewer/replay records; reconcile outcomes with a documented policy and repeatable acceptance run. |

## 001A — bounded first run

1. Record commit/tree for every checkout, host capability, Python 3.14+, uv, Lean/elan, bubblewrap user and network namespaces. Use a fresh workspace and locked dependencies. If bubblewrap cannot isolate execution, stop rather than silently weakening it.
2. Run upstream development checks: `uv sync --locked`, `uv run ruff check src tests`, `uv run mypy`, `uv run python -m pytest -q tests -rs`; retain each command result and skips. Read pinned CI workflow and CONTRIBUTING for the installed-wheel and Lean integration test contract.
3. Reproduce the README's bundled example using its pinned Lean 4.34.1 toolchain, `REFUTO_STAGE0_RUNTIME=bwrap`, `refuto example`, `refuto check-toolchain`, `lake build`, a dry run, then `refuto test` with its references/edits, fresh run directory, jobs 4 and 60s budget. Keep mechanical search default; no model account needed. Record the expected blocking exit 1 separately from tool execution failures.
4. Inspect `refuto result --json` and `refuto replay`: verify the documented odd/even counterexample, the proof AND separation for the main contract, and exact failed/unsupported counts. Check the complete result rather than inferring success from process exit. Freeze certificates and manifest; independently re-run replay in a clean environment.
5. Intake both benchmarks using their own roadmaps. Start with metadata integrity checks and small calibration/paired controls; no full benchmark score is claimed from a pilot. Report blockers before selecting the next work item.

## 001B — acceptance controls (future)

Freeze a suite before execution: faithful reference/protection, wrong reference or domain, impossible premises, planted proof-preserving mutation, benign-equivalent mutation, corrupted certificate, stale dependency hash, substituted goal, disallowed axiom, truncated or duplicate records, unavailable checker and timeout. Assert the appropriate distinction between technical validity, correspondence and coverage; inspect exact replay semantics, including whether a replay can succeed with unsupported records. Tests for underconstraint must hold the registered theory fixed. Reproduce before changing any implementation.

## 001C / 001D — downstream interface (future)

Identify whether certificate terms/closures can be exported to independently checkable Lean formats; preserve exact bindings between goals, axioms, dependency closure and results. Refuto currently trusts its project build; independent checking of that closure is an additional goal, not an implemented capability. Do not infer transfer from shared syntax or from an import/build alone. Pin thinkthoughts/rlt and thinkthoughts/rlt-rv (and their exact backend versions) when the integration contract is registered. Use a separate RLT-RV adapter rather than changing frozen benchmark labels.

## Deliverables and stop rule

A candidate-specific evidence register, machine-readable run summary, immutable manifest and replay instructions with expected exit semantics; issue/reproduction for confirmed defects only, distinguishing supplied upstream evidence from new results. Stop after 001A for independent acceptance before changing code or scaling coverage. Track actionable deferred development in GitHub issues when work begins; this living plan is not a substitute for issues. Move durable contracts to relevant docs and retire the plan when implemented.
