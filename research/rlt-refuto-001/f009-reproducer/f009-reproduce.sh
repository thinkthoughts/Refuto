#!/usr/bin/env bash
# usage: f009-reproduce.sh REFUTO_CHECKOUT EMPTY_DIRECTORY
# Needs uv, Lean 4.34.1 through elan, and Refuto's sandbox. Model-free; about two minutes.
set -euo pipefail
refuto=$(cd "$1" && pwd); mkdir -p "$2"; cd "$2"
[ -z "$(ls -A)" ] || { echo "$2 must be empty" >&2; exit 2; }
run() { uv run --quiet --locked --project "$refuto" refuto "$@"; }
mkdir -p parity/Parity
echo 'leanprover/lean4:v4.34.1' > parity/lean-toolchain
cat > parity/lakefile.toml <<'X'
name = "parity"
defaultTargets = ["Parity"]

[[lean_lib]]
name = "Parity"
globs = ["Parity.+"]
X
cat > parity/Parity/Defs.lean <<'X'
notation "ℕ" => Nat

namespace Parity

/-- Even numbers. -/
abbrev IsEven (n : Nat) : Prop := n % 2 = 0

end Parity
X
cat > parity/Parity/Solution.lean <<'X'
import Parity.Defs

namespace Parity

theorem zero : IsEven 0 := by decide

end Parity
X
cat > Reference.lean <<'X'
-- fuzz-upstream: parity
import Parity.Defs

namespace Refuto.Fuzz.Oracle.Parity

theorem even_agrees : ∀ n : Nat, Parity.IsEven n ↔ ¬ (n % 2 = 1) := sorry

end Refuto.Fuzz.Oracle.Parity
X
cat > parity.toml <<'X'
upstream = "parity"

[solution]
module = "Parity.Solution"
declaration = "Parity.zero"

[mutation]
chain = ["Parity/Defs.lean"]

[[mutation.edit]]
id = "accepts-odd"
sed = 's/n % 2 = 0/n % 2 < 2/'
instance_false = true
X
cat > audit.toml <<'X'
[audit]
steps = ["definitions"]

[planted]
sample = "parity.toml"
reference = "Reference.lean"
selection = "hand"
X
(cd parity && lake build)
run audit parity --config audit.toml --run-dir run --max-total-time 20s --jobs 2
cat run/definitions/parity/planted.tsv
echo "== replay of the untouched run"
status=0; run replay run || status=$?; echo "exit $status"
certificate=$(find run/definitions/parity/edits/accepts-odd/fuzz/findings -name '*.lean' | sort | head -1)
python3 - "$certificate" <<'X'
import sys
path = sys.argv[1]
text = open(path).read()
end = text.index("\n#print axioms")
claim = text.rindex(" : (type_of%", 0, end)
open(path, "w").write(f"{text[:claim]} : True := trivial\n{text[end:]}")
X
echo "== altered certificate: $certificate"
grep -A1 '^theorem Refuto.Fuzz.Cand' "$certificate"
echo "== replay of the altered run"
status=0; run replay run || status=$?; echo "exit $status"
