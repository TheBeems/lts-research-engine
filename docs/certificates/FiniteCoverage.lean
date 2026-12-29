/- Reading example. No verifier receipt. -/
namespace LTS.FiniteCoverage

/-- The caller supplies a covering index for each admissible input. -/
theorem covered {n : Nat} {X : Type} (admissible result : X → Prop)
    (cell : Fin n → X → Prop)
    (cover : ∀ x, admissible x → ∃ i, cell i x)
    (localProof : ∀ i x, admissible x → cell i x → result x)
    (x : X) (hx : admissible x) : result x :=
  Exists.elim (cover x hx) (fun i hi => localProof i x hx hi)

end LTS.FiniteCoverage
