# How far does the contradiction reach?

## Target or family

No integers solve x²+y² = 4k+3 for any integer k. Squares modulo four
are zero or one, and the sum can never be three. **TARGET_REFUTED**
for the proposed existence of such a solution. For the broader search
for representable positive integers, this gives **FAMILY_EXCLUDED**
for the class 3 mod 4. Other classes remain. Even 1 mod 4 does not
suffice, as listing the squares up to 21 shows for 21.

## A barrier to an argument

To prove a bound for all real x, a route normalizes x by dividing by
its magnitude. At zero this operation is undefined. **ROUTE_BLOCKED**
for that global normalization. Treat zero separately and recheck the
revised route before using it. The bound may be true.

## Necessary conditions can be useful alone

If a finite simple graph has an Euler circuit through all edges then
every vertex has even degree by pairing arrivals with departures.
**NECESSARY_CONDITION**. Two disjoint triangles show why even degrees
alone cannot certify such a circuit.

## A polynomial and a missing bridge

Suppose membership requires a real conjugate. If a rational polynomial
annihilates the candidate, it annihilates all its conjugates. A strict
sum-of-squares lower bound on the whole real line would exclude membership.
Minimality is unnecessary here. With only the positivity identity and no
link from the candidate to the polynomial, membership is **UNRESOLVED**.
A successful build of that identity cannot supply the missing link.
