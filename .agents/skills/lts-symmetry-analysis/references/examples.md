# Worked decisions

## Count without duplicating fixed points

Swap the coordinates of a pair in {1,…,n}². To count labeled pairs with
a symmetric property, examine x ≤ y. Give diagonal hits weight one and
other hits weight two. Swapping is an involution and every off-diagonal
orbit has exactly two elements. **REDUCED**. Uniform weight two is
**INVALID** for equality already at n = 1.

## Split and restore

For a real function on a reflection-stable interval put
g(x) = (f(x)+f(−x))/2 and h(x) = (f(x)−f(−x))/2.
The summands are even and odd, add to f, and their intersection is zero.
To prove a linear identity L(f) = 0 it suffices to handle each subspace.
**DECOMPOSED**. For a product identity first account for the mixed terms.

## An allowed observation

For a real x, x² loses the sign. With the bit x < 0 choose the negative
square root when the bit is true and the nonnegative root otherwise.
This also handles zero. **SEPARATED**. For an even target skip the bit.

## Conservation and descent

For (a,b) ↦ (b,a−b) with integers a ≥ b > 0, common divisors are unchanged
since a = (a−b)+b. **INVARIANT**. The new pair need not be ordered.
If the next step requires ordering, sort it first and show sorting preserves
the gcd. The sum decreases by b and stays nonnegative, so iteration with
sorting reaches a zero coordinate. Without the sorting rule, (5,1)
already violates closure. For a black box with only a finite trace, the
universal descent claim is **UNRESOLVED**.
