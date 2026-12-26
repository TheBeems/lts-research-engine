# Choose an operator by the term to remove

## Known dynamics

For state x, output h(x) and x' = f(x), set h₀ = h and
hⱼ₊₁ = ∇hⱼ · f. Include explicit time dependence by adding ∂hⱼ/∂t.
A constant unknown parameter has derivative zero. Compare states with
equal h₀ through hₖ. A target must be constant on each allowed fiber to
be recoverable. For a rational decoder, also exhibit and verify the formula.

For rational or algebraic constraints, clear denominators while retaining
their nonzero conditions. Try substitution or a linear combination before
a resultant or Gröbner basis. Test projected roots in the original equations.

## Finite exponential sums and shifts

With D = d/dt, (D − λ) kills exp(λt). For distinct known rates λᵢ,
apply the product of (D − λⱼ) over j ≠ i to isolate the ith term.
Its multiplier is the product of (λᵢ − λⱼ). This recovers the term,
including its coefficient. Repeated rates combine. A polynomial prefactor
of degree m needs m+1 applications to annihilate it in characteristic zero.

For sequences use the forward shift E instead, with (Ea)ₙ = aₙ₊₁.
Then (E − r) kills rⁿ. Check the required samples and starting index.

## Products and phase

Use y'/y only where y is nonzero. For y = exp(P(S(z))) with holomorphic
S and polynomial P, a differentiable local phase θ gives
P'(S) = (θ_y + i θ_x)/S' where z = x + iy and S' ≠ 0, by Cauchy–Riemann.
For deg P ≤ d, d ≥ 1, interpolate P' from d distinct S-values with
exact phase gradients and known S and S'. Integration leaves a complex
constant undetermined by gradients. One known P-value fixes it. A wrapped
phase sample supplies neither a gradient nor a unique logarithm.

## Generating functions

For an ordinary formal series A over a characteristic-zero field and
P(x,A) = 0, use P_x + P_Y A' = 0. Eliminate powers of A using the
original equation. Prefer multiplication to division by a nonunit.
In [xⁿ] xʲ A', the contribution is (n−j+1)aₙ₋ⱼ₊₁ for n ≥ j,
and zero otherwise. Retain polynomial forcing terms, low indices and
all side variables. Check whether the recurrence closes on the requested
sequence. Prove any passage from a recurrence back to a chosen solution
using the required initial data and uniqueness.
