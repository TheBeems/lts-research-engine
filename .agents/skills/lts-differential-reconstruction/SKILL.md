---
name: lts-differential-reconstruction
description: Recover hidden quantities or derive exact identities and recurrences using derivatives or shifts. Use when dynamics, phase data or a generating function can supply a missing proof step.
---

# Differential reconstruction

For local versus global recovery, see
[signs after a derivative test](references/boundary.md).

Name the missing step and what consumes it. Fix the domain, known parameters,
allowed observations and required direction of implication. Decide whether
the caller needs a value, a property, a finite list or just a relation.
Skip this method if no justified derivative or shift helps that step.

## Find the cheapest separating observation

1. Check the original data first. Try two admissible states with the same
   observations and different target values. Test sign, scaling and branch
   symmetries against **all** side information. A pair for order zero only
   rules out that order. To rule out every order, prove invariance along
   the dynamics or give two identical output trajectories.
2. Distinguish an identity on a neighborhood, a formal series, a finite
   jet (values through a given derivative order) and isolated samples.
   Never differentiate a point equality. Derivatives calculated from a
   model still need to be available to a decoder. Treat unknown parameters
   as unknowns throughout.
3. Use the cheapest [operator](references/operators.md) that separates the
   remaining cases or cancels an unwanted term. Predict what survives.
   Check that the operator preserves the target information. Increase
   order only for a specific unresolved distinction within the search limit.
4. Substitute back into the original model. For recovery prove the decoder
   returns the target for every claimed input. For equivalence also prove
   the reverse implication, including initial data and branch choice.
   Check [failure modes](references/failure-modes.md) before extending
   past zeros, poles, singular ranks or the first valid series index.

## Optional exact structure recovery

For a suspected differential law, composition or recurrence, use
`finite-jet-reconstruction`, `discrete-recurrence` or `structure-constants`.
Fix the candidate operator/degree, field and sample precision before solving
for coefficients. Solve exact rational or integer linear systems; inspect
rank, exceptional parameter values and nonunique solutions. Keep discovery
samples separate from an independently generated falsifying sample.

A fit through finitely many coefficients is evidence for a candidate only.
Promote it by substitution into the original expression and a derivative,
formal-series identity, recurrence induction or uniqueness theorem with
the required initial conditions. Denominators, poles and zero leading
coefficients require their own strata. For a discrete word, prove the
composition/transition law and return implication, not just observed terms.
An identity forced by the parametrization is consistency, not independent
confirmation or a new empirical discovery.

Record the exact recovered constants, fitted domain, independent check,
proof status and first remaining implication. See
[exact structure examples](references/structure-recovery.md).

## Report one result for the requested step

- **EXACT_RECOVERY** — the requested quantity is determined on the full domain.
- **GENERIC_RECOVERY** — prove recovery off an explicit exceptional locus
  and state what remains there. A local branch alone is insufficient.
- **FINITE_AMBIGUITY** — give a finite bound on the possible target values
  and exhibit genuine nonuniqueness. Report any generic uniqueness first.
- **NON_IDENTIFIABLE** — prove indistinguishable inputs with different
  targets for the allowed data when no tighter category above is established.
- **ELIMINATION_ONLY** — derive a relation or recurrence without claiming
  inversion. This can fully settle a requested identity. When auditing a
  valid relation that fails to close on the requested sequence, use this
  label and explain why the original goal remains open.
- **UNRESOLVED** — state the missing argument or discriminating test.
  A failed search cannot establish impossibility.

Classify a recovery question by its strongest proved recovery or ambiguity
result, even when elimination also succeeded. Report the domain, allowed
data, operator and order, exact evidence, exceptions, and what the caller
can now prove. Preserve failed converses. For a revised reduction check
[what it preserves](../lts-witness-preservation/SKILL.md) separately.
See [worked examples](references/examples.md) when the distinction matters.
