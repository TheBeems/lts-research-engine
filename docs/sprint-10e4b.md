# 10E.4b · Prepare for a controlled pilot

> For current session inputs, screening and adaptive specialist reservations, follow [10E.5](sprint-10e5.md). Measurements and request examples below describe the earlier pilot.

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
- Drain all host notifications before starting a new turn or settling. Pass null usage and finalTurn with the last completed turn ID to finish and close for metered threads. This confirms the host has delivered all counters. A completion notification alone cannot certify this. Explicit zero counters are valid. Monotonic updates may arrive after completion and before settlement. Known totals settle automatically. A completed turn without counters blocks new delegation. Wait for delayed events before finish. After a confirmed cancellation with missing counters, finish as cancelled and reconcile with complete usage if it arrives before close. A manual adjustment cannot erase measured expenditure. Preserve missing data as unknown.
- The status fields metered and meteredCached show observations including active work. Never add them to settled costs. The prior manual host-report path remains available without the meter. Close metered sessions before downgrading.

A [synthetic feed](../tests/test_meter.py) across processes settled 220 net tokens from 200 input, 20 cached and 40 output. On Windows the three-event adapter took 109 µs first call and 40 µs p95 with 2,544 peak allocated Python bytes. A repeated ledger update took 1.27 ms first call and 1.58 ms p95 against 1.47 ms p95 for a status read. The compact update measured 26 o200k_base tokens versus 478 for full status. All three adapter replies measured 78 tokens. Keep routine receipts outside model context. Timings use 100 calls after five warmups. No new model turns were used. A live end-to-end feed still requires a cooperating host.

## Bounded thread reuse

For each new specialist the engine adds 4,500 startup tokens to the requested work allowance inside its existing pool. It releases unused capacity only after settlement. At 18,000 total tokens a 20% review pool has 3,600 tokens. That round cannot launch a fresh reviewer. Keep review pending, or use a later separately authorized review. Never borrow from closeout. An actual first turn includes useful work and overhead. The engine records its net cost and cached input separately.

Use `session revise REQUEST.json` only after a measured, completed turn on a still-running assignment. Drain the event stream first. Include session, task, thread, finalTurn, snapshot, balance and a short delta. On the first reviewer revision also provide the previously derived independent requirements. Their digest is retained locally. Send the returned message only to the same worker. A revision keeps its slot, deadline, target, settings and unspent reservation. It cannot change role, inherit another thread or add startup tokens. A new question needs a separate reservation.

A duplicate request, stale snapshot, expired worker, missing measurement or changed selection stops revision. An unexpected second turn is still accounted for and its result is quarantined. The host must enforce a stop signal. If the handoff is lost, check status and the host before taking further action. Cancel unresolved work. To upgrade or roll back, first close active assignments and back up the generated project files. Repeat [Codex setup](sprint-10e2.md) with a clean generated directory because the delegation guide changed.

The [synthetic revision test](../tests/test_reuse.py) reduced a 182-token initial message to an 80-token delta. The full response measured 150 tokens versus 265 for a new reservation. A single ledger transaction took 13.5 ms versus 12.7 ms fresh. Revision validation with snapshot and a copied state took 886 µs first and 717 µs p95 over 100 warm runs with 26,633 peak allocated Python bytes. No live savings are inferred.

## Public discovery and private workspace

The pilot is a private directory outside the source checkout. Create one with [init --pilot](sprint-10e1.md). Save a copy of Deep research as Pilot Research with the problem search order SQLite, snapshot, Hawktalktech. Keep the two Wiki routes explicit and enable observation only. The pilot team is derived from Advanced with the CI reader on High and the strategist restricted to blockers. The five-agent limit includes the lead. Local Lean, publication and paid credits remain off. Use the local UI to inspect the four choices and explicitly attach any authorized history.

Use an authorized local capture of the [public problems API](https://lefttosolve.com/join.txt) with all kinds and limit 200. Save each response to a new directory as 0.json, 200.json and so on until the reported total is covered. Use the actual number of rows for the next offset. Preserve the raw pages. The importer performs no external calls.

```sh
lts-research --project . catalogue index-public workspace/public-pages --role scout --output workspace/discovery.sqlite
lts-research --project . catalogue search workspace/discovery.sqlite Prime --role scout --provider sqlite --size 3
```

The importer requires a new output file, rejects mismatched totals, duplicate identifiers and changing library references, and pins the ordered page digests. Source metadata describes a library revision, not one atomic live snapshot. An excerpt can end in a truncated character. The display copy replaces that fragment and flags the row. Preserve originals and never turn preview text into proof evidence. The UI target explorer still needs a separate [pinned research snapshot](targets.md). Without one it shows synthetic examples. Recheck current status, provenance, declarations, definitions, siblings and duplicate work before any later round.

The private preparation on 17 December 2026 covered 62,780 distinct IDs across 314 pages with four adjusted excerpts. A separate [formal-conjectures catalogue](https://github.com/lefttosolve2/open-math-agents/blob/9eb10b7d9bbdc3320b28e107f50ade2942320134/data/catalog.json) has 3,925 entries. The optional Hawktalktech 0.1.4 database was populated from the same public pages. Historical migration is a separate decision. Inventory source references and digests locally before moving any private record. The writable Vault starts empty.

On Windows the full SQLite build including normalization took 11.93 s and used 129,695,744 bytes on disk. For the literal query Prime with a three-row page, the scan and SQLite agreed on 851 hits and identical page contents. The scan took 38.18 ms first and 49.85 ms p95. SQLite took 10.89 ms first and 10.83 ms p95. Separate peak Python allocations were 6,904 and 11,143 bytes, excluding SQLite native memory. Timings use 100 warm runs after five warmups. The compact response measured 206 o200k_base tokens versus 399 for the raw full page. Expanding it adds cost. These measurements do not predict research success.

Rebuild into a different filename when refreshing data. Keep the previous index until checks pass. No database or private history is distributed. Phase 10E.4c remains deferred.
