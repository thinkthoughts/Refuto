import Thirds.Defs

namespace Thirds

theorem zero : IsThird 0 := by decide

theorem main : (∀ n : Nat, IsThird (3 * n)) ∧ Small 0 :=
  ⟨fun n => by show 3 * n % 3 ≤ 1; omega, by decide⟩

end Thirds
