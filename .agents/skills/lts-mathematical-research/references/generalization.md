# When a local step fails to cover the claim

## Strengthen the hypothesis where the recursive call needs it

Suppose F(0,a) = a and F(n+1,a) = F(n,a+2n+1) on naturals.
The proposed identity F(n,0) = n² leaves F(n,2n+1) untouched.
Generalize a **before** induction on n. At zero F(0,a) = a + 0².
In the successor case apply the hypothesis at a+2n+1 to get
a+2n+1+n² = a+(n+1)². Only now set a = 0. If the domain restricts
a, check closure of the shifted argument or strengthen the invariant too.

## Minimal counterexample and descent

Claim that each integer n ≥ 2 factors into primes. A least counterexample
exists among naturals if there is one. It cannot be prime. A nontrivial
factorization n = ab supplies a,b ≥ 2 and both are smaller. Minimality
therefore supplies two product lists. Concatenation yields the contradiction.
A factor 1 breaks both domain and strict decrease. For a different order
supply well-foundedness. A decreasing positive real can halve forever.

When presenting a reduction, draw the two edges. A factorization of a
alone leaves b open. In general a proof of A ∧ B needs both, with the
same parameters. From ∃x A(x) and ∃x B(x), even on two points, disjoint
singletons refute the shared conclusion. Seek a joint construction or
a theorem that transports a witness between the fibers.

## Quantifiers and uniformity

For each finite set of naturals there is a strict upper bound (use zero
for the empty set and successor of the maximum otherwise). Applying that
lemma to successively larger prefixes produces different bounds.
No natural bounds all naturals. To reuse a constant across instances,
list allowed dependencies and test the proposed constant against its own
successor. Report a pointwise result if that is all the proof gives.

## Finite evidence and compactness

Agreement of two polynomials of degree at most d at d+1 distinct points
over a field proves equality by the root bound on the difference.
Without the degree bound, adding the product of the factors X−x over
sampled points defeats every finite table. Repeated samples add no roots.

For closed constraints on one compact space, nonempty intersection for
every finite subfamily gives a common point. Otherwise the open complements
cover the space and a finite subcover contradicts the hypothesis.
On [0,1] the sets (0,1/n] for positive n fail closedness. The closed
rays [n,∞) in ℝ fail compactness of the ambient space. Neither family has
a common point. For finite-alphabet trees use finite branching, prefix
closure and arbitrarily deep nodes to choose a child of unbounded depth at
each step. State separately why an infinite path is an admissible witness.
A path need not compute the requested object or reach a terminal state.
