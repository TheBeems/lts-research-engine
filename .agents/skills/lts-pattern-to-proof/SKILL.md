---
name: lts-pattern-to-proof
description: Turn a repeated pattern or finite computation in mathematical research into one precise claim to prove or refute. Use when examples look promising but the general theorem or LTS subproblem remains open.
---

# From pattern to proof

Before extrapolating a finite fit, use the
[degree and coverage tests](../lts-mathematical-research/references/generalization.md).

1. Pin the exact target, statement version and quantifiers. List every restriction in the evidence that is not a target hypothesis. If an example fails a target hypothesis, keep any value it has as a separate example; do not count it as evidence for the target.
2. Separate the claims: observed examples, independently established facts, and what would require a proof. Mark shortcuts, unchecked computations and missing cases. Do not upgrade an observation because the sample got larger.
3. Find the step in the current construction that breaks when an extra restriction is dropped. Search the LTS Wiki and exact upstream files first if relevant. Keep all private notes and paraphrases out of public searches.
4. Write **one** candidate bridge lemma with explicit hypotheses, conclusion and size of the remaining gap. Prefer the smallest claim that would remove a real restriction or rule out a genuinely new class. Give one exact proof attempt or a bounded counterexample test and a stop condition. If no bridge is justified, say so and identify the weakest missing premise.

Return: **Target | Exact evidence | Extra restriction | Candidate lemma | What it would unlock | Next test and stop condition**.

Example: having routes for several vertex-transitive graphs only establishes those cases. A useful bridge would show that a prescribed sharp family lifts through a specific kind of cover and state exactly which covers it handles. Check that graph hypotheses survive projection before treating the quotient as a solved base case.

Keep private work in the private project and distinguish a private candidate from an official Lean verdict. This skill does not authorize publishing or running local Lean; the separate explicit opt-in CLI grant is required.
