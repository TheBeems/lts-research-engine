# 10E.4b · Prepare for a controlled pilot

## Signed-in capability check

From a trusted private workspace use `lts-research --project . setup codex --signed-in`. This explicit diagnostic may contact the account service through Codex. It opens no model thread, writes no role files and returns no account details. Normal preview and doctor do not access the signed-in catalogue. Use `setup codex --probe` separately to test the generated configuration with an isolated home. Neither grants authority to launch workers.

The signed-in path uses the Desktop runtime when supplied, otherwise the trusted Codex executable on PATH. It reads the local configuration to disable declared servers for this process, disables plugins, apps, shell and web search and checks for unexpected tools. Use a trusted host and home. This diagnostic cannot guarantee runtime isolation or override managed policy. Unavailable authentication, truncated inventories or unsupported settings require review. The output lists only selected models and names the roles missing a match. Never substitute another model automatically.

On 17 December 2026 a single Windows check took 1.55 s and returned twelve models, matching all Balanced assignments. The isolated check took 1.06 s and found eight models, matching only the CI reader. These are different runtime environments and the timings do not establish a general ranking. The [synthetic two-page Solo test](../tests/test_host.py) took 69.7 µs first call and 8.7 µs p95 across 100 in-process calls after five warmups. Separate peak Python allocation was 1,560 bytes. The compact fixture response measured 50 o200k_base tokens. Neither probe spends model tokens.

The preceding 10E.4a live synthetic tests confirmed High on Astra, Sol and Luna in separate ephemeral threads. Medium and Max were advertised only. A random marker remained with its own thread in that test. Four completed turns measured 8,898 uncached input plus output tokens. An interrupted turn had no counters. Keep its cost unknown. These observations do not establish isolation of a full native team.

Rollback by omitting the signed-in option. No user-wide Codex configuration is changed.

## Direct token accounting

The host controlling the app-server can forward its ordered JSONL notifications to `lts-research --project . session meter --session ID` on standard input. Limit the feed to this session. Start before the first turn and bind each worker thread with session started before its first event. This adapter does not attach to an arbitrary Desktop session. The host must provide the event stream and interrupt work when the meter reports overrun or a limit expires.

- Use a fresh lead thread or include the exact previous tokenUsage.total as host.counterBaseline at session start. Specialist threads start fresh. Never mix cumulative counters from different threads. The source must be trusted. Thread IDs bind records and cannot authenticate the sender.
- Forward turn/started, thread/tokenUsage/updated and turn/completed. The adapter retains IDs and counters only. It subtracts cached input once, counts reasoning within output and uses cumulative totals. An identical update adds no cost. Inconsistent, stale or foreign measurements fail closed. Inspect the error and reconcile from the trusted source before resuming.
- Pass null usage to finish and close for metered threads. Known totals settle automatically. A completed turn without counters blocks new delegation. Wait for delayed events before finish. After a confirmed cancellation with missing counters, finish as cancelled and reconcile with complete usage if it arrives before close. A manual adjustment cannot erase measured expenditure. Preserve missing data as unknown.
- The status fields metered and meteredCached show observations including active work. Never add them to settled costs. The prior manual host-report path remains available without the meter. Close metered sessions before downgrading.

A [synthetic feed](../tests/test_meter.py) across processes settled 220 net tokens from 200 input, 20 cached and 40 output. On Windows the three-event adapter took 109 µs first call and 40 µs p95 with 2,544 peak allocated Python bytes. A repeated ledger update took 1.27 ms first call and 1.58 ms p95 against 1.47 ms p95 for a status read. The compact update measured 26 o200k_base tokens versus 478 for full status. All three adapter replies measured 78 tokens. Keep routine receipts outside model context. Timings use 100 calls after five warmups. No new model turns were used. A live end-to-end feed still requires a cooperating host.
