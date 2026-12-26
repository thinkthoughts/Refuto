import Lean
import OAI.Combinatorics.SecondNeighborhood.Model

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
# Reference reading for the Seymour sample

Written from `[claim].reading` of `samples/seymour.toml`, not from the upstream
definitions: for a vertex `v` of an oriented graph (no loops, no pair of
opposite arcs), `N₁⁺(v) = {u : v → u}` and
`N₂⁺(v) = {w ∉ {v} ∪ N₁⁺(v) : v → u → w for some u}`; a vertex is good when
`|N₁⁺(v)| ≤ |N₂⁺(v)|`.

Each `theorem` is an agreement claim closed by `sorry`. The search refutes
one by finding a relation on `Fin n` where the two sides differ. The last
three assume the reference's own `RefOriented`, because the main theorem is
about oriented graphs only; an upstream edit that changes the definitions
outside them is, within the theorem's hypotheses, no change.
-/

namespace Refuto.Fuzz.Oracle.Seymour

open OAI.SeymourSecondNeighborhood

def RefOriented {n : ℕ} (r : Fin n → Fin n → Prop) : Prop :=
  (∀ v, ¬ r v v) ∧ ∀ u v, r u v → ¬ r v u

def refFirst {n : ℕ} (r : Fin n → Fin n → Prop) [DecidableRel r] (v : Fin n) : Finset (Fin n) :=
  Finset.univ.filter (fun u => r v u)

def refSecond {n : ℕ} (r : Fin n → Fin n → Prop) [DecidableRel r] (v : Fin n) : Finset (Fin n) :=
  Finset.univ.filter (fun w => w ∉ ({v} : Finset (Fin n)) ∪ refFirst r v ∧ ∃ u, r v u ∧ r u w)

def RefGood {n : ℕ} (r : Fin n → Fin n → Prop) [DecidableRel r] (v : Fin n) : Prop :=
  (refFirst r v).card ≤ (refSecond r v).card

theorem oriented_agrees : ∀ (n : ℕ) (r : Fin n → Fin n → Prop) [DecidableRel r],
    IsOriented r ↔ RefOriented r := sorry

theorem first_agrees : ∀ (n : ℕ) (r : Fin n → Fin n → Prop) [DecidableRel r]
    (hr : RefOriented r) (v w : Fin n), w ∈ firstNeighbors r v ↔ w ∈ refFirst r v := sorry

theorem second_agrees : ∀ (n : ℕ) (r : Fin n → Fin n → Prop) [DecidableRel r]
    (hr : RefOriented r) (v w : Fin n), w ∈ secondNeighbors r v ↔ w ∈ refSecond r v := sorry

theorem good_agrees : ∀ (n : ℕ) (r : Fin n → Fin n → Prop) [DecidableRel r]
    (hr : RefOriented r) (v : Fin n), GoodVertex r v ↔ RefGood r v := sorry

end Refuto.Fuzz.Oracle.Seymour

set_option maxHeartbeats 800000 in
open OAI.SeymourSecondNeighborhood Refuto.Fuzz.Oracle.Seymour in
theorem Refuto.Fuzz.Cand.c0c051014b4257d786e1513bc : (type_of% @Refuto.Fuzz.Oracle.Seymour.good_agrees) → False := by
  intro h
  have hc := h (n := (2 : ℕ)) (r := (fun x0 x1 => (x0, x1) ∈ [((0 : Fin 2), (1 : Fin 2))])) (hr := (by first | fuzz_step 50000 (infer_instance) | fuzz_step 50000 ((simp only [RefOriented]; decide)) | fuzz_step 50000 (decide) | fuzz_step 50000 ((simp; done)) | fuzz_step 50000 (omega) | fuzz_step 50000 (rfl) | fail "refuto: not proved")) (v := (0 : Fin 2))
  revert hc
  first
    | fuzz_step 50000 ((intro hc; exact absurd (hc.mpr (by simp only [RefOriented]; decide)) (by rintro ⟨⟩; repeat (first | (rename_i h; revert h)); decide)))
    | fuzz_step 50000 ((intro hc; exact absurd (hc.mp (by constructor <;> decide)) (by simp only [RefOriented]; decide)))
    | fuzz_step 50000 ((simp [firstNeighbors, secondNeighbors, GoodVertex, refFirst, refSecond, RefGood] <;> decide))
    | fuzz_step 50000 (decide)
    | fuzz_step 50000 ((simp; done))
    | fuzz_step 50000 (omega)
    | fuzz_step 50000 ((intro hc; simp_all; done))
    | fuzz_step 50000 ((rintro ⟨⟩; repeat (first | (rename_i h; revert h)); decide))
    | fuzz_step 50000 ((simp_all [_root_.Refuto.Fuzz.Oracle.Seymour.RefOriented, _root_.Refuto.Fuzz.Oracle.Seymour.RefGood]; done))
    | fail "refuto: not refuted"

#print axioms Refuto.Fuzz.Cand.c0c051014b4257d786e1513bc

-- ==== added by refuto: which declarations the kernel accepted ====
open Lean Elab Command in
run_cmd do
  let env ← getEnv
  for text in ["Refuto.Fuzz.Cand.c0c051014b4257d786e1513bc"] do
    IO.println s!"refuto.kernel\t{text}\t{(env.toKernelEnv.find? text.toName).isSome}"


theorem Rlt.goal : ¬ ∀ (n : ℕ) (r : Fin n → Fin n → Prop) [DecidableRel r], ((∀ v, ¬ r v v) ∧ ∀ u v, r u v → ¬ r v u) → ∀ v : Fin n, OAI.SeymourSecondNeighborhood.GoodVertex r v ↔ (Finset.univ.filter (fun u => r v u)).card ≤ (Finset.univ.filter (fun w => w ∉ ({v} : Finset (Fin n)) ∪ Finset.univ.filter (fun u => r v u) ∧ ∃ u, r v u ∧ r u w)).card := @Refuto.Fuzz.Cand.c0c051014b4257d786e1513bc
#print axioms Rlt.goal
