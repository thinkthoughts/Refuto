import Minimal.Solution
/-! Independent facts about the example after `admissible-reject-1`, stated without Refuto:
the published theorem survives with index 1 rejected, and evenness is untouched. -/
theorem Rlt.one_rejected : ¬ Minimal.Admissible 1 := fun h => h
theorem Rlt.zero_admitted : Minimal.Admissible 0 := Minimal.main.2
example : (∀ n : Nat, Minimal.IsEven (n * (n + 1))) ∧ Minimal.Admissible 0 := Minimal.main
example : ∀ n : Nat, Minimal.IsEven n = (n % 2 ≤ 1) := fun _ => rfl
#print axioms Rlt.one_rejected
#print axioms Rlt.zero_admitted
#print axioms Minimal.main
