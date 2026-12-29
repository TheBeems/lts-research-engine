/- Reading example. No verifier receipt. -/
namespace LTS.WitnessPreservation

variable {X Y Z : Type} {observe : X → Z} {code : X → Y}

/-- Each observer that decodes the code must agree on code fibers. -/
theorem necessary (decode : Y → Z) (recovers : ∀ x, decode (code x) = observe x)
    {x y : X} (same : code x = code y) : observe x = observe y :=
  (recovers x).symm.trans ((congrArg decode same).trans (recovers y))

/-- Compose a return map on valid images only. No global inverse is needed. -/
theorem recover (restore : Y → X)
    (stable : ∀ x y, code x = code y → observe x = observe y)
    (sectionOnImage : ∀ x, code (restore (code x)) = code x) (x : X) :
    observe (restore (code x)) = observe x :=
  stable _ _ (sectionOnImage x)

end LTS.WitnessPreservation
