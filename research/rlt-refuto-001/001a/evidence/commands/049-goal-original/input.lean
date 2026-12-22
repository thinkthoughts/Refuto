import Lean
import Minimal.Solution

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

/-
`#fuzz_uses Thm Decl`: print `refuto.uses`, the full name of `Thm`, and
`true` or `false`: whether the proof of `Thm` refers to `Decl`.

The walk starts at `Thm`'s type and value and follows every constant declared
in the current file, such as auxiliary lemmas a tactic created. It does not
enter imported constants, so a library lemma that happens to use `Decl` does
not count. `Decl` itself is imported: it is found when the walk reaches it.

refuto.checks.statement_prove inlines this text after the imports; it needs
`import Lean`.
-/
namespace Refuto.Fuzz.Uses

open Lean Elab Command

def usesConst (env : Environment) (start target : Name) : Bool := Id.run do
  let mut todo : Array Name := #[start]
  let mut seen : NameSet := {}
  while !todo.isEmpty do
    let n := todo.back!
    todo := todo.pop
    if seen.contains n then
      continue
    seen := seen.insert n
    if n == target then
      return true
    if n != start && (env.getModuleIdxFor? n).isSome then
      continue
    if let some info := env.find? n then
      for c in info.getUsedConstantsAsSet do
        todo := todo.push c
  return false

elab "#fuzz_uses " thm:ident decl:ident : command => do
  let t ← liftCoreM <| realizeGlobalConstNoOverload thm
  let d ← liftCoreM <| realizeGlobalConstNoOverload decl
  let uses := usesConst (← getEnv) t d
  IO.println s!"refuto.uses\t{t}\t{uses}"

end Refuto.Fuzz.Uses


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

namespace Refuto.Fuzz.Oracle.Reference

set_option maxHeartbeats 800000 in
theorem main_one_admissible.proved : reading_of% (@main_one_admissible) (@Minimal.main) := by
  first
    | fuzz_step 100000 (exact @Minimal.main)
    | fuzz_step 100000 ((intros; apply @Minimal.main <;> assumption))
    | fuzz_step 100000 ((simpa using @Minimal.main))
    | fuzz_step 100000 ((intros; simpa using @Minimal.main))
    | fuzz_step 100000 ((simp [Minimal.main]))
    | fuzz_step 100000 ((intros; simp_all [Minimal.main]))
    | fuzz_step 100000 ((have h := @Minimal.main; intros; simp_all))
    | fail "refuto: not proved"

end Refuto.Fuzz.Oracle.Reference

#print axioms Refuto.Fuzz.Oracle.Reference.main_one_admissible.proved
#fuzz_uses Refuto.Fuzz.Oracle.Reference.main_one_admissible.proved Minimal.main

-- ==== added by refuto: which declarations the kernel accepted ====
open Lean Elab Command in
run_cmd do
  let env ← getEnv
  for text in ["Refuto.Fuzz.Oracle.Reference.main_one_admissible.proved"] do
    IO.println s!"refuto.kernel\t{text}\t{(env.toKernelEnv.find? text.toName).isSome}"


theorem Rlt.goal : (1 : Nat) ≤ 10 ∧ ∀ n : Nat, (n * (n + 1)) % 2 ≤ 1 := @Refuto.Fuzz.Oracle.Reference.main_one_admissible.proved
#print axioms Rlt.goal
