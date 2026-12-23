---
name: lts-earlier-together-inside
description: Find the first lost estimate. Move the comparison before the lossy operation.
---

# Locate the first lossy inequality

Write the signed expression immediately before the failing estimate. Identify the slack that the target tolerates, including strictness. Try the smallest applicable change.

- **Earlier.** Shift indices or pair opposite contributions before taking absolute values. List the unmatched endpoints and their signs. Check uniformity before moving a choice across a quantifier.
- **Together.** Optimize terms sharing a variable on the same feasible domain. For `0 ≤ x ≤ 1`, separate bounds give `x(1-x) ≤ 1`. Completing the square gives `1/4`, attained at `x = 1/2`.
- **Inside.** Encode a support, congruence or ownership constraint in the sum before estimating. Prove the expansion recovers the original quantity with exact multiplicities.

If a repair holds on only one range, derive the bound on its complement too. Substitute both into the original estimate and check the dividing endpoint before tightening either bound.

Give the identity, improved estimate, a sharp or boundary example and the first use. Check zero denominators, empty ranges and equality cases. If the remaining error still exceeds the required margin, record precisely which information is missing.
