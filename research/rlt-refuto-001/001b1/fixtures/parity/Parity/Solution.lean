import Parity.Defs

namespace Parity

/-- Written to rebuild under any definition of evenness that `n % 2 = 0` implies. -/
theorem consecutive (n : Nat) : IsEven (n * (n + 1)) := by
  have key : n * (n + 1) % 2 = 0 := by
    rcases Nat.mod_two_eq_zero_or_one n with h | h <;> simp [Nat.mul_mod, Nat.add_mod, h]
  simp only [IsEven]
  omega

end Parity
