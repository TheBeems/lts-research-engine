---
name: lts-symmetry-analysis
description: Use repeated configurations, transformations or dynamics to reduce a proof, split components, break an ambiguity or discover an invariant. Check the return to the original problem.
---

# Symmetry analysis

Before dividing by an orbit size, see
[a fixed stratum survives averaging](references/boundary.md).

Pin the target, domain, quantifiers and available side information. Identify
the costly step or lost distinction. Skip this method without a relevant
transformation or evolution rule. Choose one cheap test that could fail.

1. **Detect.** Write the proposed action on inputs, parameters, constraints,
   outputs and witnesses. Test a boundary, a fixed point and a generic input.
   Prove closure and the transformation law before identifying cases.
   A forward transition alone need not define a group action. Prove that
   invariance applies to every relevant observation, including guards and
   successor classes; a lossy projection instead needs a return implication.
   Before enumerating ordered tuples, try orbit or multiplicity classes
   symbolically, prove class coverage and count weights (including fixed
   points). A smaller census is not a proof of closure under later moves.
2. **Select one operation.** Reduce to representatives if the claim descends.
   Decompose if projections isolate simpler obligations. Break symmetry with
   a permitted observation if different answers look identical. For iterates
   look for a conserved quantity, bounded drift or a descent argument.
   See [methods](references/methods.md) for the proof each operation needs.
3. **Restore.** Write the implication back to the requested statement. Check
   exceptional orbits, compatibility of components, and any choices involved
   in transporting a witness. A reduction can settle a step with the reduced
   problem still open. Use [witness preservation](../lts-witness-preservation/SKILL.md)
   if the consumer of a quotient needs a specific distinction.
4. **Stop** at the first decisive counterexample, a verified step or the
   agreed bound. Reject only the failed map. Try one refinement if the
   failure identifies a cheap distinguishing test. Never shrink the domain
   silently. See [examples](references/examples.md).

## Optional rational breakers and strata

Use `rational-symmetry-breaker`, `degenerate-stratum` or
`exact-dimension-reduction` when a symmetry or nearly vanishing relation
seems to remove a degree of freedom. Define the permitted involution or
group action first. Test rational affine centers, invariant and
anti-invariant coordinates, and exact separating observations. A certified
interval excluding zero can separate two values; a small interval
containing zero cannot prove equality.

Derive a symbolic relation and its independent rank or dimension
consequence. Check singular parameters, vanishing denominators, fixed
points, repeated factors and exceptional orbits. A finite verification
only covers its stated domain; approximate collinearity or observed
cancellation does not justify a global dimension drop. Name the actual
return map or obstruction on the original hypotheses. Stop if the claimed
rank drop or transport fails. Record scope and surviving gap in the existing
round note. See [rational breaker examples](references/rational-breakers.md).

Report the transformation, law, surviving information, return implication,
exceptions, evidence and next obligation. Label the requested step:

- **REDUCED** — representatives and transport suffice.
- **DECOMPOSED** — components and a proved assembly rule suffice.
- **SEPARATED** — an allowed distinction resolves the requested ambiguity.
- **INVARIANT** — a conservation, evolution or descent law is proved.
- **INVALID** — an admissible example contradicts the proposed step.
- **UNRESOLVED** — a specific proof obligation remains.

For a chain, assess the final requested operation. Record subsidiary laws
separately. A conserved quantity alone need not decide the target.
