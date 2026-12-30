---
name: lts-structural-obstruction
description: Derive a necessary condition to rule out a target, candidate family or proof route. Use for impossibility arguments and structural barriers that go beyond isolated failures.
---

# Structural obstruction

Before declaring impossibility, see
[which proposition failed](references/boundary.md).

Write the original target with quantifiers. Name the assertion A being
tested and its relationship to the target. Separate an existence claim,
a restricted family, a proposed lemma and a choice of proof technique.
Skip unrelated tasks. For a direct check of an existing candidate see
[countercheck](../lts-countercheck/SKILL.md).

1. Assume A on its stated domain. Derive a cheap, checkable consequence
   N. Prove A → N with every side condition. Reject circular premises.
   Try one [obstruction](references/methods.md) with a concrete reason
   to expect a contradiction.
2. Establish ¬N independently from admissible data or a general bound.
   Check the sign, direction, equality cases, field and quantifiers.
   A passing test gives no converse. A search miss needs exhaustive
   coverage before it proves absence. If finite replay or exact rational
   cancellation can establish ¬N, use [compact certificates](../lts-lean-formalization/references/compact-certificates.md)
   and prove the original-to-system implication independently.
3. Trace the contradiction back to its precise scope. To refute existence
   exclude every admissible witness. To refute a universal statement
   exhibit one admissible failure. Check the complement before lifting
   a family exclusion to the parent. A failed premise only blocks routes
   that require it.
4. Stop at a decisive contradiction, a useful new necessary condition
   or the agreed limit. Give the smallest remaining test and preserve
   unaffected branches. See [worked cases](references/examples.md).

Report the strongest established verdict for the requested target, the
implication, evidence for each link, exceptions and surviving alternatives.

- **TARGET_REFUTED** — the original claim itself is contradicted.
- **FAMILY_EXCLUDED** — every member of a specified proper candidate
  family fails. Give the residual domain.
- **ROUTE_BLOCKED** — a required step of this argument fails. State
  which premise or method would need to change.
- **NECESSARY_CONDITION** — a useful restriction follows, with no
  established contradiction at the requested scope.
- **UNRESOLVED** — identify the missing implication or evidence.

Request independent review before relying on a refutation. Keep the
assigned step distinct from its ancestors and from official verdicts.
