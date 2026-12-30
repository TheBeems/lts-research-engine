---
name: lts-mathematical-research
description: Investigate a mathematical claim, trace an argument to its first unproved input and test a route before formalization. Use for proof planning, difficult estimates, counterexamples and numerical checks.
---

# Mathematical Research

When a finite pattern suggests a universal claim, check the
[uniformity and compactness tests](references/generalization.md).

State the target with quantifiers, hypotheses, domain and conclusion.
For a partial proof name its exact declaration and owner. For an open choice start with
[research triage](../lts-research-triage/SKILL.md).

## Start with the actual problem

Confirm the pinned upstream main revision, registered LTS target and its
exact contribution path. Keep private experiments separate from the single
intended submission file. Read the current handoff, statement and required
definitions first. Preserve unrelated edits.

Check live statements and dependencies against the pinned source, including missing assumptions.

## Cover the whole claim

For open or full-proof tasks, check coverage **before** choosing a
restricted family, writing a helper or starting a long run. Repeat the
check when a method fails or the work resumes.

- Prefer one argument on the original domain. State the implication that
  would settle the claim and how the proposed step supplies it.
- If splitting, give the condition and its exact complement under the
  original hypotheses. Explain why they cover every input, including
  endpoints and exceptions. For each side state the obligation, a concrete
  method and the first test that could refute it. Show how the conclusions
  combine to prove the parent claim. Repeat for nested splits.
- If a side has no route, work on that gap or the common argument first.
  “All other cases” names a set without giving a method. Do not spend a
  full-proof effort excluding isolated families, even infinite ones.
  Test the least understood step before investing in the easier branch.
- Keep a narrow example as a diagnostic only when it tests a proposed
  general step. A counterexample to the original claim can settle it.
  A separately requested special case or reduction has its own scope.

Use the [worked case split](references/proof-review.md#check-a-case-split) and
[root-first composition](references/root-composition.md) for difficult full proofs.
Recheck the target after a branch change. Only verified branches and their
combination finish the proof.

For repeated configurations or dynamics, consider [symmetry analysis](../lts-symmetry-analysis/SKILL.md).
For a necessary condition that could exclude a family or invalidate a required
premise, consider [structural obstruction](../lts-structural-obstruction/SKILL.md).
Check the implication back to the target with the [proof coverage audit](../lts-lean-review/references/coverage.md).

## Record sources as you use them

Record author, stable identifier, version and exact theorem or page, its
use and any change. Distinguish original results from later expositions and
implementations. Before copying text,
code, figures or data, check the applicable license or permission and
retain required notices. If reuse rights are unclear, cite the source
without redistributing the material.

## Hard-theorem gate

Before a proof edit, follow the desired conclusion back to the first
unproved mathematical input. Expand definitions, hypotheses, structure
fields and instance arguments. Ask **what would this edit let the caller
prove without assuming it?**

- Write the exact missing implication and its first use. Identify which
  hypotheses the original objects actually supply.
- Prefer proving that implication, deriving one of its necessary inputs, or
  establishing a strictly stronger bound on the required range. A useful
  intermediate theorem has a named caller and leaves a smaller explicit gap.
- Test for circularity by expanding any new assumptions. If the same missing
  estimate comes back as a field, a new predicate, an imported assumption or
  an equivalent reformulation, it remains open. A final composition counts
  only when its inputs have independent proofs.
- Distinguish a new exact decomposition that exposes a route from evidence
  that the decisive inequality improved. See the
  [worked proof review](references/proof-review.md).

## Test the mathematics before coding

For a published result, read the theorem, definitions, proof dependencies
and nearby qualifications. Carry earlier case splits and reductions into
every later display. Account separately for excluded outer cases. Preserve
the strongest applicable verified bounds when comparing alternatives.

Before formalizing a new inequality, cutoff, monotonicity claim, endpoint
family, density estimate or asymptotic objective, try to break it. Use a
direct computation, exact rational comparison or independent algebraic
check appropriate to the claim. Numerical exploration needs no Lean edit.

1. Put the theorem's quantifiers beside the evaluator's domain. Include
   admissibility predicates, first legal values, transitions, equality
   cases and likely extrema. Check the direction and normalization.
2. Include every layer admitted by the actual threshold. To omit a tail from
   a sign test, prove its bound and compare it with the available margin.
   Otherwise label the calculation partial. A runtime limit has no bearing
   on theorem scope.
3. Record the command or derivation, revision, tested range and worst case
   or first counterexample. A fixed choice of a hypothetical first failure
   cannot prove a universal contradiction. Search for a rule uniform in that
   parameter. Use [finite certificates](../lts-certificate-design/SKILL.md)
   only after establishing the finite domain. For exact rational or
   stitched-row replay, nominate [compact certificates](../lts-lean-formalization/references/compact-certificates.md)
   only when it closes a named obligation.
4. If a legal input refutes a proposed lemma, preserve that witness and
   withdraw the lemma. Recheck a replacement against the original goal.
   If the test used different hypotheses, fix the test first. Keep
   experiments, cache data and search limits out of proof hypotheses.

## When the next step fails

For a normalized failing sequence, bounded finite deficit, stabilized family,
weighted determinant pivot, constructive decrement or exact choice-space
compression, consult the [GLN proof-method atlas](references/gln-proof-methods.md)
on the concrete missing implication. The methods are optional, provenance-pinned,
and require their actual hypotheses. Do not substitute a model claim for the
original theorem, or assume uniformity or a constructive algorithm from an
existential bound.

For a stalled bound use [Earlier, Together, Inside](../lts-earlier-together-inside/SKILL.md).
For constraints on shared arithmetic labels, test
[arithmetic tensor geometry](../lts-arithmetic-tensor/SKILL.md).
Name each mechanism, hardest implication, falsifier and stop condition.
Use [root-first composition](references/root-composition.md) for genuinely
independent complementary work when capacity allows; otherwise one route at a time.

Stop using an unsupported step. State the missing lemma, the evidence
available and what the caller needs. Continue authorized research from the
last valid comparison. Avoid building interfaces or convenient helper
families around an unproved source. At the requested scope move the
[proof into Lean](../lts-lean-formalization/SKILL.md) or identify the specific
formalization blocker.

Use existing project checks. Do not invent new locks, manifests or tracking
systems to handle a mathematical difficulty. Correct a stale record within
scope and return to the proof. Keep maintenance separate from progress.

When a substantive mistake changes the argument, record the trigger,
the check that would have caught it, the invalid move and its replacement
in the existing project notes. For repeated failures add a small regression
or a decisive check at the point of use. Return to the affected step.
