---
name: lts-graded-operator-method
description: Derive exact injectivity, surjectivity or rank bounds from raising and lowering maps on a genuine graded witness space, with adjoints, boundary corrections and a verified commutator.
---

# Graded operators and energy identities

Use when the first missing implication concerns a genuine grading and local
raising/lowering maps, a commutator identity, or a rank bound between grades.
Not for an arbitrary matrix rank, a fitted recurrence, or a suggestive
similarity to a tensor basis.

1. Specify the field, vector spaces or linearizations, grade range, basis and
   actual admissible witnesses. Define each slot operation on valid words
   first. Check multiplicities, orientation and changes to the original
   guards; allocate explicit boundary terms for operations leaving the domain.
2. Define the lowering D and raising U, including endpoints. Prove they land
   in the claimed grades. Establish an inner product and any positive weights
   from the actual model before using adjointness. For finite real grade
   matrices, the weighted adjoint of D is W_source⁻¹ Dᵗ W_target, with the
   two positive definite Gram matrices; it is not automatically U. In complex
   spaces use conjugate transpose.
3. Compute UD−DU on the actual basis. Cancel different-slot operations only
   if both orders exist and commute there. Retain boundary and weight terms.
   With U=D* obtain the identity
   ||Dx||²−||Ux||²=⟨x,(UD−DU)x⟩. A positive definite right-hand side
   makes D injective on that grade; negative definite makes U injective.
   In finite dimensions, injectivity of the actual adjoint gives surjectivity
   of its paired map. Check kernel, endpoints and dimension counts before
   summing block ranks. An indefinite or degenerate form gives no such
   conclusion.
4. Verify one exact small grade and its boundaries, then prove the general
   algebraic identity, not just many sample matrices. Check what the rank or
   energy statement says about the original witness. Use
   [witness preservation](../lts-witness-preservation/SKILL.md) for the return
   map and unresolved boundary or residual term; use
   [symbolic rank certificates](../lts-symbolic-rank-certificates/SKILL.md)
   when a parameterized minor is a cheaper falsifier.

Return the typed operator pair, adjoint and commutator laws, grade/boundary
scope, rank or energy consequence, and exact remaining transfer obligation.
Stop on an invalid word transition, unproved weights, missing boundary
control or a rank bound unrelated to the original target.

See [worked example and Collatz proposal](references/examples.md) and
[reference scope](references/source.md). These are optional research
methods, not imported theorems or new submission checks.
