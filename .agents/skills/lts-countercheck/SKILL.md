---
name: lts-countercheck
description: Stress-test a candidate theorem, proof, or computational certificate using targeted counterexamples and exact independent checks. Use when a claim looks close enough to trust or submit.
---

# Countercheck before building on a result

If a minimum is alleged, see
[worked handoffs](../lts-skill-selection/references/handoffs.md).

1. Freeze the exact statement and artifact revision. Separate an audit of the mathematical claim from an audit of the implementation and from any checker verdict. Compare the supporting result and the claim explicitly: same population or graph class, assumptions, quantifiers and scope?
2. Pick the most load-bearing questionable assumption. State one plausible rival explanation, rival reading or in-scope countertest, and what it predicts differently. If the test cannot distinguish the explanations, say so. Try a smallest in-scope example, boundary value, or degenerate case; verify it meets every hypothesis before calling it a counterexample. A failure outside these hypotheses is a diagnostic, not a refutation.
3. For a finite certificate, pick a bounded overlap case with an independently constructed reference (for example exhaustive enumeration against symmetry compression). Verify coverage, exact arithmetic, duplicate handling and boundary conventions as appropriate. Use a fixed time/memory budget; distinguish a timeout from a false result.
4. Label each conclusion **independently recomputed**, **same artifact rerun**, **checked by inspection**, or **untested**. State exactly which cases each label covers. Never describe an internal review or rerun as an official independent review.

Apply the [proof coverage audit](../lts-lean-review/references/coverage.md)
to each load-bearing implication. Include its four judgments in the precise
claim below. Preserve the first unsupported link even after successful reruns.

## Required review output

1. **Precise claim.** State the claim with its scope and exact artifact or version. What does the evidence establish at that scope?
2. **Weakest assumption.** Name the least supported premise on which the conclusion depends; cite where evidence for it ends.
3. **Serious alternative or countertest.** Give one in-scope alternative or a bounded test that can distinguish it, including the predicted discriminating result. Report the actual outcome and evidence level separately; do not invent a result.
4. **Evidence that would change the judgment.** Specify a concrete observation, counterexample, missing proof step or independent check and whether seeing it would strengthen or weaken the claim. End with a verdict: supported within scope, refuted by an in-scope contradiction, or unresolved. Lack of proof alone is unresolved, not refuted.

Example: if a search verifies all routes up to size n, a valid rival is failure just outside the tested range. An admissible counterexample refutes the general claim; more successes at larger finite sizes do not establish it. A proof covering every admissible size would change the verdict.

Default to static inspection and independent hand derivations. For a
read-only assignment, report an unavailable computation as untested and
give its proposed inputs and discriminating outcome. If the assignment
separately authorizes a bounded computation, use an independently derived
reference on trusted inputs. Reusing the solver's implementation is a
rerun. This skill grants no execution permission. Refer Lean diagnostics
to the lead under [Lean formalization](../lts-lean-formalization/SKILL.md).
Only official upstream LTS checkers determine acceptance. Preserve separate
review requirements and keep private work out of external search and publication.
