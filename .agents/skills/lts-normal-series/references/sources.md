# Selective pinned source references

The engine's local CFSG index returns these theorem cards with exact
revisions, declaration names and hypotheses. They are literature leads,
not local LTS Lean imports. CFSG references use Lean 4.37.0, applications
4.36.0; LTS currently uses 4.33.1. Read the precise declaration before
transferring it. Distinguish conditional and corpus-backed theorems.

- **Minimal normal components.** [MinimalNormal.lean](https://github.com/AxiomMath/CFSG/blob/a41915e0ff87cecea74bdae2913db9b498a39c90/CFSG/GroupTheory/LocalCores/MinimalNormal.lean), `CFSG.LocalCores.minimal_normal_simple_factors` (unconditional). A finite nontrivial minimal normal subgroup has conjugate simple factors in an internal direct product. Verify normality in the subgroup versus the ambient group.
- **Chief factor action.** [ChiefFactorScalar.lean](https://github.com/AxiomMath/CFSG/blob/a41915e0ff87cecea74bdae2913db9b498a39c90/CFSG/GroupTheory/ChiefFactorScalar.lean), `CFSG.GroupTheory.trivial_or_fixedPointFree_of_isChiefFactorUnder` (unconditional). The corpus hypothesis `IsChiefFactorUnder r Y M N` means N < M, Y normalizes both ends, N is normal in M, M/N is abelian with every element killed by the r-th power, and no proper intermediate Y-normalized subgroup exists. An element centralizing Y and normalizing both ends acts trivially or without nonidentity fixed points. It is not a claim about arbitrary or nonabelian chief factors.
- **Normal series from rank and radical.** [KurdachenkoShumyatsky.lean](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/unconditional/CFSGOutsideClean/KurdachenkoShumyatsky.lean), `CFSGOutsideClean.KurdachenkoShumyatsky.schrei` (corpus-backed), and [conditional version](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/conditional/CFSGOutside/KurdachenkoShumyatsky/Paper.lean). Trivial solvable radical and uniform subgroup rank imply a bounded direct product of simple factors with further soluble/finite-index structure. Generation by r elements is not uniform rank r.

- **Special graph actions.** In [Baddeley.lean](https://github.com/AxiomMath/CFSG-applications/blob/15cab20add0a9f7ebe69fa8907e8b8f20267049f/unconditional/CFSGOutsideClean/Baddeley.lean)
  use `lemma_6_1` for existence and uniqueness in a special pair.
  Use `lemma_6_2` for containment and minimal normality in H ≤ G only
  after checking that H also forms a special pair on the same graph.

Related local cards: `simple-group-classification`, `schreier-outer`,
`primitive-normal-action`, `component-direct-product`, `two-arc-normal`.
Choose a card only when the actual hypotheses are proved or named as
remaining obligations. In particular, do not apply a theorem about
undirected 2-arc-transitive graphs to an arbitrary directed graph.
