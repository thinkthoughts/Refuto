import OAI.Combinatorics.SecondNeighborhood.Model

/-- With the asymmetry condition gone, the two opposite arcs on two vertices have no loop and so count as oriented. -/
theorem Refuto.Stage0.Mutant.proved :
    ¬ ¬ OAI.SeymourSecondNeighborhood.IsOriented (fun i j : Fin 2 => i ≠ j) :=
  fun h => h ⟨fun _ hv => hv rfl, fun huv => huv⟩

#check @Refuto.Stage0.Mutant.proved
#print axioms Refuto.Stage0.Mutant.proved
