# 0030 — Skill selection and evidence

**Date** — 2026-12-23

**Status** — Accepted

**Related** — Sprint 11AA, decisions 0024 and 0028

## Context

One primary method per participant hid supporting methods. Crediting every method with
the full cost of a turn overstates measured spending. Frequency alone cannot identify fit.

## Decision

Use `chat skills` to see all packaged choices and the supported MCP names offline.
The lead selects methods and states why they fit the current problem. On record, each role
may supply an ordered skills list of name and value pairs instead of the old skill and value.
The first method stays primary for existing instruction trials. Do not infer use from a plan.

The skills table counts every reported effect. A role with several skills has no defensible
individual cost split. Its time and tokens stay on the role. In `chat summary ROUND` and
`observer status`, skillCombinations groups exact reported sets by role or team, route,
returned kind and model verification. These descriptive groups overlap. Each carries whole
attempt costs once, including follow-ups, and uses current verdicts when available. Pending
verdicts or missing usage preclude a final acceptance rate per token. Historical single-skill
records cannot establish that no other skills were used.

In Evolve the lead may nominate optional extras, e.g.
`chat plan step step Example --skill lts-proof-progress --fit lts-pattern-to-proof`.
Use only matched eligible local samples in the same versioned context. Require five distinct
comparable roots over at least two rounds. Existing instruction tests take precedence.
Prefer an unfinished suitable test, then the least used nominated method with fewer than
three eligible lead uses in that baseline. Test a single addition on unseen roots in two
control/candidate/candidate/control blocks. No test requires extra agents, assignments or
time. To stop, omit the nomination. On a change of method omit the comparison tag.
An incomplete attempt still counts under the ordinary eligibility rules.

The local skillTests report compares independently reviewed progress per hour and per
million measured tokens. The difference is withheld until four usable observations per arm.
Changing team, permissions, route, kind, primary or installed skill content starts a new scope.
Control assignment is deterministic, problem difficulty and supporting roles can vary.
These comparisons cannot establish causality. Never promote a method automatically.

## Alternatives and recovery

Automatic rotation risks irrelevant work. Imported observations can describe history but
cannot schedule or train trials. No database migration or external service is needed.
Keep the previous project with its interpreter for rollback. Reconcile newer work first.

## Structural comparisons (Sprint 11AA follow-up)

Use the same optional method selection and versioned contexts for symmetry
and obstruction. Invariant discovery stays within symmetry analysis. Keep
the four independent [coverage judgments](../../.agents/skills/lts-lean-review/references/coverage.md)
in the existing review handoff in both arms. No new agent or approval path.

An optional lead observation records the [first supported exit](../benchmark-protocol.md#structural-methods)
and elapsed seconds when known. This avoids attributing speculative savings
to a method. Historical attempts retain unknown tracking. Local and archived
attempts share the same validation. Only eligible local samples enter trials.
No schema migration is needed. Old readers can reject newer observations or
skill names. Keep the earlier project for rollback and use a compatible reader
to reconcile newer records before resuming.
