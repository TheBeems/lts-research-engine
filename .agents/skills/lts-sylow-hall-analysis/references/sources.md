# Selective pinned source references

These exact public sources are local discovery references, not imported
Lean dependencies. Verify their stated hypotheses and version before use.

- **Sylow kernel.** [SylowActionKernel.lean](https://github.com/AxiomMath/CFSG/blob/a41915e0ff87cecea74bdae2913db9b498a39c90/CFSG/GroupTheory/SylowActionKernel.lean),
  `CFSG.injective_of_isPGroup_ker_of_sylow` (unconditional, CFSG Lean 4.37.0).
  A homomorphism with a p-group kernel that detects identity on a Sylow
  p-subgroup is injective. Prove the p-group premise first.
- **Cyclic Sylow two complement.** [CyclicSylowNormalOddComplement.lean](https://github.com/AxiomMath/CFSG/blob/a41915e0ff87cecea74bdae2913db9b498a39c90/CFSG/GroupTheory/CyclicSylowNormalOddComplement.lean),
  `CFSG.exists_normal_isComplement'_of_isCyclic_sylow_two` (unconditional).
  A cyclic Sylow 2-subgroup in the stipulated finite group supplies a normal
  complement. Verify its order and the precise normal/complement conclusions.
- **Three prime simple factors.** [HerzogK3Groups.lean](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/unconditional/CFSGOutsideClean/HerzogK3Groups.lean),
  `CFSGOutsideClean.HerzogK3Groups.herzog_orders` (corpus-backed, Lean 4.36.0);
  [conditional form](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/conditional/CFSGOutside/HerzogK3Groups/Paper.lean).
  Use `herzog_orders` for membership in the order list and the separate
  `herzog_iso` for existence of an isomorphism to a Herzog catalogue member.
  Both require a finite nonabelian simple group with exactly three
  distinct prime divisors. This is not a theorem about every group of that
  order, nor about three prime factors counted with multiplicity.

Also consult the local `odd-group-order` Feit–Thompson card and
`simple-group-classification` only for actual matching premises. In
particular, an odd-order perfect finite group is trivial as a consequence
of solvability; a transitive group acting on an odd number of vertices
may nevertheless have even order.
