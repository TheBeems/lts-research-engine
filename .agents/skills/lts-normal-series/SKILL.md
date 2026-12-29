---
name: lts-normal-series
description: Decompose an actual finite group or permutation action into normal, chief and simple factors; track the kernels, induced action and extension needed to return to the original proof.
---

# Normal series and component decomposition

If the quotient is abelian, see
[worked handoffs](../lts-skill-selection/references/handoffs.md).

Use when the missing implication concerns a normal subgroup structure, a
primitive action, simple components, or an outer action. Not for arithmetic
recurrences or for graph symmetry without an established group action.

1. Name the finite group, action, kernel, normal subgroups, stabilizers and
   exact target. First prove the group properties you will use. For a quotient,
   write the map and its kernel; distinguish faithful, transitive, primitive
   and regular actions.
2. Choose the first useful proper normal subgroup, minimal normal subgroup
   or chief factor. Use induction on finite cardinality when a proper
   subgroup and quotient can inherit the exact hypotheses. For a minimal
   normal subgroup, identify simple direct factors and the conjugation
   action on them; do not assume each factor is normal in the ambient group.
3. Choose a specific transfer: minimal normal coordinates, a centralizer
   action on a chief factor, or an outer action on a verified simple factor.
   Use [pinned sources](references/sources.md) to match the hypotheses.
   Separate a structural theorem from classification of a particular
   factor. Avoid invoking the entire classification when a smaller lemma
   suffices. If an external result needs incompatible Lean versions or
   unproved prerequisites, keep that exact obligation conditional.
4. Assemble the induction or lift: show what survives in the subgroup,
   quotient and extension; record any remaining compatibility. A proof
   about a quotient is not a proof about the whole group or graph. Do not
   assume a trivial kernel or that an automorphism on the quotient lifts.

Return the actual normal series or explicit structural gap, a theorem to
prove for each factor, the map back, and the first unproved premise.
Stop if there is no proper reduction or if the action/factor condition
fails. Use [worked examples](references/examples.md) for distinguishing
valid decompositions from false primitivity arguments; use
[lts-sylow-hall-analysis](../lts-sylow-hall-analysis/SKILL.md) for an order
or Sylow obstruction, not another generic decomposition.
