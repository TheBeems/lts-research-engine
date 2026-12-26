# Proof coverage audit

Derive the exact obligations from the pinned question before seeing the
candidate. Then work backwards from the requested conclusion to the
declarations or mathematical facts that supply it. Use one short line
per indispensable implication:

    obligation | supporting declaration or source | hypotheses discharged | gap

Check quantifiers, fields, exceptional cases and directions. Expand definitions
and implicit inputs. Look for a missing converse, an unproved existence claim
or the target smuggled in as a parameter. For a reduction also identify the
open children and how they imply the parent. Report the first missing
implication, its first use and one decisive next test.

Keep four judgments separate. Give evidence or mark unknown in each.

| Question | Evidence to report |
|---|---|
| Mathematical correctness | Independent derivation, admissible contradiction or unresolved premise |
| Logical coverage | Exact target covered, narrower result with residual cases, or missing bridge |
| Formal verification | Declaration, digest, checker and result if available. Separate local diagnostics from official upstream evidence |
| Novelty | Source, version and precise improvement over known work, or unknown |

A known theorem can be a complete answer. Missing novelty evidence does
not invalidate a proof. A failed build leaves the formal attempt unverified.
A passing helper cannot certify an omitted implication. For a statement
task assess fidelity to the source independently of whether it has a proof.

Example: a checked identity M(t) = A(t)² + 1 over the reals proves positivity.
To rule out membership of a complex number j in a proposed class, still show
M has rational coefficients, M(j) = 0 and membership forces a real conjugate.
Even that conclusion does not prove a claimed decomposition of the original
geometric object. Ask which morphisms give the factors and where independence
and spanning are established. Keep the checked identity as partial progress.
