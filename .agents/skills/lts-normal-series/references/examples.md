# Worked examples

## 1. Split a finite normal subgroup, not the entire group

For G = A₅ × A₅, let N = A₅ × 1. Projection to the second factor has
kernel N and G/N is isomorphic to A₅. Both factors are simple, but a
statement about the two factors only gives a statement about G once the
wanted invariant is shown to behave under direct products. The diagonal
subgroup {(g,g)} is not normal: conjugation in just one coordinate need
not preserve it. Do not count it as a normal component.

**Return test:** if the target is a faithful action, show that kernel and
quotient actions jointly detect every element; if the target is a witness,
prove that the two factor witnesses combine and respect the original pins.

## 2. Transitive is not primitive

The regular action of C₄ on four points is transitive but imprimitive.
Its subgroup C₂ has two orbits of size two: the cosets are an invariant
block system. A theorem about nontrivial normal subgroups in primitive
actions is inapplicable until primitivity is proved. Instead derive a
smaller quotient action on the two blocks, then check the fiber action.
A regular action on the quotient does not force a regular lift on the four
points.

## 3. Induction across a proper normal subgroup

Given a finite group G, 1 < N < G normal, and a proposed property P,
prove P(N) and P(G/N) only if both have all the premises of the induction.
Then identify an extension lemma, schematically
`P(N) ∧ P(G/N) ∧ compatibility → P(G)`.
Neither P(G/N) nor P(N) alone allows the conclusion. If compatibility is
unknown, report that precise missing return implication instead of
repeating finite group examples.
