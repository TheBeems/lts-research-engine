# Worked examples

## 1. Complete mapping and prescribed witness are not equivalent

On additive C₃, θ(x)=x is a bijection and x+θ(x)=2x is also a bijection,
so this is a complete mapping. On C₂, the only permutations are x and
x+1; x+θ(x) is constant in both cases. This checks a concrete boundary
of the Hall–Paige criterion. A complete mapping of C₃ still does not
tell us that arbitrary graph factors are legal or that their required pins
occur in a sharp family.

## 2. Common representatives can solve a two-way constraint

Let G=C₂×C₂ with elements 0,a,b,a+b, H={0,a} and K={0,b}.
The set {0,a+b} contains one member of each left coset of H and K.
It is a common transversal. If an additional constraint requires a
specific member a, recheck the whole transversal; arbitrary pins are
not supplied by the existence theorem.

## 3. A binary covering lift

Let the quotient vertices be Y=ℤ/3ℤ, with directed edges to y+1 and y−1.
The original vertices are Y×C₂; edges from (y,t) go to (y+1,t) and
(y−1,t+1). Projection onto Y has exactly one successor above each
quotient successor and exactly one predecessor above each quotient
predecessor. Consequently quotient factors A(y)=y+1, B(y)=y−1 have
unique permutation lifts p(y,t)=(y+1,t) and q(y,t)=(y−1,t+1).
Both lift laws and legal coverage hold. If a new quotient pair is chosen,
its edges must be legal in the quotient. Existence of a lift alone does
not prove that its generated group includes every required deck element.
For a sharp family, certify the subgroup membership, uniqueness for every
start and destination, and all pins separately.
