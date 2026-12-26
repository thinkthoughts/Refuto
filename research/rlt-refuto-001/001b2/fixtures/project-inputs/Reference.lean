-- fuzz-upstream: thirds
-- fuzz-close: (simp [Thirds.Small] at *; done)
import Thirds.Challenge

namespace Refuto.Fuzz.Oracle.Reference

theorem third_agrees : ∀ n : Nat, Thirds.IsThird n ↔ ¬ (n % 3 = 1 ∨ n % 3 = 2) := sorry

theorem main_reading : (type_of% @Thirds.main) ↔
    ((∀ n : Nat, Thirds.IsThird (3 * n)) ∧ Thirds.Small 0 ∧ Thirds.Small 1) := sorry

end Refuto.Fuzz.Oracle.Reference
