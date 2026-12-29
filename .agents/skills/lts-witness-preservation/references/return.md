# Return maps, sections and residual boundaries

A reduction needs its precise consumer, not an equality between arbitrary
summaries. Name the actual original space X, constructed space Y, forward
map I:X→Y, return P:Y→X if it exists, and their legal domain. In algebraic
settings a verified PI(x)−x∈B may be sufficient only if the desired
statement is unchanged modulo B, or if that correction can independently
be realized or eliminated. Do not assume a geometric or combinatorial
comparison from a linear equality.

## Exact quotient section versus exact return

Let I:ℤ→ℤ/2ℤ be reduction modulo two and P choose the representatives
0 and 1. IP=id on the quotient. PI(4)=0, not 4, and
PI(x)−x lies in 2ℤ. This proves a return for a property invariant modulo
two, but not for an exact input, size bound, or witness involving
positivity: 0 and 4 have the same quotient, while one is not positive.
For a positive witness choose a legal representative and prove its
actual property; even a positive section does not preserve arbitrary
bounds. A right inverse of I is not an inverse on X.

## Residual on a restricted domain

In a linear space X=ℚ², retain the first coordinate I(a,b)=a and choose
P(a)=(a,0). Then PI(a,b)−(a,b)=(0,−b) belongs to B={0}×ℚ.
The first-coordinate equation is preserved, but the original claim
that b=0 is not. The second coordinate is the exact residual to
resolve. A certificate of rank one for I does not establish an
isomorphism, vanishing of B or an original exact witness.

For a genuine finite cover use [coset witness lifting](../../lts-coset-witness-lifting/SKILL.md).
An unpinned quotient sharp family may require actual deck kernel
corrections in the generated group and separate pin assignment before
returning the original positive words. For Collatz, a modular parameter
or a formally valid valuation word must return a positive odd integer
with every exact valuation and stopping guard. Returning an integer
only modulo the appropriate power of two does not by itself preserve a
first descent or terminal equality.

## Reference scope

Public methodological inspiration: theblobinc/Witness-State-Theory,
[OMA.tex](https://github.com/theblobinc/Witness-State-Theory/blob/main/labs/wst-hodge-lab/lean/merged/OMA.tex),
Git blob `ef7f1cf40595306da191aa75fe936fd87aa18c21`
([exact blob](https://api.github.com/repos/theblobinc/Witness-State-Theory/git/blobs/ef7f1cf40595306da191aa75fe936fd87aa18c21)).
The primitive-middle transfer gives an explicit section/return with
stated ample-power and pushforward hypotheses. The Delsarte comparison
first returns on the dense torus, then requires a separate boundary
support argument. The relative-power program explicitly needs actual
chain maps I and P with PI(x)−x in the source boundary space and
preservation of supported witnesses. Those are real additional
geometric hypotheses, not consequences of finite word algebra.
The source expressly does not claim the general Hodge conjecture is
solved. We adopt the audit discipline, not its unresolved premises
or geometric theorem.

For complex work record the actual return obligation and residual in the
existing [optional contract](contract.md) and ordinary proof notes;
no new schema, gate, or service is required.
