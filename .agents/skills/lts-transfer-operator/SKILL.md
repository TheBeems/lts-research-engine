---
name: lts-transfer-operator
description: Derive exact weighted path, inverse-tree, growth or decay bounds from nonnegative transition kernels and spectral comparisons, with rational subeigenvector certificates and a proved bridge to actual witnesses.
---

# Transfer operators and spectral bounds

Use when a repeated genuine transition, inverse fiber, weighted walk or
branching process is the source of the missing inequality. A fitted
recurrence, arbitrary residue graph, matrix rank, or numerical eigenvalue
without a transition interpretation is not yet such an operator. Use the
[graded operator method](../lts-graded-operator-method/SKILL.md) instead
when the obligation is an adjoint, commutator or rank between grades.

## Freeze the actual operator

- Specify the original state/witness space, allowed labels and guards,
  orientation, start/target, clock, stopping rule, and admissible domain.
  Define the nonnegative edge weights and what multiplying them along
  a path means. Distinguish paths, distinct endpoints, probability, physical
  weight and weighted occurrences; prove any multiplicity change.
- With row-source convention define `(Kf)(x)=sum_{x -> y} w(x,y) f(y)`.
  Include parallel labelled edges with their actual weights. Prove the
  powers count the stated actual legal words with the exact boundary
  convention (e.g. never continuing after a first hit). Finite truncation
  loses exits or incoming mass unless the accounted inequality justifies it.
- If using a summary or quotient Q, independently reconstruct actual rows.
  Exact lumping requires the aggregate weights into every destination
  class to be constant on each source fiber. For an upper comparison it
  suffices to dominate each actual row after aggregation; for a lower
  comparison require a guaranteed lower row on every actual state in
  scope. Preserve the same summary through the required next steps.
  A quotient edge or cycle is not automatically an actual lift. See
  [witness preservation](../lts-witness-preservation/SKILL.md) for the
  precise direction and residual.

## Seek an exact comparison certificate

For a finite nonnegative matrix A with row-source convention, freeze
the ordered rows before searching. Try a strictly positive rational
vector h and rational q ≥ 0. A numerical eigenvector, LP candidate or
fitted estimate is only a search hint; do not round it into a proof.
Recheck each exact inequality and the sign of h and all row weights.
For Ah ≤ qh (an upper subeigenvector comparison), positivity
gives A^k h ≤ q^k h by induction. If m ≤ h ≤ M with m>0, then

    (A^k 1)_i ≤ (h_i/m) q^k.

For Ah ≥ qh (a lower comparison) use A^k 1 ≥ q^k h/M.
Use the needed inequality direction precisely; upper and lower
certificates are not interchangeable. The finite spectral radius lies
≤q or ≥q respectively, but induction is often cheaper than importing
a spectral theorem. For nonnegative infinite kernels prove existence
of the row sums and the needed order-preserving iteration; a claim
about an infinite-dimensional spectral radius additionally needs the
actual operator space, domain and boundedness. For signed or complex
kernels prove a nonnegative domination or cancellation estimate
before invoking these comparisons.

Clear denominators with verified positive factors and check every row
in exact arithmetic; record the frozen state order, matrix/row rule,
h, q, strict margins where needed and boundary coverage. If applicable
use [certificate design](../lts-certificate-design/SKILL.md) for a
reusable finite Lean row replay, and the actual theorem bridge in a
separate proof. A finite parameter cutoff or infinite tail requires
its own proof; a larger sample or a floating-point spectral radius
cannot supply it.

## Prove the return to the original theorem

State what the comparison actually bounds and why that implies the
named target. In particular:

- q < 1 implies decay of the specified **weighted** mass, not absence
  of arbitrarily long actual paths. For path exclusion, one sufficient
  bridge is a uniform positive lower bound on every surviving word's
  contribution that eventually exceeds the certified total bound.
  Example: unweighted counts are integers, so a total <1 excludes
  surviving words; if the smallest per-step weight is ε>0, a geometric
  upper rate q<ε gives a similar finite cutoff. Check every relevant
  actual initial state and terminal condition.
- Exact substochastic survival tending to zero may prove almost-sure
  absorption when all lost mass is the target event. It does not prove
  deterministic termination of every legal trajectory.
- A lower rate q≥1 on a genuine fixed-weight operator can contradict
  a separately proved all-clock summability resource if the same
  actual states, clock, rank, physical exponent and witness multiplicity
  occur on both sides. Prove disjointness or otherwise charge overlaps.
  Unweighted growth cannot contradict differently weighted summability.

Attempt the cheapest decisive countercheck: a missing actual transition,
a merged class with incompatible successive lifts, a boundary term, a
surviving path whose weight tends to zero, or an unbounded comparison
vector. Stop or repair the specific step if the bridge fails; retain a
valid weighted bound separately from the unresolved theorem. See
[exact examples, negative fixtures and Collatz proposal](references/examples.md).

Return the typed state/transition operator and orientation, exact row
certificate and its scope, iteration/bound, actual witness or probability
interpretation, proved return implication or first missing bridge, and
the cheapest independent check. This is optional mathematical guidance,
not a new submission gate or an external theorem import. See
[method scope](references/source.md).
