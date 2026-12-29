---
name: lts-lemma-transfer
description: Decide whether a verified lemma, reduction, or proof method transfers to a different Left to Solve target. Use after finding a candidate source and before importing an argument or proving a missing bridge.
---

# Transfer a verified result

Before specializing a result with an existential parameter, check the
[quantifier test](../lts-mathematical-research/references/generalization.md).

1. Pin the exact target declaration, file and revision. Pin the candidate's original declaration, revision and source link. Separate a search lead from a verified theorem: check the source and the status of the actual declaration, not just a title, badge, or successful check for another file.
2. Make a premise map. For each source hypothesis, identify the corresponding target hypothesis or prove the implication from target to source. Match quantifier order, domains, definitions, boundary cases, constants and dependencies. Then state what the source conclusion gives and what still separates it from the exact target. One false premise defeats direct transfer even when the conclusions look alike.
3. Choose one verdict:
   - **Direct:** all premises and the conclusion mapping are justified on the pinned revisions. List the exact obligations discharged.
   - **Adapt:** specify a single exact bridge statement with all assumptions and a bounded test that could break it. A plausible bridge is not a proved lemma.
   - **Do not transfer:** record the concrete mismatch or smallest admissible counterexample. If evidence is missing, say **unresolved**, not refuted.
4. Return a short handoff with **target, source, premise map, verdict, remaining gap, next test**. Preserve original attribution and the official copy/credit rules. Check that required dependencies are available where the result will be submitted. Do not treat two matching printed statements or an unrelated green check as verification.

Example: a result for loop-free simple graphs does not directly prove a statement for multigraphs. A bridge must preserve the measured property after collapsing parallel edges; otherwise test a graph with one doubled edge before adapting the proof.

Use authorized Wiki tools for discovery. Keep private work local. Only official upstream LTS evidence establishes an official verdict. A separately opted-in isolated CLI can check the exact local candidate; keep diagnostics private.
