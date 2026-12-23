# 0028 — Native desk checks and measured attempts

**Date** — 2026-12-23

**Status** — Accepted

**Related** — Sprint 11Y, decisions 0024 and 0026

## Context

A proof at any ancestor can obsolete a step. Deep chains make manual inspection expensive.
Large tool outputs can push a turn outside the old two MiB tail. A caught error describes the
reviewer's contribution but leaves final approval unresolved.

## Decision

The lead uses chat screen before dispatch and submission. The offline helper derives every
proof path, binds aliases to paths and revision, and checks a single external response against
upstream main. A statement checks only its statement file. Partial evidence cannot clear work.
The lead owns the live read, source, PR and batch checks. Prior same-round hits prioritize
rechecks without granting permission or permanently excluding work. Route advice uses only
the explicitly allowed set and local request history. Fixed choices remain fixed.

A corrected review needs a reviewer attestation matching the exact saved candidate and review
notes. Model verification and normal trial eligibility still apply. The digest checks consistency,
not reviewer identity. Specialist effects stay separate. Read local session lines backwards
in bounded blocks. Optional attempt counts use the latest logged cumulative totals minus
the pre-claim baseline for every participating thread. A new session may start at zero.
Unknown readings stay unknown. No session log, identifier or account credential is exported.

## Alternatives

A larger fixed tail still loses context. A persistent session index introduces private state
and invalidation work. Sequential path reads increase round trips. Automatic rotation would
conflict with fixed-route requests.

## Consequences

Long logs may require additional disk reads. Counter deltas require dedicated threads and
exclude unreported usage. Continue checking the host allowance separately. Existing records
remain readable. For rollback restore the previous environment and its matching project copy
after reconciling any newer records.
