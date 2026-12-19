---
name: lts-proof-architecture
description: Trace the implication from each leaf to the root and account for every sibling.
---

# Map a reduction

Pin the exact conclusion and work backwards. List each required implication with its direction, hypotheses, dependencies and first use. Check that the conjunction of all children suffices. Identify missing siblings, circular dependencies and hidden existence assumptions.

For each existing lemma use $lts-lemma-transfer. Mark remaining leaves as open until verified. Return the smallest unproved leaf, a falsifying test and the effect on the root if it closes. Keep dependent submissions on hold until their parent has merged and its path is verified.
