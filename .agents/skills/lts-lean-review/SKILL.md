---
name: lts-lean-review
description: Derive requirements before inspecting the draft. Check imports, assumptions and unresolved gaps.
---

# Review a Lean candidate independently

Start from the original question, pin and restrictions in a fresh context. Derive acceptance criteria before requesting the proposal. Check the exact file digest, import boundary, declaration and dependence of the conclusion on each hypothesis.

Use the [proof coverage audit](references/coverage.md) to separate correctness,
logical coverage, formal evidence and novelty. Map the conclusion to the
actual declarations, even when a helper compiles.

Compare the argument and any finite certificate against an independent check. Report the first failing implication, smallest discrepancy and missing evidence. Return the reviewed digest and scope. Leave execution to official upstream LTS checkers and keep its verdict separate.
