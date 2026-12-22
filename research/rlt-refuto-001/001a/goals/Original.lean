import Minimal.Solution
/-! Independent facts about the unedited example, stated without Refuto. -/
theorem Rlt.three_accepted : Minimal.IsEven 3 := by decide
theorem Rlt.three_is_odd : (3 : Nat) % 2 = 1 := by decide
theorem Rlt.no_input : ¬ ∃ n : Nat, n < 2 ∧ 5 < n := fun ⟨_, h₁, h₂⟩ => by omega
example : (∀ n : Nat, (n * (n + 1)) % 2 ≤ 1) ∧ (0 : Nat) ≤ 10 := Minimal.main
#print axioms Rlt.three_accepted
#print axioms Rlt.three_is_odd
#print axioms Rlt.no_input
#print axioms Minimal.main
#print axioms Minimal.bounded
