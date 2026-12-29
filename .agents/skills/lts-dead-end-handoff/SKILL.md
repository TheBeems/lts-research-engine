---
name: lts-dead-end-handoff
description: Preserve a stalled mathematical attempt and pick a genuinely different next route. Use after a failed proof, repeated no-gain computation, disproved conjecture, or resource limit, not for routine checkpoints.
---

# Record a dead end with an exit

When a failed step needs a reproducible repair, see
[worked handoffs](../lts-skill-selection/references/handoffs.md).

1. Recover the exact target, last reliable artifact and revision/hash. Say where the argument stops in one falsifiable sentence. Classify the blocker: false intermediate claim, missing lemma, incomplete coverage, formalization issue, or resource limit. Give the shortest exact witness or diagnostic available.
2. Preserve only the facts that still hold, with their hypotheses and evidence. Name the variation that should **not** be repeated without changing the failing step.
3. Choose one alternate route that removes the blocked assumption or uses a genuinely different invariant, representation, split or verifier. Explain the difference. Give a first bounded test, what would count as success and when to stop. If the best move is to park the attempt, state what new evidence would reopen it.
4. Save an authorized private Vault checkpoint with the exact artifact and latest handoff. Otherwise return a portable private handoff; do not claim it was persisted. Do not upload drafts, diagnostic logs or paraphrased private work to Loogle. This skill does not grant permission for public reports.

Return: **Target and revision | Failed step and evidence | Still valid | Don't repeat | Alternate route and first test | Stop/reopen condition**.

A larger sample using the same failed simplification is not a change of method. A different quotient, an exact witness search, or a proof isolating the previously assumed invariant can be.

For a reproducible failure, add one entry to the private failure record with a stable key, exact break, evidence, changed approach and smallest regression test. Check recurring keys in the previous round report. Reopen a failed route only if the changed assumption or experiment addresses the break. Keep private details out of shared fixtures.
