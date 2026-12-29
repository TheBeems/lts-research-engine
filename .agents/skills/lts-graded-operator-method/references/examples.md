# Worked operator example and research proposal

## Exact two-slot model

Let V be the real vector space with orthonormal basis 00, 10, 01, 11.
Grade a word by its number j of ones. Let D sum all words obtained by
replacing one 1 with 0, and U sum the reverse replacements. Thus

- D(00)=0, D(10)=D(01)=00, D(11)=10+01.
- U(00)=10+01, U(10)=U(01)=11, U(11)=0.

Every directed lowering edge is a reverse raising edge with identical
coefficient, hence U=D*. Direct evaluation gives UD−DU on the ordered
basis as diag(−2,0,0,2): different-slot terms cancel, while each 1
contributes +1 and each 0 contributes −1. The energy identity follows
by taking the inner product with x. D injects grade 2 into grade 1,
and surjects grade 1 onto grade 0. The two image lines are in distinct
grades, so rank D=2 and its kernel has dimension 2.

For m unrestricted binary slots the same cancellation proves weight
2j−m on grade j. The grade dimensions are binomial(m,j); if 2j>m,
D is injective, and otherwise for j≥1 the paired U on grade j−1
is injective, making D surjective. The grade-zero map has zero
target. Consequently the rank on grade j is
min(binomial(m,j), binomial(m,j−1)), with binomial(m,−1)=0.

## Nearby failure: truncate the word space

Delete 11 and define U and D by retaining only edges between 00,10,01.
They are still adjoint, but UD−DU sends 10 to 10+01, not zero.
The missing raising/lowering path creates a boundary term. D now has
rank 1, not 2. Likewise changing inner-product weights without
changing U may destroy adjointness. A positive commutator on a larger
ambient space does not establish the same identity on a restricted
space of witnesses. The correction must be proved, not discarded.

## Candidate research route for Collatz (not a result)

For one exact accelerated odd-to-odd target, investigate whether a
family of admissible valuation words admits operators that exchange
or raise/lower exponent entries. For example, start with a fixed word
length and a bounded alphabet of exponents, grading by a specified
exponent sum. A word replacement is not an actual Collatz operation
merely because the formal affine coefficients are computable.

1. Define the input odd integer, stopping guard, exact valuation word,
   terminal equality or descent and allowed grade. Prove each word
   operation preserves these guards or has an explicit residual.
2. On the smallest nontrivial grades compute exact arithmetic
   realizability and genuine active witnesses, including positivity,
   exact valuations and no earlier terminal hit. Check both orders of
   candidate commuting slot operations and every missing boundary.
3. If a real graph of reversible operations survives, choose coefficients
   and positive weights by solving the adjoint equations; prove the
   required identity on each actual edge. Try a commutator sign bound
   or an injection from a certified good grade into a residual grade.
   For a density target also prove the mass/count interpretation.
4. Falsify the naive relation by a pair of words whose replacement
   violates a valuation, terminal or common-tail constraint. Stop or
   repair if the admissible domain is not closed, the weight equations
   fail, or a boundary cannot be controlled. Do not extrapolate finite
   word counts to all integers or infer infinite trajectory realization.

Use the [actual witness audit](../../lts-witness-preservation/SKILL.md)
and [minimum-realizer guide](../../lts-witness-preservation/references/collatz.md).
No raising/lowering operation, energy bound or Collatz descent theorem is
assumed for this proposal. It needs a new return proof against the exact
registered target.
