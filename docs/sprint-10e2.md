# 10E.2 · Codex-native delegation

> For current session inputs, screening and adaptive specialist reservations, follow [10E.5](sprint-10e5.md). Measurements and request examples below describe the earlier pilot.

In the [private project](sprint-10e1.md), select your team first. Preview an isolated configuration check if Codex is installed.

```sh
lts-research --project . setup codex --preview --probe
lts-research --project . setup codex
lts-research --project . session --help
lts-research --project . session status
```

The first command launches only an isolated configuration reader. Both preview and probe suppress writes to the project. The second explicitly installs the selected [named agents](https://developers.openai.com/codex/subagents/), local configuration and a [delegation skill](../.agents/skills/lts-delegation/SKILL.md). It starts no thread. Reopening the project in Codex requires a separate trust decision. Inspect inherited instructions, tools and permissions. A read-only filesystem alone cannot prevent access to private data or tools. Use an evidence-only context for specialists. If the host cannot enforce this, work alone.

Setup accepts a byte-identical installation and refuses conflicting files. Before changing teams, finish the active session, close Codex and privately back up the generated .codex directory and .agents/skills/lts-delegation. Move only those generated paths aside and repeat setup. Restore the backups with their matching team to roll back. Never replace user-wide configuration.

For the authenticated catalogue check, see [pilot preparation](sprint-10e4b.md).

## One lead, one ledger

The lead owns native calls. Persistent sessions require writable Vault storage. The ledger lives in vault/sessions.sqlite. Disabling storage stops ledger access immediately. Cancel open threads in the host, then reconcile only after storage access is restored. Use `lts-research --project . session ACTION REQUEST.json` with private request files as described by session help. Keep files under workspace, out of source control. The operator supplies active-host evidence. SQLite serializes reservations and stores hashes of questions and results. Its records do not authenticate a thread or poll the host.

| Action | Decision |
|---|---|
| start | Require authorization, current balance and reserve, host capabilities, matching lead, available exact target and snapshot, at most 60 minutes and one shared budget. Missing models exclude their roles. |
| reserve | Recheck selection, role, deadline, balance, snapshot and successful dependencies. Supply a bounded question. Use only a blocker or allowed exceptional Persistent opening for strategy. |
| started | After one native launch confirm the actual thread, model, effort and isolation. Cancel on any mismatch. An uncertain launch blocks further reservations. |
| finish | Confirm termination. Charge failed and cancelled work too. Quarantine late, changed-selection or over-budget success. Never infer independent verification from a reply. |
| reconcile | Record delayed complete usage once for a stopped task before closing. An overrun keeps further dispatch blocked. |
| status | Omit the file. Reconcile unresolved threads with the host before resuming. |
| close | Supply the actual lead-only counters and remaining allowance after all threads stop. Archive the final report privately before the next start. |

Lead and research share 70% of tokens, review receives 20% and 10% remains for closeout. Research deadlines stop at 70% of the time and review at 90%. The lead must enforce its own allocation, monitor the host and stop workers on revoked access, expiry or exhausted budget. A reservation is a limit on delegated work. It cannot stop provider billing. Count uncached input plus output once and report cached reads separately. Unknown usage stays null and blocks further delegation. Keep verification and official outcomes separate. For recovery from altered role files, cancel at the host, record cancellation, close and inspect the setup before a new assignment.

## Evidence

Windows ARM64, Python 3.14. Reproduce with the [synthetic fixture](../tests/test_native.py) and a single reusable pilot project. Measure start, reserve and finish with perf_counter_ns around each transition, confirm a start in between and close each session. The first cycle took 11.0, 10.0 and 9.8 ms respectively. After five warmups, 100 cycles measured 14.5, 13.6 and 13.0 ms p95. These are local transactions in an open process, excluding provider latency. An earlier settings-database prototype reached 108 ms p95 on start in a separate run. Timing conditions varied.

The reducer brief measured 180 o200k_base tokens inside a 255-token reservation envelope. The role TOML measured 119, the on-demand guide 606 and the complete canonical one-worker finish response 460. Generated IDs affect counts. These sizes overlap when content is reused. They exclude host schemas, instructions and model turns. Live cost and savings remain unknown.

The isolated app-server accepted the lead configuration and listed eight models and zero MCP servers. Only the CI reader matched its requested model and effort. The Balanced lead and six other roles were unsupported in that probe. This does not establish authenticated runtime support. A Windows temporary-directory lock prompted a longer bounded cleanup retry. Tests cover synthetic host receipts, concurrent access through a second connection, closed and expired work, unsupported settings, review isolation, cost gaps and a package installation outside the checkout. Live launches and pilot rounds remain deferred.
