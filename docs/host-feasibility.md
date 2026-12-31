# Codex host feasibility

Automatic research requires a controller that owns the lead and specialist event feed, enforces the spending rules and can stop and reconcile every assignment. The initial implementation keeps automatic launches blocked for both an active Desktop conversation and the existing stdio adapter.

## Installed runtime evidence

The isolated preview, signed-in catalogue and stdio transport honor the same absolute `CODEX_APP_RUNTIME_CLI_PATH`. If it is unset, they resolve Codex on PATH. An invalid explicit selection stops the check. For a known weekly window, `ready --probe --text` reports the remaining percentage and local reset time. An exhausted weekly or shorter window blocks research. After reset, obtain a fresh observation before dispatch.

The Windows PATH CLI reported 0.163.0. The installed Desktop bundle reported 0.179.0-alpha.5.1. The Desktop bundle's generated experimental JSON Schema supplied the protocol evidence below. Version and schema checks do not start a thread or turn.

| Requirement | Observation | Remaining test |
| --- | --- | --- |
| Scoped usage | The schema defines `turn/started`, `thread/tokenUsage/updated` and `turn/completed`. Usage carries thread and turn IDs and cumulative counters. The existing session meter handles interleaved lead and worker records from a trusted source. | Establish control of the complete event feed from before the first turn. Verify attribution for every worker and totals through closeout. |
| Current allowance | The installed host exposes `account/rateLimits/read` and update notifications. A separately launched stdio diagnostic used read-only requests to check whether the signed-in catalogue and weekly allowance were observable. It opened no model thread or turn and exposed no account values in project files. | Read a fresh weekly window from the actual controller, check the reserve before model work and stop when evidence expires or the window changes. Account-wide allowance does not attribute costs to one round. |
| Effective settings | `model/list` advertises available settings. `thread/start` and `thread/read` can report effective settings. | Verify model, reasoning effort and standard service tier with the same controller on each bound thread. Abort on fallback, reroute or missing settings. |
| Worker isolation and identity | The schema advertises thread IDs and lineage fields. The existing tool-free adapter supplies ephemeral threads and checks the start response. The ledger can reject an unbound worker event. | Establish that each worker is isolated from other threads and inherited tools, then bind its role and reservation to the new thread before the first turn. |
| Cancellation | The schema advertises `turn/interrupt` for a specific thread and turn. The existing adapter can request interruption. | Verify the terminal state and process cleanup on deadline, overrun and lost transport. An interrupt acknowledgement supplies no terminal usage. |
| Completion and recovery | The schema advertises `turn/completed`, `thread/read` and `thread/resume`. The current probe reads late counters and allows a short drain interval. No authoritative usage drain or replay contract was identified in the installed schema. The existing ledger supports recovery with incomplete usage. | Prove complete counters through an authoritative boundary. If the stream is lost, quarantine the result, stop work and preserve unknown final usage without replaying a start. |
| Paid extra credits | The schema describes `ordinaryUsageAllowed` as backend permission for ordinary included use. The rate-limit response also carries credit and spend-control snapshots. No included-only turn request or authoritative paid-spend lock was identified in the installed schema. | Require enforcement in the actual serving path, including quota exhaustion during a turn. A current balance, standard service tier and a reported absence of credits cannot supply that enforcement. |

These are schema, read-only account, existing code and synthetic checks. Live team isolation, settings, interrupt and recovery behavior remain unverified for the installed controller.

## Integration boundary

The active Desktop conversation has no scoped event bridge into LTS Research. The stdio path is the candidate for a dedicated controller because it can own the app-server process and receive its notifications directly. The existing `ProbeHost` handles one isolated lead or experimental turn at a time. It does not implement a team launcher or service-side spending enforcement. Research authorization remains a separate input to any future controller.

The host check reads ordinary usage permission from the account response and spending controls from the Codex limit bucket. A reached spending limit or unlimited credits prevent confirming the weekly allowance. An above-reserve result still leaves the included-only execution requirement outstanding.

`lts_research.research.host_feasibility.assess_host(runtime, ...)` yields capability blockers for `desktop` or `codex-stdio`. If provided, pass the current signed-in catalogue result, direct rate-limit snapshot, measurement time and applicable reserve in percentage points. The report summarizes these inputs without returning exact balances, timestamps, account fields or model inventory. `require_host(runtime, ...)` raises `ConfigError` on blockers. Use it at the automatic launch boundary before requesting a thread or turn. The installed integration determines its blockers in code. Caller flags cannot certify implementation capabilities.

Synthetic tests route interleaved leads and workers through the existing meter, reject unbound workers, observe delayed counters and retain a worker's pending usage after an overrun. They also show that a successful account observation cannot lift the launch blockers. The verification started no model, changed no user settings and performed no LTS submission.

On Windows, the in-process report took 29.9 µs on its first call after imports and 3.0 µs p95 over 1,000 calls after five warmups. The synthetic report occupied 834 JSON bytes. A separate traced call peaked at 424 allocated Python bytes and used zero model tokens.
