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
