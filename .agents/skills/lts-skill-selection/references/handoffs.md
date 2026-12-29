# Worked handoffs

Use only the case relevant to the missing implication. These are synthetic
examples of content for an existing response. Adapt to the requested
format. Never copy a hypothetical status or replace required records.

## Normal series

- Target and input — Decide whether S₃ is abelian, using A₃.
- Premises — A₃ is normal of index two and cyclic of order three.
- Proposed step — Both kernel and quotient are abelian.
- Evidence — The sign map has kernel A₃ and image of order two.
- Failure — The transpositions (12) and (23) do not commute.
- Repair — Conclude solvability by the normal series with abelian factors.
- Residual — To obtain commutativity in another extension, control mixed commutators and lifts.
- Decision — Stop the abelian argument. Keep the series.

## Sylow and Hall

- Target and input — Test the Hall property for the subgroup of order two in a cyclic group of order six.
- Premises — Subgroup order two and index three are coprime.
- Proposed step — The subgroup contains the entire two-part.
- Evidence — The largest power of two dividing six is two.
- Failure — In the cyclic group of order four, order two leaves index two.
- Repair — Compute the index before calling an order-two subgroup Sylow.
- Residual — Existence alone gives no normality for an arbitrary Sylow subgroup.
- Decision — Reuse only with the index check.

## Lifting a pinned matching

- Target and input — Lift parity classes in ℤ/4 to a parity-preserving permutation.
- Premises — Both source and destination classes have two elements.
- Proposed step — Match each class identically and extend the pin 0 ↦ 2.
- Evidence — Swap 0 and 2, fixing 1 and 3.
- Failure — Also pinning 2 ↦ 2 collides despite balanced class sizes.
- Repair — Check distinct legal pins, remove their endpoints and match the residual graph.
- Residual — With restricted edges prove Hall's condition on every subset or supply a matching.
- Decision — Reject incompatible pins. Preserve the unpinned construction.

## Countercheck and repair

- Target and input — Check the claimed minimum of x² over 0 < x ≤ 1.
- Premises — Zero is a lower bound. The domain excludes zero.
- Proposed step — Return zero as a minimum using the closed interval.
- Evidence — The closed interval really does have minimizer zero.
- Failure — Every admissible x has a better admissible x/2.
- Repair — For each ε > 0 use min(1, √ε/2) to prove infimum zero.
- Residual — Infimum alone fails a request for a realizing point.
- Decision — Hand back a refutation of attainment. Reopen only if the domain changes.

## Graded operator boundary

- Target and input — Rank of lowering on two binary slots.
- Premises — All four words allowed, ordinary orthonormal basis.
- Proposed step — Use the adjoint raising map and commutator sign.
- Evidence — The true commutator diagonal is −2,0,0,2.
- Failure — Delete 11; the truncated commutator sends 10 to 10+01.
- Repair — Prove the restricted commutator with the boundary term.
- Residual — Return the bound to a genuine trajectory or witness.
- Decision — Select graded operators only if the admissible grading and maps are proved.

## Simultaneous symbolic rank

- Target and input — Require both 1×1 minors t and t−1 to be nonzero.
- Premises — A genuine one-parameter family over the stated field.
- Proposed step — Multiply the two determinants.
- Evidence — Over ℚ, t=2 witnesses simultaneous nonvanishing.
- Failure — Over 𝔽₂ the nonzero polynomial vanishes at both legal points.
- Repair — Prove existence on the actual parameter domain, or exhibit a legal point.
- Residual — A matrix rank still needs its original witness implication.
- Decision — Select symbolic rank certificates; reject ambient genericity alone.

For a failed route keep its exact revision, smallest witness and changed
assumption in the authorized handoff. A positive check of one premise
does not approve a proposed change of target.
