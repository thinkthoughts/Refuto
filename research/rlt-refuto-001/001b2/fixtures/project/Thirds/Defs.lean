notation "ℕ" => Nat

namespace Thirds

/-- Multiples of three. Planted fault: remainder 1 is accepted as well. -/
abbrev IsThird (n : Nat) : Prop := n % 3 ≤ 1

/-- Indices in range. -/
abbrev Small (n : Nat) : Prop := n ≤ 5

end Thirds
