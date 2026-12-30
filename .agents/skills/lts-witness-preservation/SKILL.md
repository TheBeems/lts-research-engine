---
name: lts-witness-preservation
description: Check witness recovery, shared witnesses and multiplicity in counting arguments. Test what a reduction, quotient, finite cutoff or compressed state retains for the next step.
---

# Audit a reduction

Pin the target and its revision, admissible inputs, map `f` and first step
that consumes the reduced data. Include any side information still available
at that step. Name the exact obligation and what the map discards.

Choose the cheapest decisive test for that obligation.

## Check behavior, not just the current observation

For a traversal, record a typed witness space, the observation vector,
allowed transformations and their guards. Distinguish exact object identity
(including derivation, type and scope) from equivalence for a named consumer.
Equal values, equal hashes for a serialized representation, and equal
current observations are different notions. Distinguish empty, undefined,
cancellation and kernel membership when their difference affects the proof.

For deterministic steps, equal summaries must agree on enabled labels and
relevant outputs, and their successors must again have equal summaries
whenever the label is allowed. For nondeterministic steps check the
direction(s) of simulation actually needed, including witness transport.
Find two admissible equal-summary states, replay the same next label
and check the first mismatch in guards, outputs or successor classes.
If only existence of a descent/witness matters, prove the weaker one-way
condition rather than demanding equality of every trace.

An observation vector with finitely many Boolean checks has at most 2^m
outcomes. A finite list of unbounded integer/rational observations need
not have finite range; finite support alone is not a bound. Prove the range
or the realized partition and the transition law separately. Never infer
finiteness, termination, or global stabilization from a finite replay.

A lossy map is a reduction, not an identification. Specify the discarded
information and prove the return implication or record the missing bridge.
An undefined action, guard, or output is a missing specification, not a
passed check. A terminal certificate may be reused only under the
proved equivalence/simulation for the relevant terminal condition.

- **Decide a property P from f alone.** Seek admissible x and y with
  `f(x) = f(y)` and different truth values of P. To justify the reduction,
  prove P is constant on every such class. Check a proposed decision rule
  separately against P. Full reconstruction of x is usually unnecessary.
- **Use a one-way implication.** For `Q(f(x)) → P(x)`, seek Q true and P
  false. For a necessary condition reverse the arrow and the test.
  A mixed class can be harmless if the implication never uses it.
- **Recover a witness.** State what the decoder receives and what it must
  return. For a shared output, check that one witness works for every
  input in each class. Separate witnesses per input can fail this test.
  For a finite cutoff identify the argument covering every omitted case.

## Count distinct witnesses

For `witness-multiplicity` or `shared-witness`, write the finite set of
occurrences C and the legal assignment f from C to witnesses. First derive
the threshold the proof needs. If each witness serves at most m occurrences
for an integer m ≥ 1, then |f(C)| ≥ ⌈|C|/m⌉. Substitute this into the target.
Check that the bound holds uniformly over the required parameters.

Try to realize m+1 different occurrences with the same witness under the
original constraints. Two disjoint paths can still cite the same external
edge. An oversized fiber refutes the proposed bound for that assignment. If the
assignment is free, try a different legal choice or prove that every choice
fails. For a single existence claim, one valid return may already suffice.

## Joint observations

For `joint-observation`, `distinguishing-witness`, `temporal-observability`
or `witness-descent`, open
[joint and temporal observations](references/joint-observation.md).
Refine actual fibers only as far as the named consumer needs; prove
sufficiency and justify minimality by omission tests if claimed. Preserve
enabled words and guards. The dimension n−rank(M) applies to the kernel of
an actual finite-dimensional linear map over one field; affine reductions
require the actual direction space, and nonlinear or restricted states
require fiber/witness tests. No whole-state reconstruction follows just
from two observations or sampled agreement.

## Explicit return, section and residual

When a proof travels to another witness space, write down the forward map
I, return P, and legal source and destination types. Verify the exact
identity P(I(x))=x, or state the residual P(I(x))−x in the justified
equivalence or boundary subgroup. A section of a quotient only proves
I(P(y))=y; it need not preserve the original witness. Check that P sends
the **actual successful witness** back to a legal witness of the original
target, with its endpoints, guards, pins and side information intact.

If the return is only modulo a residual B, prove the original conclusion is
invariant modulo B or provide an independent method to eliminate/realize
that correction. A rank or norm bound on a model, restriction to a dense
open domain, and loss of boundary data do not supply that proof. Isolate
the first remaining obstruction, state the exact domain of the implication,
and do not silently replace the root claim by the model claim. Use the
[return and boundary examples](references/return.md) and the
[coset witness skill](../lts-coset-witness-lifting/SKILL.md) for genuine
finite coverings or pinned matchings. Use the optional existing contract
to record the obligation; no schema change or mandatory gate is needed.

Verify hypotheses, equal summaries and the decisive mismatch from the
original inputs. Stop on a decisive result or the agreed search limit.
Examples establish only the cases checked. Record missing evidence as open.

Give one verdict for the **specific step**.

- **PRESERVED** — justify the exact obligation over its full domain.
- **REFUTED** — exhibit an admissible failure. Reject only this step.
- **REPAIRABLE** — isolate a specific missing bridge or split and its
  remaining proof obligation. Keep the route conditional.
- **UNRESOLVED** — give the smallest discriminating test still needed.

An explicit failure takes precedence over a possible repair. Try one
small extra field, case split or lemma, replay the failure and state what
still needs proof. Assess a revised step separately. Never silently narrow
the target or infer official verification from this audit.

For complex reductions preserve an optional [witness contract](references/contract.md)
in the existing private round record. Keep it small; ordinary proofs do not
need one. Use the pinned verification receipts and exact scopes, never the
contract itself as a verdict or a new submission requirement.

Return a short handoff with target, map, obligation, lost distinction,
evidence and scope, verdict and next action. See [worked examples](references/examples.md)
when choosing the test or a repair.

## Exact Collatz forward words

For an odd-only Collatz trajectory, choose `collatz-minimum-realizer` or
`collatz-ratio-margin` as a gap tag when the candidate is about exact
valuation words, a non-descent cap or a symbolic ratio. Consult
[the minimum-realizer method](references/collatz.md). Distinguish
arithmetic realizability from active continuation without an early
visit to 1. Apply the target's own stopping rule and ratio test.
Use the optional local arithmetic module
only for the stated word and bounded-depth scope. Neither a finite
partition nor a descent result alone discharges a stronger ratio target.
