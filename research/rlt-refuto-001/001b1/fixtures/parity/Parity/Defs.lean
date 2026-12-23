-- Mathlib's notation, in which Refuto's search writes natural numbers.
notation "ℕ" => Nat

namespace Parity

/-- Even numbers. -/
abbrev IsEven (n : Nat) : Prop := n % 2 = 0

end Parity
