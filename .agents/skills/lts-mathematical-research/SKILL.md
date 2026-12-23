---
name: lts-mathematical-research
description: Compare two mechanisms. Predict a discriminating observation and stop on its falsifier.
---

# Test one mechanism

Before investing in a full proof, state how one argument could cover the original domain. If cases are necessary, give the condition and its exact negation under the hypotheses. Check endpoints and exceptions. For each side record the obligation, method and cheapest falsifier. Show how the results imply the target. Repeat for nested splits, after failure and on resumption.

For example, to prove n² ≥ n for integers, split at n ≥ 1. Both factors of n(n−1) are then nonnegative. Otherwise integrality gives n ≤ 0 and both factors are nonpositive. Either sign argument gives the required product bound. Testing n = 1/2 exposes why the second argument fails over the reals.

Test the least understood gap first. Use a special family to diagnose a general step or to meet an explicitly narrower goal. A single legal counterexample can disprove the target.

1. Write the target with its quantifiers, definitions, fixed assumptions and remaining obligation. Identify where a solution would first be used.
2. Compare two genuinely different mechanisms. Predict one observable difference on a boundary case. State the cheapest falsifier, budget and stop condition before testing.
3. Check that case against the definitions. Separate a failed helper from a counterexample to the target. For a finite observation, use $lts-pattern-to-proof before generalizing.
4. Record the evidence, surviving statement and next test. On a substantial failure use $lts-dead-end-handoff. Seek independent review before making a decisive claim.
