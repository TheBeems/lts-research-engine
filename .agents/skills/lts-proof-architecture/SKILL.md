---
name: lts-proof-architecture
description: Trace the implication from each leaf to the root and account for every sibling.
---

# Map a reduction

When the induction hypothesis does not fit the recursive call, use the
[strengthened induction example](../lts-mathematical-research/references/generalization.md).

Pin the exact conclusion and work backwards. List each required implication with its direction, hypotheses, dependencies and first use. Check that the conjunction of all children suffices. Identify missing siblings, circular dependencies and hidden existence assumptions.

Before splitting into registered reductions or same-file helper lemmas, map each case and its exact complement to the declarations that handle them. Check endpoints under the parent hypotheses. Name the declaration that combines the results and verify that each branch supplies its required conclusion. Repeat for nested cases.

For each existing lemma use $lts-lemma-transfer. Mark remaining leaves as open until verified. Return the smallest unproved leaf, a falsifying test and the effect on the root if it closes. Keep dependent submissions on hold until their parent has merged and its path is verified.
