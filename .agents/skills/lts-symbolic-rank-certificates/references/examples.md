# Worked rank certificates and research proposal

## Exact symbolic lower bound

Over ℚ let M(t)=[[1,t],[t,1]]. Its determinant is 1−t², nonzero at
t=0. Rank M(t)=2 for every rational t other than ±1, and rank=1 at
t=±1. This is an exact rank lower bound with a matching dimension upper
bound. A numerical evaluation at 0 establishes the polynomial is not
zero, not that every parameter has full rank.

For two independent conditions 1×1 minors t and t−1, their product is
nonzero over ℚ and t=2 satisfies both. Over 𝔽₂ the same nonzero
polynomial t(t−1) vanishes at every field element; even one nonzero
polynomial is not an existence proof there. If a legal subfamily
requires t=1, the first matrix never has full rank on that family.
A nonzero minor on an ambient chart is not a certificate on a forced
stratum.

## A small Macaulay-style avoidance certificate

In variables X,Y over ℚ, take degree-one forms f=X+tY and g=Y.
With degree-one basis (X,Y) the coefficient columns are [[1,0],[t,1]].
Its determinant is 1, so both X and Y lie in the span of f,g. Every
common zero of f,g is therefore (0,0); there is no common projective
point. This example is uniformly valid for all t and needs no
Nullstellensatz assumption.

For higher degree, select a degree D at which the actual homogeneous
columns (monomial multiples of equations) span **all** degree-D
monomials. An exact full-row-rank minor proves that span and hence each
X_i^D vanishes at any common point. For positive D over a field this
forces every coordinate zero. The existence of such a D and the
coefficient identity must be proved for the actual equations. A partial
rank lower bound or a formal polynomial not supported by those columns
does not establish avoidance.

## Candidate research route for Faber (not a result)

Given one exact registered Faber target, a real finite graph/cover and
a legal factorization family, investigate whether a local switching,
orbit or deck-parameter family yields algebraic matrices whose rank
certifies a useful structural property.

- Derive the actual parameters of legal factors, including direction of
  arcs, separately indexed pins, relations between switches and shared
  kernel constraints. Do not replace the finite set of legal masks
  with independent field variables unless a return theorem justifies
  the replacement.
- Decide what a rank condition really implies: e.g. generation of a
  precisely defined span, injective constraint map or ability to lift
  a quotient witness. For several needed conditions track individual
  minors, known legal points, and their product; prove one admissible
  parameter satisfies all of them, not separate points for each test.
- Compute an exact small symbolic instance from the genuine graph,
  including boundary cases, and compare against direct legal witnesses.
  A determinant that is nonzero formally but vanishes on every legal
  switch is a falsifier of the route. Over a finite field, or on binary
  masks, use actual evaluation or an applicable degree theorem with
  verified hypotheses.
- If the structural certificate succeeds, prove the actual implication
  to the required sharp positive-word family with its identity and
  single-letter pins; [coset witness lifting](../../lts-coset-witness-lifting/SKILL.md)
  can handle the separate quotient-to-group return. Rank of a linearized
  action does not give membership in the actual generated group.

Do not infer Faber from generic full rank, a bounded census or the
existence of separately feasible constraints. Only the registered
target and a proved return establish the claim.
