---
name: lts-certificate-design
description: Bound indices and their values separately. Check every tail and reproduce the coverage.
---

# Design the certificate before the search

1. Pin the exact claim, target path, source revision and verification contract. Classify the promised output as a witness, exhaustive result, bound or diagnostic. Write the mathematical implication from the checker accepting the certificate to that claim.
2. Inventory all quantifiers and data domains, including implicit parameters, function values, boundary cases and empty cases. Give a justified bound on every enumerated dimension; a finite number of indices does not bound their values. For pruning or symmetry, prove preservation of admissibility and the property being certified, then explain why every admissible case is represented. If a domain remains unbounded, narrow the claim or first prove a reduction; do not call it exhaustive.
3. Separate search from validation. Define what untrusted certificate data a verifier reads, what it recomputes, and how it rejects missing, duplicated, out-of-range or malformed cases. Specify exact arithmetic or a rigorously justified interval with rounding bounds. Don't use the search program's own output as an independent check.
4. Budget the checker as well as the search. Estimate case count, time, memory, certificate and source size against the current official limits. Set a stop rule and record what would still be proved if interrupted. Before scaling, run a small independent reference against the optimized method, test at least one boundary case and confirm that a deliberately corrupted certificate fails. A timeout means incomplete verification, not a false claim.
5. Record **exact claim, finite-domain argument, checker implication, contract and estimates, pilot evidence, stop rule**. Distinguish planned tests, same-artifact reruns and independently recomputed checks. Hand a candidate to `lts-countercheck` before calling it ready; internal checks do not replace any required third-party review.

Example: to prove a finite graph diameter is exactly d, a pair with distance d proves a lower bound only. The verifier also needs upper-bound coverage of all pairs (or their justified symmetry representatives). A path of length d alone only shows that its pair is at distance at most d.

## Check feasibility before generating a large certificate

Define a compact row, its validity predicate and a composition lemma. Inspect a difficult row and both endpoints statically. Estimate fixed and per-row costs, proof size and coverage. Redesign if the projection is unsafe. Keep one permitted proof file. Only official upstream LTS checkers may execute Lean.
