# 0019 — Verify private round merges

**Date** — 2026-12-22

**Status** — Proposed

**Related** — Sprint 11P, [shared history](0004-shared-history.md)

## Context

PR-only archiving leaves new rounds outside the shared history. Several PRs opened on the same index can have overlapping edits.

## Decision

Require a separate project opt-in, a matching archive at close and the existing private launch authority. Pin the private repository, topic, base and head. Compare the entire topic tree, including file modes, with the expected checkpoint, report and index edit. Request a head-pinned squash. Check the single parent and tree, re-read both archive branches and verify the stored bytes, index and lookup. Keep the local session closed on remote failure.

Explicit index refresh can cross a chain of locally verified round squashes. It records the old and new topic commits before advancing the ref without force. Other changes stop automation.

## Alternatives

A direct push would lose PR history. A workflow would consume hosted resources and would lack the local session evidence.

## Consequences

Verification adds synchronous GitHub reads. A concurrent base change can still race the final request. The engine checks the actual parent afterwards and withholds verification on mismatch. A failed sync leaves the proposal available for reconciliation. No public or contribution branch gains authority.

## Verification and rollback

Synthetic tests cover changed files and modes, target drift, response loss, cache failure and index refresh. Disable automatic merges with `archive auto-merge off` before reverting to an older interpreter. Existing verified records and receipts remain intact.
