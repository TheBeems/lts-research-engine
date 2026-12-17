# 0004 — Synchronize compact records with a private GitHub archive

**Date** — 2026-12-17

**Status** — Accepted

**Related** — [Sprint 10E.5e](../sprint-10e5e.md)

## Context

Separate pilot projects could not see each other's research history. Older research already has two archive branches. Local recovery and independent review must keep working offline.

## Decision

Bind a private repository explicitly per workspace. Use small immutable Git records, a disposable SQLite search cache and a durable queue committed with session closure. Keep raw research, live databases and traces local. Respect profile permissions independently. Publish reviewed contributions only through separate private PRs. Verify the private merge before handing the artifact to an authorized operator.

## Alternatives

Sharing live SQLite files complicates transactions and conflict recovery. A full checkout per round fetches needless artifacts. Querying the archive for every tool call adds latency and requires continual connectivity.

## Consequences

The archive stores selected evidence. Its summaries can become stale, are untrusted and do not replace exact verification. Optional private round PRs require a trusted project, operator opt-in, network access and review. Public submission remains external.

## Verification and rollback

See [measurements and recovery](../sprint-10e5e.md#validation-and-rollback). Disconnecting leaves local evidence and private branch history intact.
