import Lean
import OAI.Combinatorics.SecondNeighborhood.Model

open Lean Elab Command in
/-- Print the statement of a theorem and every project constant that it reaches, one line each, with all binder
names and annotations removed, so that two builds can be compared as text. -/
elab "rlt_statement " ns:str theorem_:ident : command => do
  let env ← getEnv
  let within (n : Name) := ns.getString.isPrefixOf n.toString
  let some info := env.find? theorem_.getId | throwError "missing"
  let rec strip (e : Expr) : Expr := match e with
    | .lam _ t b i => .lam `x (strip t) (strip b) i
    | .forallE _ t b i => .forallE `x (strip t) (strip b) i
    | .letE _ t v b n => .letE `x (strip t) (strip v) (strip b) n
    | .app f a => .app (strip f) (strip a)
    | .mdata _ b => strip b
    | .proj n i b => .proj n i (strip b)
    | other => other
  let text (e : Expr) := " ".intercalate ((toString (repr (strip e))).splitOn "\n")
  IO.println s!"rlt.statement\t{text info.type}"
  let mut todo := info.type.getUsedConstants.toList
  let mut seen : NameSet := {}
  while true do
    match todo with
    | [] => break
    | n :: rest =>
      todo := rest
      if seen.contains n || !within n then continue
      seen := seen.insert n
      let some c := env.find? n | continue
      let mut body := text c.type
      todo := todo ++ c.type.getUsedConstants.toList
      if let .inductInfo i := c then
        for k in i.ctors do
          if let some d := env.find? k then
            body := body ++ " | " ++ text d.type
            todo := todo ++ d.type.getUsedConstants.toList
      if let .defnInfo d := c then
        body := body ++ " | " ++ text d.value
        todo := todo ++ d.value.getUsedConstants.toList
      IO.println s!"rlt.constant\t{n}\t{body}"

theorem OAI.RltRestated {V : Type*} [Fintype V] [DecidableEq V] [Nonempty V] (r : V → V → Prop) (hr : OAI.SeymourSecondNeighborhood.IsOriented r) : ∃ v, OAI.SeymourSecondNeighborhood.GoodVertex r v := sorry

rlt_statement "OAI." OAI.RltRestated
