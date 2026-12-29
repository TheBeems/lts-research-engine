# Exact gluing and charged residuals

These are independent method adaptations of pinned public references.
Neither an external proof nor its subject name supplies a theorem about
the assigned LTS target.

## Four checks on the same object

1. **Normalize failure.** Identify the real failed implication, legal
   normalization, exact obstruction and the parameter that remains free.
   A normalized model must retain the implication back to the source.
2. **Exact boundary.** For finite sets of left/right configurations A and B
   with boundary maps a,b into one typed set Y, the legal gluing set is
   {(x,z):a(x)=b(z)}. With weights u,v in a common commutative semiring, its
   total weight is sum over y in Y of (sum over a(x)=y of u(x)) times
   (sum over b(z)=y of v(z)). This is partition by the common label and
   distributivity, not multiplication of the two total weights. Check
   orientation, signs, multiplicities, missing labels and actual readout.
   If weights are coupled across the boundary, keep the joint weight or
   prove factorization. A matching trace or cardinality is insufficient.
3. **Charge the repair.** Specify every legal correction, its domain,
   compatibility with earlier pins, and a well-founded measure D, e.g.
   a natural number of wrong interface labels. Prove D decreases strictly
   at each repair and D=0 implies full compatibility. If the cost c at a
   repair is at most K(D_before-D_after), telescoping gives total cost
   at most K D_initial. Prove existence of a correction whenever D>0,
   not just that a chosen move decreases it. A weighted or lexicographic
   measure needs its own well-foundedness and cost argument.
4. **Joint constraints.** Put every simultaneously required readout into
   the same map M over its stated field. Use an actual nonzero minor or
   rank theorem; independent row ranks do not add across overlaps.
   For equations Mx=b, compare rank(M) with rank([M|b]) to establish
   consistency over a field. Even consistency need not give a legal
   permutation, integral point, bounded witness or generated word.
   Check these separately with
   [symbolic rank certificates](../../lts-symbolic-rank-certificates/SKILL.md)
   and [witness preservation](../../lts-witness-preservation/SKILL.md).

## Faber: boundary bijections and local corrections

Consider two candidate permutations on {0,1,2} and {1,2,3}, with overlap
{1,2}. The first swaps 1 and 2 and fixes 0. The second fixes all its
points. Each is individually bijective and their overlap image is the
same set, but they disagree at the common inputs. They cannot be glued.
If both swap the boundary and fix the two remaining points, the glued
permutation is well-defined and bijective. This elementary instance is
not a legal Faber factorization by itself.

On a finite interface, suppose actual and desired label maps are
bijections onto the same label set and every transposition of two
non-pinned boundary outputs is a legal correction of the actual
witness, preserving the other constraints. Let D count disagreement
positions. For any wrong position x, find the unique y currently carrying
its desired label. Then y is also wrong (otherwise the desired bijection
would identify x and y), so neither is pinned if pins were already right.
Swapping their outputs fixes x, preserves correct positions, and fixes
possibly y. D falls by at least one; at most D_initial unit-cost swaps
suffice. The substantive Faber question is whether the actual generated
subgroup and admissible factorization support such transpositions
without destroying pointwise pins or sharpness. Do not assume them.
A single row repair also does not prove all rows remain disjoint.

## Collatz: actual endpoint, not a parity label

For the accelerated odd map T(n)=(3n+1)/2^a with
a=v2(3n+1), the first steps 3→5 and 7→11 both have a=1.
A suffix beginning at 5 can be attached to the first prefix, not to the
second by agreement of parity or valuation alone. The glue label must
include the actual endpoint, or a proved witness-preserving compression.
A word of two steps with valuations a,b gives
2^(a+b) T²(n)=9n+3+2^a, on inputs realizing both exact valuations.
This is derived by substitution, not a claim all n realize the word.
Before a shared endpoint or common-tail proof, show exact oddness,
valuation guards, positivity and the target's active stopping convention.
The return must preserve the original counterexample or descent witness.
A residual arithmetic discrepancy is not repairable merely because it
is small; prove a legal correction, decreasing measure and its budget.

