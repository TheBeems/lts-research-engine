---
name: lts-witness-preservation
description: Test whether a reduction, quotient, finite cutoff or compressed state retains what the next proof step needs. Use before extrapolating from finite checks or to repair a failed reduction.
---

# Audit a reduction

Pin the target and its revision, admissible inputs, map `f` and first step
that consumes the reduced data. Include any side information still available
at that step. Name the exact obligation and what the map discards.

Choose the cheapest decisive test for that obligation.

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

Return a short handoff with target, map, obligation, lost distinction,
evidence and scope, verdict and next action. See [worked examples](references/examples.md)
when choosing the test or a repair.
