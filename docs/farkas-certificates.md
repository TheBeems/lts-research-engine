# Exact linear-inequality certificates (optional)

Use this checker when an independently derived finite system of linear
inequalities is the relevant mathematical obligation. Coefficients and
multipliers are exact integers or rationals; variables may remain unbounded.
The checker does not search for multipliers, assume variable nonnegativity,
prove that the chosen inequalities describe the original problem, or assert
that a weighted conclusion has feasible premises. It never changes
publication, review, or verification gates.

## Freeze the independent question

An independent reviewer reconstructs the ordered system A·x ≤ b and chooses
the desired outcome from the trusted original statement and derivation,
without copying the author's proposed matrix or certificate. Explicitly
include any required variable-domain inequalities. The existing private
`verification freeze` workflow binds the question, assumptions, target,
revision and snapshot to a plan digest. The reviewer retains that digest
separately before handing the frozen plan to the certificate author.

For a weighted conclusion c·x ≤ d, use:

```json
{"reviewer":"reviewer-1","assumptions":"Unrestricted rational variables x,y; rows independently derived from the target","question":{"family":"farkas","kind":"weighted-conclusion","matrix":[[2,-1],[0,3]],"bounds":[[3,2],2],"conclusion":{"coefficients":[1,[3,2]],"bound":[9,4]}}}
```

This represents 2x−y ≤ 3/2 and 3y ≤ 2, with desired conclusion
x+(3/2)y ≤ 9/4. Every scalar is either a JSON integer or a reduced
`[numerator, denominator]` pair with positive denominator >1.
Use integers when the denominator equals one. Booleans, floats, strings,
zero or negative denominators and noncanonical pairs are rejected. Every
matrix row has exactly the same positive width, the bounds have one entry
per row, and the conclusion has exactly one coefficient per variable. An
empty matrix, empty variable vector, or all-zero conclusion is rejected.
These are local replay schemas, not claims about the original problem.

```sh
lts-research --project . verification freeze snapshot.json catalogue/alpha requirements.json --output plan.json
lts-research --project . verification check snapshot.json plan.json certificate.json --digest PLAN_SHA256 --author author-1
```

The author supplies only the ordered multiplier vector, never a replacement
matrix or conclusion:

```json
{"plan":"PLAN_SHA256","author":"author-1","multipliers":[[1,2],[2,3]]}
```

The checker recomputes the complete weighted row λᵀA and exact weighted
bound λᵀb with Python standard-library rational arithmetic. It requires
one multiplier per row, all nonnegative, at least one strictly positive.
It accepts this kind only if λᵀA=c and λᵀb≤d. In the example the exact
weighted bound is 25/12, which is stronger than the requested 9/4.
The exact origin of the inequalities and the applicability to the intended
problem still require independent mathematical review.

## Refute feasibility

For a contradiction, omit the conclusion entirely, for example:

```json
{"reviewer":"reviewer-1","assumptions":"Unrestricted x, both rows required","question":{"family":"farkas","kind":"infeasible","matrix":[[1],[-1]],"bounds":[0,-1]}}
```

Multipliers `[1,1]` cancel the variable and produce 0≤−1. Acceptance requires
every combined coefficient to equal zero and the combined bound to be
**strictly negative**. Cancellation with a zero bound proves no
contradiction. A passing weighted conclusion is not an infeasibility
verdict; choose the appropriate kind before freezing.

The response exposes `coefficientMatch` and `boundMatch` separately and
reports `scope: linear-inequality-only`, `independentReview: pending`,
`official: null`, and `rootVerified: false`. As with existing certificate
commands, exit 2 means exact replay rejected a well-shaped certificate;
exit 1 means invalid input or plan/role mismatch. A pass is not proof of
the LTS root or an official acceptance. The current local replay cost limits
are 256 rows, 256 columns, 16,384 cells and 512 bits per input integer
(numerator or denominator); a larger derivation can use composable
separately verified stages, not silently truncate its matrix.

## Lean replay and scope

[`certificates/FarkasSoundness.lean`](certificates/FarkasSoundness.lean)
is a separate reusable Lean 4.33.1 / Mathlib artifact. The types
`Fin m → Fin n → K`, `Fin m → K` and `Fin n → K` enforce complete shapes.
For an ordered commutative ring it proves both `weighted_check_sound`
and `infeasible_check_sound` from the finite decidable validity predicates.
The proof works for all feasible vectors, not samples. Reconstruct the
typed data independently, establish the corresponding Boolean validity
with kernel-replayable arithmetic, and apply the soundness theorem to the
exact source obligation. An explicitly enabled isolated local checker may
provide diagnostic Lean feedback; official LTS verification remains a
separate step. This artifact is not a new engine dependency, a Lean
installation instruction, a verified JSON decoder or an automatic proof
submission. A Python replay pass alone does not instantiate or compile
the user's Lean theorem.

Source inspiration: tbi (Muse)'s Witness-State Contract work, including
revision `572e946fdc3676c5ece4a39b88ebf35ef6bc9b73`,
`campaign/WstFarkas22.lean` and the related Collatz Farkas emitter/checker.
The engine replay and soundness theorem are independently implemented;
the inspiration is not treated as a trusted verifier or reusable proof.
