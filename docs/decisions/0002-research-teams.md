# 0002 — Keep research teams independent of module profiles

**Date** — 2026-12-16

**Status** — Accepted for design

**Related** — [Orchestration contract](../orchestration.md) · [Sprint plan](../sprints.md#s01)

## Context

The same agent may need different sources on different projects. A researcher may also want to compare two reasoning levels with identical permissions and budgets. The current module profiles define access roles. The proof harness defines concrete Codex workers.

## Decision

Store the team, module profile, research mode and search strategy separately. A versioned team describes a lead, optional specialists, models, effort and concurrency. The engine resolves effective grants and budgets for one task at a time. The host adapter translates the plan and verifies what the host actually applies. Begin with Solo, Balanced and Advanced templates and [static Codex examples](../../examples/codex/README.md).

## Alternatives

Embedding models in each module profile duplicates access rules and makes experiments hard to interpret. Making Codex TOML the only configuration format ties the engine to one host and leaves global budgeting, isolation and comparison unspecified. Always launching all agents spends resources before a task needs them.

## Consequences

The editor needs a preview for unsupported combinations. The engine can run without Codex, record requested and effective settings separately and compare teams without changing scientific criteria. A missing independent reviewer keeps verification pending.

## Verification and rollback

Check selection independence, inherited access, failure on unsupported settings, cancellation, accounting and reproducibility. Use the same offline tasks and equal total budgets for comparisons. If a team or adapter is unsafe, stop new dispatches and retain evidence. Let the user select Solo or restore the last validated revision. Preserve unresolved checks.
