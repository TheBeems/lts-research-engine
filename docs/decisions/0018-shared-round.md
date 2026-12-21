# 0018 — Share periodic work limits

**Date** — 2026-12-21

**Status** — Proposed

**Related** — Sprint 11O, [timed research](0016-timed-research.md), [interruption recovery](0017-verdict-followup.md)

## Context

A specialist could exhaust its fixed reservation despite ample weekly allowance. Late discovery could also leave a newly launched worker just seconds to finish. A replacement campaign had no knowledge of the previous selection, and an incomplete screening note could trigger a two-turn publication review.

## Decision

New periodic Codex sessions share one work deadline and optional gross token budget. Meter every turn. Debit cached input once, use the current thread's cumulative counter plus remaining shared capacity for the host check and recheck the shared balance in the ledger. Keep existing project ceilings, the weekly reserve, paid-credit prohibition, task identity, slot limits, independent approval and cancellation. Unknown usage still requires reconciliation. Existing ledgers and explicit enforcing hosts retain their original reservation rules.

Reserve the last tenth of the round for closeout. Admit an optional specialist with at least 90 seconds for the assignment, 60 for the lead and 120 for review. Review itself requires at least 120 seconds. These estimates control admission only. Measured startup costs inform feasibility when an aggregate cap exists. Never allocate a fixed portion to a periodic worker.

Use the private session ledger to exclude the last 24 hours of closed periodic discoveries from continuous selection. This includes interrupted sessions after reconciliation. Exact assignments bypass this filter. Save incomplete notes privately and keep review pending. Check the existing proof skeleton or statement comparison before starting publication review. A static match cannot approve delivery.

## Alternatives

Increasing fixed individual allowances leaves the same failure mode for larger prompts. Permanent exclusions can hide new evidence. A daily window bounds that trade-off and permits explicit earlier retries.

## Consequences

A long turn can consume most of the remaining time or cross the weekly reserve between checks. Some windows will have fewer eligible targets or end without review. Report the actual roles used and any missing final counters.

## Verification and rollback

Exercise large second turns, gross caps, restart after interruption, the exclusion boundary, late launches, incomplete notes and reviewed submissions with synthetic transports. No hosted workflows are needed. After closing active work, restore the previous project with its matching interpreter. Reconcile work created after that backup before starting another round.
