# Worked examples

## 1. Test the right Sylow kernel

The quotient f: C₆ → C₃ has kernel of order two. Its restriction to the
Sylow 3-subgroup is injective, but f itself is not. The kernel is a 2-group,
not a 3-group, so the cited injection theorem cannot be applied with p=3.
For p=2 the Sylow subgroup is {0,3}. Its two elements both map to zero.
This restriction already witnesses failure of injectivity, even though
the kernel is now a p-group.

## 2. Odd degree is not odd order

The symmetric group S₃ acts transitively on three symbols and has order
six. A proof that uses odd order must bound the stabilizer as well:
|G| = |Ω| × |Gₓ| for a transitive finite action. Here |Gₓ| = 2.
Feit–Thompson is inapplicable despite the odd set size.

## 3. Normalizer extension as a distinct lemma

To lift an odd Hall subgroup H from a normal subgroup N of G with an odd
quotient, a useful candidate is the normalizer covering condition
`N N_G(H) = G`. Establish it, for example from conjugacy of the relevant
Hall subgroups inside N. The quotient of N_G(H) by H has a normal subgroup
N_N(H)/H of power-of-two order; its odd-index quotient can be handled by
an appropriate complement theorem. Prove each order equation and the
pullback before claiming an odd Hall subgroup of G.
This is an explicit assembly route, not a proof that all Hall subgroups
always exist or are conjugate.
