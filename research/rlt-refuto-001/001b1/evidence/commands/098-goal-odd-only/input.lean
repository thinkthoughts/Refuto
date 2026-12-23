import Lean
import Parity.Defs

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


namespace Refuto.Fuzz.Oracle.Parity

theorem even_agrees : ∀ n : Nat, Parity.IsEven n ↔ ¬ (n % 2 = 1) := sorry

theorem one_is_odd : ¬ Parity.IsEven 1 := sorry

theorem zero_is_even : Parity.IsEven 0 := sorry

end Refuto.Fuzz.Oracle.Parity

set_option maxHeartbeats 300000 in
theorem Refuto.Fuzz.Cand.c5612aa8f6fc9fa6e4a854838 : (type_of% @Refuto.Fuzz.Oracle.Parity.even_agrees) → False := by
  intro h
  have hc := h (n := (10 : ℕ))
  revert hc
  first
    | fuzz_step 50000 (decide)
    | fuzz_step 50000 ((simp; done))
    | fuzz_step 50000 (omega)
    | fuzz_step 50000 ((intro hc; simp_all; done))
    | fuzz_step 50000 ((rintro ⟨⟩; repeat (first | (rename_i h; revert h)); decide))
    | fail "refuto: not refuted"

#print axioms Refuto.Fuzz.Cand.c5612aa8f6fc9fa6e4a854838

-- ==== added by refuto: which declarations the kernel accepted ====
open Lean Elab Command in
run_cmd do
  let env ← getEnv
  for text in ["Refuto.Fuzz.Cand.c5612aa8f6fc9fa6e4a854838"] do
    IO.println s!"refuto.kernel\t{text}\t{(env.toKernelEnv.find? text.toName).isSome}"


theorem Rlt.goal : ¬ ∀ n : Nat, Parity.IsEven n ↔ ¬ (n % 2 = 1) := @Refuto.Fuzz.Cand.c5612aa8f6fc9fa6e4a854838
#print axioms Rlt.goal
