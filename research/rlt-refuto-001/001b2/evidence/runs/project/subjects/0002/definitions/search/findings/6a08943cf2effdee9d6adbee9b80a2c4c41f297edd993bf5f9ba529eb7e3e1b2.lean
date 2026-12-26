import Lean
import Thirds.Challenge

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


namespace Refuto.Fuzz.Oracle.Reference

theorem third_agrees : ∀ n : Nat, Thirds.IsThird n ↔ ¬ (n % 3 = 1 ∨ n % 3 = 2) := sorry

theorem main_reading : (type_of% @Thirds.main) ↔
    ((∀ n : Nat, Thirds.IsThird (3 * n)) ∧ Thirds.Small 0 ∧ Thirds.Small 1) := sorry

end Refuto.Fuzz.Oracle.Reference

set_option maxHeartbeats 350000 in
theorem Refuto.Fuzz.Cand.c6a08943cf2effdee9d6adbee : (type_of% @Refuto.Fuzz.Oracle.Reference.third_agrees) → False := by
  intro h
  have hc := h (n := (1 : ℕ))
  revert hc
  first
    | fuzz_step 50000 ((simp [Thirds.Small] at *; done))
    | fuzz_step 50000 (decide)
    | fuzz_step 50000 ((simp; done))
    | fuzz_step 50000 (omega)
    | fuzz_step 50000 ((intro hc; simp_all; done))
    | fuzz_step 50000 ((rintro ⟨⟩; repeat (first | (rename_i h; revert h)); decide))
    | fail "refuto: not refuted"

#print axioms Refuto.Fuzz.Cand.c6a08943cf2effdee9d6adbee

-- ==== added by refuto: which declarations the kernel accepted ====
open Lean Elab Command in
run_cmd do
  let env ← getEnv
  for text in ["Refuto.Fuzz.Cand.c6a08943cf2effdee9d6adbee"] do
    IO.println s!"refuto.kernel\t{text}\t{(env.toKernelEnv.find? text.toName).isSome}"
