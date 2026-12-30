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

## Interrupted requests

For an uncertain request before allocation, use `chat incident ROUND ROUTE REQUEST_ID`.
Use the same random local 32-digit lowercase hexadecimal ID on replay. Never pass a
lease, raw response or support message. Pass `--consecutive N` from the persistent
project guard to close locally on the third consecutive incident. Add `--only-1102`
only for a streak consisting entirely of confirmed Cloudflare 1102 responses.
This permits up to ten attempts with delays of 30, 30, 60, 120, 180, 240, 300,
420 and 420 seconds. The guard persists failure times, enforces the remaining
delay across restarts and blocks further requests at the limit. The Lead waits
within budget and checks authority again before a fresh assignment. A delay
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

Keep the default strict reset. When a complete, successful Activity check
predates or ties the last response, a locked guard may opt into
`reset_once(..., carry_1102=True)` **only** after verifying every response
in the persisted streak as plain 1102. The standalone implementation is in
`desk_backoff` and remains available from `desk_profile`. A missing or
future snapshot, possible lease, pending receipt, STOP, mixed streak, active
delay or exhausted limit blocks carry. Verify these local conditions under
the lock. Use the latest response time and recheck the delay after a restart.

Carry consumes the new round's marker with `carried1102=true` and preserves
every incident and its timestamp. A later snapshot cannot reset that round.
The next failure increments the existing streak, even across multiple rounds.
No request is sent. Stale Activity cannot establish current allowance or
settle a receipt. Recheck the site, authorization, limits and deadline before
any fresh request. To disable carry, omit the option and keep existing markers.
