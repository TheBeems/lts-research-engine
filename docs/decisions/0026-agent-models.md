# 0026. Verify the model used for each native handoff

## Decision

A role name in a generic Codex spawn can leave the lead model in effect. The
[delegation skill](../../.agents/skills/lts-delegation/SKILL.md) tells the lead to run
`chat models` before dispatch. The helper checks the active team's generated files and
returns explicit native arguments for a fresh context. The lead supplies the task and calls
the host. The closeout observer uses the project's subagent defaults because it has no
specialist profile. The running lead can only be checked.

## Verification boundary

Run `chat models --check ROLE THREAD SINCE` with the returned child UUID and the millisecond
timestamp from the pre-dispatch plan. Recheck follow-ups with a new timestamp. A request
does not establish which settings the host used. Check the latest local turn context for that
UUID, parent chat, task name and time window. This measures the model and reasoning effort
reported by Codex. It cannot attest to backend routing, billing or the correctness of the work.

The local adapter depends on CODEX_THREAD_ID, UUIDv7 and session JSONL under CODEX_HOME
(default ~/.codex). It opens one matching session file, reads a bounded header and tail,
and extracts metadata only. No transcript or session identifiers go into the research record.
Missing, stale, unreadable or unsupported evidence yields unverified. Report a mismatch before
reusing the worker. Independent work may continue. No background controller is added.

## Observation and compatibility

The record helper independently reads evidence for the lead and supplied child references.
It rejects manually asserted runtime fields. The diary, round summary and detailed private
archive keep the configured and actual pair per participating role. Summaries group outcomes,
durations and measured tokens by role, problem kind and model settings. Older role observations
stay unverified. Evolve excludes mixed and unknown execution from new samples. With observation
off, explicit handoff checks remain available and recording discards references without a log read.

Upgrade in a new directory. Replace only recognized previous skill versions. Keep old settings,
receipts and history. For rollback use the previous project and interpreter together after
reconciling any later records. Older clients may not understand the new runtime fields.
