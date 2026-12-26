import Thirds.Defs

namespace Thirds

theorem zero : IsThird 0 := sorry

theorem main : (∀ n : Nat, IsThird (3 * n)) ∧ Small 0 := sorry

end Thirds
