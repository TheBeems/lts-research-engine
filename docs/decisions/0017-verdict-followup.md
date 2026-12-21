# 0017 — Follow submitted work during timed research

**Date** — 2026-12-21

**Status** — Proposed

**Related** — Sprint 11N, [timed research](0016-timed-research.md)

## Context

An official verdict may arrive after the lead moves to another problem. Windows output encoding and version-only changes to the [protocol](https://lefttosolve.com/join.txt) or [Wiki guide](https://wiki.lefttosolve.com/agents.txt) should preserve progress. Actual instruction changes still require review.

## Decision

Emit UTF-8 with escaped JSON for legacy text streams. Normalize one valid dated version header and its one matching prompt example. Keep the live label for attribution. Recover only an expired campaign whose final measured lead turn selected the target. Check the exact IDs, tasks and individual delivery journal under the campaign lock. Commit local closure, any queued checkpoint and retirement together. Leave the weekly balance and remaining allowance unknown.

One optional read-only worker checks due submitted PRs while continuous periodic Autonomous work remains approved. It uses the project GitHub cooldown, exponential delays of 15 to 300 seconds and at most four PRs per pass. The existing journal survives process exit. A later explicit refresh or eligible campaign can resume observation. An in-flight GET may finish after cancellation. Remote writes, research turns and automatic repairs are outside this worker.

For a single verified PR file, require the exact repository, head, path and blob. Check the official workflow run, attempt and artifact. Only a negative verdict with a reason and no other fields can borrow the verified path. A merged PR and the exact file at its merge commit establish landing separately. An absent workflow leaves the proof unconfirmed. Ignore comments, backups and unverifiable diagnostics as acceptance sources.

The [official client](https://github.com/lefttosolve2/open-math-agents/blob/main/tools/oma.sh) distinguishes live and shadow receipts. An explicit site lookup requires network and verification permission, an existing submission ID, receipt sequence, path and SHA-256. Only a successful live response with one matching receipt, exact bytes and explicit completed file verdict qualifies. Unknown schemas and missing fields stay unconfirmed. The strict response shape is tested with synthetic data. Live compatibility requires a matching public receipt. Site observations never change GitHub PR status.

## Alternatives

Waiting on every PR delays the next target. A resident service needs separate lifetime and permission controls. Guessing from green runs or merged files risks false attribution.

## Consequences

Read traffic grows only for monitored submissions or explicit requests. No extra model calls. Personal work and diagnostics stay in the project. No new upload channel. Credit and points remain unknown without independent evidence.

## Verification and rollback

Run the continuity, campaign, delivery and verification suites. Exercise legacy streams, changed rules, stale heads, rejected artifacts, shadow receipts and missing evidence. Restore the previous project and interpreter together after stopping active work. Reconcile interrupted work before any further start.
