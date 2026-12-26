# Before accepting an inverse

- **Information budget.** If the input is just y(t₀), do not supply
  y'(t₀) by evaluating a formula that still contains the unknown state.
  A finite table permits derivatives only with an extra justified model,
  such as exact polynomial interpolation under a degree bound.
- **Local versus global.** The map x ↦ x² has nonzero derivative away
  from zero, yet both signs can survive. Conversely x ↦ x³ on the reals
  is injective even at a singular derivative. Rank alone settles neither
  global question.
- **Exceptional sets.** From (a,b) ↦ (a,ab) recover b by division when
  a ≠ 0. At a = 0 every b works. Record generic recovery and the full
  exceptional fiber. Check whether the problem already excludes it.
- **Parameters and normalization.** For y = c w and w' = −w, changing
  (c,w) to (c/r,rw) preserves all outputs for admissible nonzero r.
  The observable product need not identify either factor.
- **Converse.** Squaring, clearing denominators, differentiating or
  eliminating variables can enlarge the solution set. Test constants,
  missing initial values and excluded roots against the original object.
  A counterexample to inversion can leave the forward formula intact.
- **Wrong target.** A recurrence involving other coefficients may fail to
  compute the requested subsequence. Identify the additional equations
  or the closure proof before claiming the original task solved.
