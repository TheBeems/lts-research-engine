---
name: lts-sylow-hall-analysis
description: Use actual prime-power orders, Sylow and Hall subgroups, normalizers and index arithmetic to prove finite-group obstructions or find smaller exact group-theoretic obligations.
---

# Sylow and Hall obstruction

If a prime divides the subgroup order, see
[worked handoffs](../lts-skill-selection/references/handoffs.md).

Choose this method for an actual finite group with a prime-power kernel,
index, odd Hall subgroup, perfectness, or group-order restriction. Do not
use a prime graph degree as a group-order assertion.

1. Identify the subgroup and ambient group, exact orders and indices.
   Record the prime-power facts as equations or divisibility statements,
   using Lagrange and Sylow constraints. Keep order and orbit size separate;
   cardinality of a vertex stabilizer can change the group's order.
2. Select one useful local reduction, rather than classify everything:
   - a p-group kernel whose triviality is detected on a Sylow p-subgroup;
   - an odd Hall subgroup and its normalizer or a cyclic Sylow 2-subgroup
     whose complement constrains a perfect group;
   - a proved simple factor with limited prime divisors.
   Read only the relevant [pinned source](references/sources.md). Check
   cardinality, normality, simplicity and conjugacy hypotheses explicitly.
3. Prove the necessary transfer: restriction to a normal subgroup, image
   in a quotient, normalizer extension or complement. If conjugacy or
   existence of a Hall subgroup is needed, prove it for the actual group
   or leave it as a separate named premise. Do not assume every odd index
   subgroup has an odd Hall complement or all complements conjugate.
4. Derive an exact contradiction or constructive smaller case, state which
   branches remain, and verify that the conclusion transfers to the
   original graph/action or proof obligation. A passing order test is
   necessary, not sufficient. Classification references are not local Lean
   proofs until compatible evidence discharges their assumptions.

Return the prime/index invariant or Hall extension, exact applicability
conditions, surviving cases and the next test. Stop when the restriction
fails to produce a genuine reduction; do not enlarge a finite census.
Use [examples](references/examples.md) for common kernel/order errors and
[lts-normal-series](../lts-normal-series/SKILL.md) for induction through
actual normal factors.
