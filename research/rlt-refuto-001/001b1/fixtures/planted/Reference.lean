-- fuzz-upstream: parity
import Parity.Defs

namespace Refuto.Fuzz.Oracle.Parity

theorem even_agrees : ∀ n : Nat, Parity.IsEven n ↔ ¬ (n % 2 = 1) := sorry

theorem one_is_odd : ¬ Parity.IsEven 1 := sorry

theorem zero_is_even : Parity.IsEven 0 := sorry

end Refuto.Fuzz.Oracle.Parity
