# Selective pinned source references

These CFSG-applications references use Lean 4.36.0 and the pinned source
revision 15cab20add0a9f7ebe69fa8907e8b8f20267049f. They are theorem leads,
not verified LTS imports. Match each exact statement and its premises.

- **Hall–Paige.** [HallPaige.lean](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/unconditional/CFSGOutsideClean/HallPaige.lean),
  `CFSGOutsideClean.HallPaige.hall_paige` (corpus-backed);
  [conditional proof](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/conditional/CFSGOutside/HallPaige/Main.lean).
  Complete mappings exist precisely under the stated Sylow 2-subgroup
  criterion. This does not establish a Faber sharp witness for prescribed
  generators or graph.
- **Common transversal.** [DoubleCosets.lean](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/conditional/CFSGOutside/HallPaige/DoubleCosets.lean),
  `CFSGOutside.HallPaige.exists_equiv_quotient_common_rep` (unconditional
  at its scope). Equal-order subgroups admit a coset bijection with common
  representatives. Additional product and pin constraints are separate.
- **Double-coset transport.** Same source,
  `CFSGOutside.HallPaige.hasCompleteMapping_of_doubleCoset_perms`
  (conditional), with explicit
  [Cosets.lean](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/conditional/CFSGOutside/HallPaige/Cosets.lean),
  `CFSGOutside.HallPaige.cosetStatement` ingredient. Build actual
  cardinality-preserving permutations and local product witnesses.
- **Weighted orbital matching.** [OrbitalMatching.lean](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/conditional/CFSGOutside/HallPaige/OrbitalMatching.lean),
  `CFSGOutside.HallPaige.exists_equiv_of_flow` (unconditional at its scope).
  On a finite labelled relation, check the two uniformity counts for
  every label pair. The flow F has nonnegative integer entries and exact
  row and column capacities. F(i,j) > 0 requires that each member of
  i has a successor in j. Together these give a permitted permutation,
  not automatically a coupled family of permutations.

Use the local cards `hall-paige`, `common-transversal`,
`double-coset-lift`, `orbital-flow` and `perfect-codes` selectively.

A verified covering or deck-lift gap may select this skill without any
direct CFSG theorem card. Establish the covering lemma from the actual
relation instead of substituting unrelated Hall–Paige statements.
