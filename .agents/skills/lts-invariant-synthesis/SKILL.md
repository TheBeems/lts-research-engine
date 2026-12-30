---
name: lts-invariant-synthesis
description: Synthesize an exact invariant, ranking potential or weighted conservation inequality from genuine transitions by rational search and independent proof replay. Use when a structural descent, obstruction, or global resource is missing; a fit on sample or quotient rows alone is not a proof.
---

# Invariant synthesis

Use when a repeated operation, inverse tree or state transition suggests a
conserved quantity, monotone potential, or quantitative resource. The goal is
an invariant that has a proved **consumer** in the original theorem. Do not
invent a statistic merely because it can be optimized.

## 1. Freeze the genuine transition system and target

- Pin the original statement, admissible state type, initial/terminal sets,
  transitions (including their guards), orientation and the exact implication
  the candidate invariant must establish. For a branch or weighted row,
  specify actual children, multiplicities, weights, boundary terms and
  whether its inequality concerns each edge or the whole row.
- For a quotient, finite chart, truncated branch set or compressed word,
  prove the direction of transition/witness transport that the desired
  implication needs. A genuine transition may be absent, or a modeled one
  may not lift. Keep original endpoint, clock, admissibility and any shared
  witness requirements. Use [witness preservation](../lts-witness-preservation/SKILL.md)
  rather than treating a common observation as state identity.
- Separate a universal requirement from an available-choice requirement.
  Every legal successor must satisfy an all-path ranking argument; a
  descending choice requires proof of at least one legal chosen successor
  at EACH relevant state and a return argument. A lower bound on one
  favorable edge is not a universal row bound. Record the exact boundary
  or residual family and its first missing implication.

## 2. Discover a candidate on exact rows

Choose a small family of candidate functions with meaning on admissible
states, e.g. counts, exponent sums, valuation or boundary terms,
`V(x) = sum_j theta_j phi_j(x)`. Start with the feature family that
addresses the first missing comparison; only add features when they distinguish
a concrete failure.

State inequalities with their direction fixed. For example, an invariant
requires `V(y) - V(x) = 0`; a descending potential may require
`V(x) - V(y) >= eta > 0`. On a weighted successor row the analogous expression
is `sum_y a(x,y) V(y) - V(x)`, with its own justified consumer. Freeze the
current ordered exact rows and domain BEFORE solving for coefficients.
For finite systems with rational data, substitute the features and solve
linear equalities/inequalities. A small exact elimination, rational candidate
search or existing solver suffices; no new solver dependency is required.
A floating-point solve is only a candidate generator.

Impose the nontriviality, sign or normalizations actually required by the
consumer. The zero potential is not a strict descent certificate. A positive
homogeneous margin may be scaled to one only when the constraints permit
that scaling. Do not round a fitted coefficient or margin into a proof.

If the finite system is infeasible, use an exact dual certificate if useful;
see [certificate design](../lts-certificate-design/SKILL.md) for frozen rows
and Farkas replay. Infeasibility excludes that coefficient family on those
rows, not the original theorem. Preserve one decisive counterexample or
exact infeasibility witness rather than repeatedly enlarging the same fit.

## 3. Replay and prove the consumer separately

1. Reconstruct the exact rational coefficients and independently replay the
   frozen constraints. Check strict margins and nonzero denominators exactly.
   If using a generator, keep it separate from the validity proof.
2. Prove why the frozen rows cover EVERY legal transition needed. For an
   infinite parameter family prove the symbolic inequality, an exhaustive
   split, or a genuine cutoff/tail bound before invoking finite replay.
   Verify terminal rows and boundary corrections separately. If a new row
   refutes the candidate, preserve that row and revise or stop. Increasing
   a numerical sample is not this coverage proof.
3. State why the invariant supplies the original target. A strict decrease
   in the reals is not necessarily well-founded; prove an integer/ordinal
   ranking, a uniform positive decrement and lower bound, or another
   valid termination argument. Conservation or a weighted row bound alone
   is not escape exclusion; prove the required hitting, accumulation,
   summability, compactness or obstruction step. A row inequality for a
   subset or an averaged model says nothing about omitted witnesses without
   a separate bridge.
4. Use [graded operators](../lts-graded-operator-method/SKILL.md) when an
   actual adjoint/commutator rather than coefficient fitting supplies the
   invariant. For exact finite certificates use
   [certificate design](../lts-certificate-design/SKILL.md), and for several
   complementary implications use
   [root-first composition](../lts-mathematical-research/references/root-composition.md).
   Do not assume the conclusion as a new potential hypothesis.

See [worked synthesis and failure tests](references/examples.md) for concrete
rational rows, genuinely compressed Collatz transitions, and an unbounded-tail
counterexample. See [references and scope](references/source.md) for
methodological context.

Return: **Target and consumer | Actual states/rows and coverage |
Candidate family and coefficient values | Exact replay/independent check |
Boundary and return proof | Remaining gap or refuted template**.
Use existing notes and proof checks; this is optional research guidance,
not a new schema, mandatory gate, dependency, permission to run Lean, or
publication instruction.
