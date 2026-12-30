# 0024 — Native Codex research

**Date** 2026-12-22

**Status** Accepted for local testing

**Related** Sprint 11, supersedes the ranking in 0022 for native research.

## Decision

The current chat owns the clock, assignment, visible specialists, scientific choices and review.
The official desk owns allocation. Full project-scoped Hawktalk MCP supports evidence and coordination.
The [skill](../../.agents/skills/lts-research/SKILL.md) documents the six routes and record contract.
Python validates records, aggregates observations and verifies private transfers. It never spawns
a worker or takes a lease on this route. Older controller modules remain for compatibility with
disconnected projects, existing ledgers, recovery, fixed targets and simulations.

## Consequences

A chat cannot guarantee background execution, agent visibility in every client, an exact account
meter or automatic lease renewal when suspended. Use the host's actual tools and periodic limits.
Record unknowns. Do not use native mode for an unenforceable hard cap. A personal configuration
edit must cause a migration conflict. Reopen the private project after a staged upgrade. Inspect
the full MCP role in the preview. Do not change global settings. Restore the closed project and
previous interpreter together for rollback after reconciling newer leases and receipts.

## Temporary assignment pause

The exact official HTTP 503 JSON `steps_paused` response is a definitive
temporary assignment refusal. Use the [installed assignment pause guide](../../.agents/skills/lts-research/references/assignment-pause.md)
and its offline classifier; preserve the deadline without adding an uncertain
incident, empty response or new assignment. Keep any existing lease or
uncertain receipt, retry only within the same authority, and use the unchanged
named-desk and proof-delivery rules.

## Interrupted requests

For an uncertain request before allocation, use `chat incident ROUND ROUTE REQUEST_ID`.
Use the same random local 32-digit lowercase hexadecimal ID on replay. Never pass a
lease, raw response or support message. Pass `--consecutive N` from the persistent
project guard to close locally on the third consecutive incident. Add `--only-1102`
only for a streak consisting entirely of confirmed Cloudflare 1102 responses.
Wait 30, 60, 120, 240 and then 300 seconds after each subsequent 1102.
Only the delay is capped. The guard persists failure times and enforces the
remaining delay across restarts. The Lead continues autonomously within the
authorized window, reserving closeout time. Check remaining budget, authority,
STOP and lease allowance again after waiting and before each fresh assignment.
If a later failure changes the classification, apply the ordinary limit to the
entire streak. This policy never applies to submission or named-desk retries. A delay
does not resolve a lease. Never replay a request to recover it. Confirmation or
definitive refusal resets the guard. Never derive the streak from the round total.
Omitting the option records only the incident. The ID stays in local history. Only counts
appear in the Observer diary. Incident-only rounds support `chat summary ROUND` and
`chat close ROUND`, skip remote archiving even with `--archive`, and have no
assignments or empty responses. Closing grants no authority to claim or retry.
Keep any pending receipts under the project desk procedure across upgrades.

Private guards can opt into `lts_research.desk_profile` when the owner accepts
absence of visible activity indicators as operational evidence. Public Activity
is a snapshot. A historical Taken without a return is reported separately.
Only the official desk can settle an uncertain receipt.

Under the guard lock, verify the account and absence of pending work. Call
`profile(handle)` and add the actual local lease count as `localLeases`.
Before a newly authorized round only, call `reset_once` with a private marker
path unique to that round, the streak IDs, latest response timestamp, remaining
wait and atomic streak writer. Never reset on resume. Stop on errors or visible
or local leases. A partial `profile(handle, full=False)` can screen fresh
requests but cannot reset. The adapter uses curl only when explicitly invoked.
It grants no permission and leaves parked receipts and round records intact.
To roll back, restore the previous guard with its matching engine and retain
receipts, markers and the current streak.

### Delayed Activity at a round boundary

A locked guard may pass `only_1102=True` to `reset_once` after verifying
every persisted response as plain 1102. Once the last delay has elapsed, a
complete Activity snapshot may predate the latest such error. The timestamp
still has to be valid. All other streaks require a newer snapshot. A failed
check, possible lease, pending receipt or STOP still blocks continuation.
Stale history cannot establish allowance or settle a receipt. A reset affects
only the delay counter and consumes the round's single marker. Preserve the
receipts and existing markers. Upgrade the guard and CLI together. Older
clients reject streaks longer than ten, so reconcile before rolling back.
