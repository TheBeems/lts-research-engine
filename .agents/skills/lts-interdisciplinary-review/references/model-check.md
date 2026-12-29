# A time step changes stability

A source model x′ = −λx with λ > 0 decays. One explicit Euler step
with h > 0 sends x to (1 − hλ)x. Match the state space, initial value,
time units and sign. The product hλ must be dimensionless.

The exact sampled trajectory multiplies by exp(−hλ). The discretized
one decays for every initial value precisely when 0 < hλ < 2.
At the endpoint 2 a nonzero state alternates. For positivity preservation
on all nonnegative inputs also require hλ ≤ 1. Decay and positivity
therefore need separate checks.

Return the source and destination revisions, parameter map, inherited
claim and unsupported remainder. Proving stability leaves approximation
error open. Keep the original review and authorization boundaries.
