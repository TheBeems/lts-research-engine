# 0014 — Automatic choice of mathematics research

**Date** — 2026-12-19

**Status** — Accepted

**Related** — [Sprint 11K](../sprints.md), [first statements](0013-first-statements.md)

## Context

The periodic controller previously required a statement assignment to consider translation. An unassigned round could miss a valuable first statement even if every candidate proof was blocked.

## Decision

For unassigned One Proof Away and Quick Wins rounds, rank both pools within approved scope. Reserve up to two of five screening slots for statement candidates and use spare proof slots for more statement checks. Share the upstream revision and one complete inventory. The advisory statement scan uses at most one third of the remaining research window for scheduling requests, capped at five minutes. Check the short-lived evidence after that scan.

Compare the best screened candidate of each kind during the existing first lead turn. Give the lead bounded public excerpts and the budget. Require a choice between the supplied routes and a private reason. Keep the translation forecast for statements. Only the chosen route receives full research, review and delivery. If only one candidate survives, use the normal screening turn and record why the other was unavailable.

## Alternatives

Alternating routes ignores the value of the current opportunities. Always trying proofs first would prevent statement research whenever a proof passed initial screening. A separate model call would add metered work.

## Consequences

Discovery may require additional public reads and a longer screening prompt. The comparison estimates feasibility. It cannot establish validity, authorize delivery or redirect a selected assignment. Exact targets, held Wiki assignments, unsupported strategies and previous proof-only approvals keep their existing behavior.

## Verification and rollback

Simulate either choice on identical evidence, unavailable pools, campaign exclusions, an invalid model choice and an individual statement PR. Use an exact target or statement-only discovery for constrained work. Revert the selection change after reconciling active sessions to restore explicit statement discovery. No new database schema or permissions.
