# Worked examples

## The same summary can support one claim and break another

Keep only the degree list of a finite simple undirected graph. A cycle of
length six and two disjoint triangles both give six entries equal to two.
The first is connected and the second disconnected. Deciding connectivity
from that list alone is **REFUTED**. If the original domain requires connected
graphs, discard this pair. It violates a hypothesis.

Counting edges from the same list is **PRESERVED**. Every edge contributes
exactly two endpoints, so half the sum gives the count. The proof covers
every graph in the domain, even though the graph cannot be reconstructed.

## Direction matters

Keep the floor of a real number x. A floor of at least 3 implies x > 2.
This sufficient condition is **PRESERVED** even though 2 and 2.5 have the
same floor and disagree on x > 2. The converse is **REFUTED** by 2.5.
For exact decisions add an integer flag. Accept floors above 2 and also
floor 2 with the flag false. Floors below 2 give x < 2. This split covers
all reals and separates the original pair.

## A witness may have to work for a whole class

For a hidden input i in {1,2,3}, return a member of {1,2,3} different
from i. If all inputs have the same code, each pair has a common valid
answer but the triple has none. A decoder receiving only the code is
**REFUTED**. One bit recording i = 1 suffices. Return 2 when set and 1
otherwise. If the decoder also receives i, the original objection disappears.

## A finite check needs a bridge

Suppose a table certifies P(0) through P(9) and the proposed extension
uses P(n) → P(n+10) for every natural n. With this precise step awaiting
proof, the route is **REPAIRABLE**. Induction in each residue class would
cover all inputs. Check the step from 0 to 10 first, then prove the general
step under the original assumptions. With just ten successes and no proposed
link to the tail, the claim over all naturals is **UNRESOLVED**.


## Equal observations, different future: accelerated Collatz

On positive odd integers let T(n) = (3n+1)/2^v, where v = v₂(3n+1).
The states 13 and 29 agree modulo 8; both select exponent 3 and decrease:
T(13)=5, T(29)=11. But the next exponents are 4 and 1 respectively.
The next summaries differ (5 mod 8 and 3 mod 8). Thus the proposed
mod-8 quotient does not preserve exact labeled future behavior. This does
not refute Collatz or rule out an abstraction for just descent existence.
As a positive control, x → x+2 preserves parity and transports all future
parities, so the parity quotient is stable for this transition.

## Finite support is not a finite observation range

One rational coordinate has finite support and one check returning that
coordinate has infinitely many possible outcomes. Replacing the check by
its sign produces three observation classes, but a later translation may
cross the sign boundaries at different times. Prove transition stability
(or a weaker named simulation) independently of counting classes.

## Project then recover, rather than identify

The map (x,y) → x forgets y. The predicate x > 0 descends; x+y > 0 does
not without additional information. If a reduction keeps a justified bound
on y, use a one-way sufficient implication, and preserve the unresolved
boundary. Do not label the projected object as its original type.

## Exact accelerated Collatz words: minimum versus mere integrality

For an exact word of positive valuations, write (D x=P n+S) for each
prefix. The final quotient must be odd, so the exact arithmetic residue
is `n ≡ (D-S)P^(-1) (mod 2D)`, not just `Pn+S ≡ 0 (mod D)`. Prove
prefix integrality and oddness from this final congruence before using
the least realizer. Intersect the actual starting-class and lower-bound
guards before identifying the least admissible instance. If 1 is terminal,
exclude earlier hits. For (4,2), 5→1→1 is arithmetic only. The first
active start is 133, giving 133→25→19.

To test whether the whole word avoids descent, intersect all contracting
prefix bounds `n ≤ floor(S/(D-P))`, using only prefixes with D>P.
This yields a sharp numerical cap; intersect it with genuine realizers.
Do not infer the external target's ratio inequality from descent alone.
For the R2.H2 ratio question use actual ordinary odd/even counts and
split exact next valuations below the ratio threshold from the entire
divisibility tail. Record all unresolved classes. The optional
`lts_research.lts.collatz_realizer` module implements these exact arithmetic
checks. See [the proof and its scope](collatz.md).
