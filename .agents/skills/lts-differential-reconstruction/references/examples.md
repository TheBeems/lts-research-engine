# Worked decisions

## Same output, different domains

Let w = exp(−z), S = 1 + 4/(1 + βw + γw²), with known constants
and nonzero denominator. To recover w, set F = 4/(S−1) − 1.
Here S−1 cannot vanish. Since w' = −w,

    F = βw + γw²
    F' = −4S'/(S−1)² = −βw − 2γw²
    2F + F' = βw.

For β ≠ 0, (2F + F')/β gives **EXACT_RECOVERY** from S and S'.
This recovers w, leaving the complex logarithm branch of z undetermined.

For β = 1 and γ = 1/2, w = 1 and −3 both give S = 13/5.
Their derivatives S' are 32/25 and 96/25. Over complex z either w
is possible. S alone has **FINITE_AMBIGUITY** by the quadratic equation.
Over real z only positive w occurs, so F is strictly increasing in w
and order zero suffices. If β = 0 and γ ≠ 0 over complex z, shifting
z by iπ negates w and preserves the whole output. All derivatives
still leave two choices.

## A spurious constant solution

In the preceding β = 1, γ = 1/2 case, set u = S−1. Eliminate w by
substituting w = 2F + F' into F = w + w²/2. Clearing powers of u gives

    u²(u² − 4u + 4S') = 2(4u − u² − 2S')².

This is **ELIMINATION_ONLY**. The constant S = 9 satisfies the equation
(both sides are 2048) but forces w = −1 throughout an interval. That
violates w' = −w. A valid pointwise decoder on genuine trajectories
does not certify every solution of the eliminated equation.

## A shift isolates a term

For aₙ = b·2ⁿ + c·5ⁿ with unknown constants over the rationals,
5aₙ − aₙ₊₁ = 3b·2ⁿ. Two consecutive samples at a known n ≥ 0 give
**EXACT_RECOVERY** of b. With one sample only, varying c can mask
any b. Merely knowing the recurrence does not supply the missing sample.

## A recurrence that answers the request

Let A = Σ aₙxⁿ in ℚ[[x]], A² = 1+x and a₀ = 1. Find a recurrence.
Differentiate to get 2AA' = 1, then multiply by A. Thus
2(1+x)A' = A. Comparing coefficients gives

    2(n+1)aₙ₊₁ = (1−2n)aₙ   for every n ≥ 0.

At n = 0 this gives a₁ = 1/2, agreeing with the linear term of A².
**ELIMINATION_ONLY** suffices for the requested recurrence. For a converse,
use a₀ and the nonzero leading factors to prove uniqueness. Dropping a₀
admits the zero series, which fails the original equation.

## Phase gradients versus phase samples

Take P(t) = at² + bt + c over ℂ and S(z) = z. The local phase gradient
of exp(P(z)) gives g = θ_y + iθ_x = 2az + b. Hence b = g(0) and
a = (g(1) − g(0))/2. For c alone the verdict is **NON_IDENTIFIABLE**
because all additive constants give the same gradients. Even exact phase
values at 0 and 1 cannot replace these gradients. Adding z(z−1) to P
preserves both values while changing the polynomial.
