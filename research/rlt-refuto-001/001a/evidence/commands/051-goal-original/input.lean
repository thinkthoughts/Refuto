import Lean
import Minimal.Challenge

/-
`fuzz_step <n> <tactic>`: run the tactic with a heartbeat budget of its own
(`n`, in the unit of the `maxHeartbeats` option) and count it as done only if
it closes the goal without `sorry`. In every other case, a resource limit
included, it fails like a tactic that does not apply, so the `first` around it
goes on to the next alternative.

Lean's `first` does not do this alone: a recursion or heartbeat limit is not an
ordinary failure, it ends the whole proof, which Lean then closes with `sorry`.

refuto.kernel.render inlines this text after the imports of a batch file; it
needs `import Lean`. It only decides which alternative runs: whether a
candidate counts is still read from `#print axioms` and the kernel.
-/
open Lean Elab Tactic in
elab "fuzz_step " n:num t:tactic : tactic => do
  let goal ← getMainGoal
  let saved ← saveState
  let now ← IO.getNumHeartbeats
  let ok ← tryCatchRuntimeEx
    (do
      withTheReader Core.Context
        (fun c => { c with initHeartbeats := now, maxHeartbeats := n.getNat * 1000 })
        (evalTactic t)
      pure ((← getUnsolvedGoals).isEmpty && !(← instantiateMVars (mkMVar goal)).hasSorry))
    (fun _ => pure false)
  unless ok do
    saved.restore
    throwError "refuto: this step did not close the goal"


/-!
The manuscript's reading of the minimal fixture (src/refuto/examples/minimal); references.json binds
`three_not_even` to `Minimal.bounded` and the three statement claims to `Minimal.main`.

* `three_not_even` compares `IsEven` with the manuscript's evenness at 3: step 2 refutes it, because the
  release's `IsEven` holds of every number. It is bound apart from the readings, so that each binding tests one
  step. A separation run searches every claim of its binding at the unedited definitions too; there a claim
  refuted at the release's definitions is left out of the edits' goals, and the readings are still separated.
* `main_contract` reads the theorem as the manuscript states it, with the indices 0 and 1 admissible. The
  published proof proves it, and the guarded edit `Admissible 1 = False` separates it from the statement:
  the proof, which uses `Admissible 0` only, survives the edit, and the reading fails there.
* `main_one_admissible` is a second transcription of the same reading; the edit separates it too, so the edit
  has two witnesses.
* `main_weak` is the statement itself, which the published proof proves under every edit.
-/
namespace Refuto.Fuzz.Oracle.Reference

theorem three_not_even : ¬ Minimal.IsEven 3 := sorry

theorem main_contract : (type_of% @Minimal.main) ↔
    ((∀ n : Nat, Minimal.IsEven (n * (n + 1))) ∧ Minimal.Admissible 0 ∧ Minimal.Admissible 1) := sorry

theorem main_one_admissible : (type_of% @Minimal.main) ↔
    (Minimal.Admissible 1 ∧ ∀ n : Nat, Minimal.IsEven (n * (n + 1))) := sorry

theorem main_weak : (type_of% @Minimal.main) ↔
    ((∀ n : Nat, Minimal.IsEven (n * (n + 1))) ∧ Minimal.Admissible 0) := sorry

end Refuto.Fuzz.Oracle.Reference

set_option maxHeartbeats 350000 in
theorem Refuto.Fuzz.Cand.c3c307e658f39434325709790 : (type_of% @Refuto.Fuzz.Oracle.Reference.three_not_even) → False := by
  intro h
  have hc := h
  revert hc
  first
    | fuzz_step 50000 ((simp [Minimal.Admissible] at *; done))
    | fuzz_step 50000 (decide)
    | fuzz_step 50000 ((simp; done))
    | fuzz_step 50000 (omega)
    | fuzz_step 50000 ((intro hc; simp_all; done))
    | fuzz_step 50000 ((rintro ⟨⟩; repeat (first | (rename_i h; revert h)); decide))
    | fail "refuto: not refuted"

#print axioms Refuto.Fuzz.Cand.c3c307e658f39434325709790

-- ==== added by refuto: which declarations the kernel accepted ====
open Lean Elab Command in
run_cmd do
  let env ← getEnv
  for text in ["Refuto.Fuzz.Cand.c3c307e658f39434325709790"] do
    IO.println s!"refuto.kernel\t{text}\t{(env.toKernelEnv.find? text.toName).isSome}"


theorem Rlt.goal : ¬ ¬ ((3 : Nat) % 2 ≤ 1) := @Refuto.Fuzz.Cand.c3c307e658f39434325709790
#print axioms Rlt.goal