## Source atlas (reference only)

The primary statements below are pointers into
[GLN at exact revision 9924a35](https://github.com/constantterm/gln/tree/9924a353b78b2920c20fdf585ae0e302d6206451).
Consult exact definitions/binders before citing any transfer:

- [Gluing.lean](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/GaussianModel/AbcAndZeta/NonTreeFunctional/VertexModels/Gluing.lean),
  blob `afd7509589e44ad1cb339f7e7945544cce854b34`,
  `partitionFunction_glued`: actual paired legs, discs, forms and maps;
  finite weighted sum on the common label.
- [SpectralMeasure/Laws.lean](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/GaussianModel/AbcAndZeta/ModuloPrime/SpectralMeasure/Laws.lean),
  blob `35ac43872d133680ea1ea648c95c20cb278abdc0`,
  `filtration_mono` and `filtration_leAlong_pow_mul`: actual spectral
  representation/profile and prime-power premises, not generic rank.
- [SurfaceMap/Division.lean](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/ForMathlib/Combinatorics/SurfaceMap/Division.lean),
  blob `b71d0ea9fe20afe08491a1ea15aee225bef427d6`,
  `clusterMass_le` and `card_cut_le`: degree≤4, unique darts,
  genuine embedding genus and stated cost. No general graph-complexity
  or P=NP conclusion is established by this reference.

Three more scoped GLN mechanisms (same exact revision) are useful when
the actual blocker matches:

- [PCurvature/CircleEstimates/Main.lean](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/PCurvature/CircleEstimates/Main.lean),
  blob `25e8d9fe270543bb1efc309635d86d44daf66ede`,
  `Sys.Tame.three_circles`: tame irreducible system, degree bound N and
  small initial coefficients. Its estimate normalizes the maximum
  coefficient to one. An arbitrary target normalization needs its own
  nonzero scale and legal inverse, and does not inherit the estimate.
- [PCurvature/Basic/LinearDescent.lean](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/PCurvature/Basic/LinearDescent.lean),
  blob `ee54c7ded710bb0e0fcdff0574fdb65b4e9cab16`,
  `exists_down_det`: actual nonzero determinant over L⟦X⟧ descends
  nontrivially under suitable base-linear maps L→K, one for each
  column. Not a single global witness map or general simultaneous lift.
- [Spectrum/MinimalDegree.lean](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/ForMathlib/LinearAlgebra/Spectrum/MinimalDegree.lean),
  blob `c979ae020a5683c79318d05223f788eae4b87af7`,
  `exists_isHomogeneous_forall_minpolyDegree_le`: for an actual square
  matrix A of size n over a field, a homogeneous polynomial of degree
  at most n² nonzero at A; every B where it is nonzero has the specified
  minimal-polynomial degree lower bound. That invariant is not matrix
  rank; do not call the polynomial a minor without proving it.

For discovery, the
[GLN methods atlas](https://github.com/kimihiro64/math-research-template/blob/557fe26b50544b866f116db65e49b5c0b60fd802/.agents/skills/mathematical-research/references/gln-proof-methods.md)
(blob `4c6529815681306537a2bcdf443b6db2a6421d9d`) and
[Gaussian-model reference](https://github.com/kimihiro64/math-research-template/blob/557fe26b50544b866f116db65e49b5c0b60fd802/.agents/skills/arithmetic-tensor-geometry/references/gaussian-model.md)
(blob `93315a6b4a2001ce54a1f080955220c54fc62020`) at that same
template revision provide a broader 14-mechanism navigation aid.
Here we retain only normalized failure, witness descent, defect budget,
joint separation, rank minor and exact intersection; other methods already
have dedicated engine skills. The template summaries are not proof
authority. Neither external corpus is imported or downloaded by the engine.
