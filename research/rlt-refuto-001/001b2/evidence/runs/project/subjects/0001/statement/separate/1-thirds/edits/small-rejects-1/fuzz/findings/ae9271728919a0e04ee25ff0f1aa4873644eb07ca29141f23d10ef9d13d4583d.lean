import Lean
import Thirds.Solution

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

/-
`reading_of% (@Claim) (@Decl)`: the manuscript reading of a statement claim.

A statement claim states `S ↔ R` (or `R ↔ S`), where `Decl` is a published
declaration, `S` is its statement or one conjunct of it, and `R` is the
manuscript's version of `S` transcribed in Lean. The term elaborates to `R`,
the side of `Claim`'s statement that is not `S`, and fails unless `Claim`'s
statement is such an `↔`, up to reducible unfolding. The whole statement is
tried first; then each conjunct, from the left, after splitting nested `∧`.
Only statements are read: neither proof is used.

refuto.kernel.targets inlines this text before the reading declarations of a
reference file; it needs `import Lean`.
-/
namespace Refuto.Fuzz.Reading

open Lean Elab Term Meta

/-- The side of `claim` that is not `decl`, when `claim` is `decl ↔ R` or `R ↔ decl`. -/
def otherSide? (claim decl : Expr) : MetaM (Option Expr) := do
  let some (lhs, rhs) := claim.consumeMData.iff? | return none
  if ← withReducible (isDefEq lhs decl) then
    return some rhs
  if ← withReducible (isDefEq rhs decl) then
    return some lhs
  return none

/-- The conjuncts of `e` after splitting nested `∧`, from the left, each with its path from `e`:
`1` for `.1`, `2` for `.2`. A statement that is no conjunction is its one conjunct, at the empty path. -/
partial def conjuncts (e : Expr) (path : Array Nat := #[]) : MetaM (Array (Array Nat × Expr)) := do
  match (← whnfR e).consumeMData.and? with
  | some (a, b) => return (← conjuncts a (path.push 1)) ++ (← conjuncts b (path.push 2))
  | none => return #[(path, e)]

/-- The reading of `claim` against the statement `decl`, and the path of the conjunct it compares:
empty when it compares the whole statement. -/
def readingOf? (claim decl : Expr) : MetaM (Option (Expr × Array Nat)) := do
  if let some reading ← otherSide? claim decl then
    return some (reading, #[])
  for (path, conjunct) in ← conjuncts decl do
    if path.isEmpty then
      continue
    if let some reading ← otherSide? claim conjunct then
      return some (reading, path)
  return none

elab "reading_of% " claim:term:max decl:term:max : term => do
  let c ← elabTerm claim none
  let d ← elabTerm decl none
  let claimType ← instantiateMVars (← inferType c)
  let declType ← instantiateMVars (← inferType d)
  let some (reading, _) ← readingOf? claimType declType
    | throwError "reading_of%: the statement of {c} is not an `↔` with the statement of {d}, or one of its conjuncts, on one side"
  instantiateMVars reading

end Refuto.Fuzz.Reading

namespace Refuto.Fuzz.Oracle.Reference

/-- `main_reading` without the published statement `Thirds.main`: the reading on its own. -/
theorem main_reading.reading : reading_of% (@main_reading) (@Thirds.main) := sorry

end Refuto.Fuzz.Oracle.Reference

set_option maxHeartbeats 350000 in
theorem Refuto.Fuzz.Cand.cae9271728919a0e04ee25ff0 : (type_of% @Refuto.Fuzz.Oracle.Reference.main_reading.reading) → False := by
  intro h
  have hc := h
  revert hc
  first
    | fuzz_step 50000 ((simp [Thirds.Small] at *; done))
    | fuzz_step 50000 (decide)
    | fuzz_step 50000 ((simp; done))
    | fuzz_step 50000 (omega)
    | fuzz_step 50000 ((intro hc; simp_all; done))
    | fuzz_step 50000 ((rintro ⟨⟩; repeat (first | (rename_i h; revert h)); decide))
    | fail "refuto: not refuted"

#print axioms Refuto.Fuzz.Cand.cae9271728919a0e04ee25ff0

-- ==== added by refuto: which declarations the kernel accepted ====
open Lean Elab Command in
run_cmd do
  let env ← getEnv
  for text in ["Refuto.Fuzz.Cand.cae9271728919a0e04ee25ff0"] do
    IO.println s!"refuto.kernel\t{text}\t{(env.toKernelEnv.find? text.toName).isSome}"
