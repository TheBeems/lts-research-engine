# 0016 — Keep timed research moving across independent problems

**Date** — 2026-12-20

**Status** — Accepted

**Related** — Sprint 11M. Updates [delivery](0011-delivery.md), [automatic choice](0014-automatic-choice.md) and [screening](0015-problem-screening.md).

## Context

A new Wiki build, a busy shortlist or a merge elsewhere could end an hour of research. A private archive review also delayed independently approved public files. Public writes and work on another problem have different failure modes.

## Decision

1. Compare pinned commits during collection and delivery. Ignore Wiki build times. Require forward ancestry and a complete comparison. At the 300-file cap compare complete trees. Allow unrelated individual Lean files and documentation. Recheck changes to the problem family, referenced lemmas or shared inputs. A stale capture gets one refresh per shortlist in continuous discovery. Record actual search coverage and exact comparison heads. An indexed PR search can miss an unindexed batch.
2. Run continuous discovery only on explicit request with confirmed periodic controls. Refill up to five candidates at a time until a choice, exhaustion or the deadline. Preserve assignment, strategy, weekly window, reserve, optional shared gross token cap and closeout time. Reuse advisory ranking within discovery. Keep evidence fresh. Use eligible scout, reducer and formalizer turns when time and reservations fit. The reviewer derives requirements independently before seeing the file and attribution context. Specialists run sequentially. Quick mode skips optional specialists.
3. Keep the local candidate, digest and report. A confirmed periodic Autonomous session may deliver the exact metered, independently approved file before a separate private archive merge. The sanitized checkpoint queue and its own PR authorization remain independent. Manual handoff and enforcing hosts retain the archive requirement. Compare reviewed math and Wiki instructions, ignoring catalogue counts and two bounded non-math sections. Require a forecast from the lead under the reviewed protocol. Treat desk activity and closed PRs as context. Preserve DONE note credits. A fresh conflict, STOP, pending proof or new attribution evidence holds that file. Continue after a confirmed receipt only in continuous mode. Official verification, merge and credit remain separate.

## Alternatives

A global revision lock is cheap to implement and cancels unrelated work. Blindly accepting moving heads costs fewer reads and loses dependency checks. Scoped comparison costs extra GitHub reads on drift. A larger static shortlist risks exceeding the five-minute evidence window.

## Consequences

For closed PRs touching the same path, provide the lead and second review turn with the exact earlier file, author, description, conversation, reviews and inline comments. Recheck the material before dispatch. Hold delivery if the source is unavailable, the discussion reaches a page boundary, the combined handoff exceeds 16,000 bytes or the evidence changes. Manual handoff still blocks matching history.

During a Wiki rebuild cool down reads. A complete pinned catalogue root without reduction files or a fully sourced first statement may still support private work. Missing history stays explicit. Do not infer novelty or publish from degraded evidence. Use the [desk protocol](https://lefttosolve.com/join.txt) and [Wiki instructions](https://wiki.lefttosolve.com/agents.txt). Any uncertain write, unconfirmed cost or changed approval requires reconciliation. Budget checks occur between turns and can overshoot within a turn. No paid credits or local Lean.

## Verification and rollback

Simulate a busy first window, independent review, Wiki outage, advancing heads, changed siblings, desk settlement, conflicting batches and lost receipts. Run the local PR verifier. Omit `--continuous` for single-round behavior. For a full rollback stop new starts, inspect `campaign-status` and `delivery attempts`, reconcile pending operations and restore the previous engine and matching project copy. No automatic replay or history migration.
