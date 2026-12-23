---
name: lts-arithmetic-tensor
description: Identify shared arithmetic constraints before bounding factors separately.
---

# Preserve shared indices

Use only when multiple factors depend on the same residue, witness or label. Identify the exact failed inequality and the improvement required. Write the original admissibility conditions before introducing arrays.

1. Give each index its full range and multiplicity. For two relations A(i,j) and B(j,k), the sum over j of A(i,j) B(j,k) counts compatible witnesses. Multiplying the marginal counts introduces pairs with different middle indices.
2. Prove both directions between original witnesses and nonzero terms. Account for signs, weights, repeated representations and normalization. Test a tiny instance with disjoint supports and another with repeated witnesses.
3. Eliminate a shared index only after all constraints on it have been included. Identify the precise inequality or factorization gained. Compare the intermediate dimensions, work and memory with direct enumeration.

For a direct proof, state the reduction the representation must deliver. Before optimizing, test whether the dimensions and ranks permit recovery. Fix shared choices across all terms and check them independently against the original relation. Separate feasible costs from attained optima and strict gains. Compare lower and upper costs on the same placement and include mixed terms and simultaneous errors.

Track constants as dimension varies and cover bounded parameters omitted by asymptotic estimates. Normalize a positive diameter only if both costs scale with the same degree. Track coefficient scaling and denominators separately under valuations.

For comparisons across places, verify the theorem's hypotheses. A simultaneous height bound needs a common tensor and compatible local choices. An approximation argument needs its own error and transfer estimates. Recheck the prime and lattice before transferring a dyadic bound.

Return the recovered identity, strongest justified bound, remaining gap and cheapest discriminating test. Drop the representation if it merely relocates the hard estimate or requires infeasible intermediate arrays.
