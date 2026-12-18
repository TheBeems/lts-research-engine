# Sprint 10E.5h · Reasoning effort and cache efficiency

## Per-turn measurements

Hypothesis. A role's cumulative counters can recover the same net cost as individual host receipts. A decreasing counter, repeated turn, missing report or changed baseline can invalidate that claim. Reject inconsistent reports, mark missing metrics unknown and compare independent totals before using any findings.

Run `lts-research telemetry run1.json run2.json` on private, ordered perRole reports from separate runs. Use `--details` for individual rows. Each report contains one fresh thread per role starting at zero. Use a single copy of each run. Identical file digests are rejected. The adapter cannot detect omissions or differently encoded copies. The following example describes one turn.

```json
{"perRole":{"reducer":{"model":"example","effort":"high","turns":[{"phase":1,"seconds":0.1,"input":100,"cached":30,"output":30,"reasoning":5,"net":100,"cumulativeNet":100}]}}}
```

For native projects use `lts-research --project . session turns` to read the latest local session's recorded turns, including lead activity. The existing session meter stores a separate cumulative baseline for each turn. Repeated and late counter updates replace the current observation until the next turn. Drain notifications before using final counts. Open turns give provisional counts only. Earlier sessions retain their original aggregates. Check unavailableTurns for missing historical rows. Missing or manually recovered counters cannot reconstruct per-turn cost. Session status continues to omit the detailed records.

After draining a completed measured turn, a trusted host can pass a JSON file to `session confirm FILE` with session, thread, finalTurn, model and effort. Supply the actual thread/read settings before the next turn. This checks host-reported settings against the fixed assignment. Stop and reconcile on mismatch. The corresponding effectiveEffort field remains null without that confirmation, including on historical replay. A settings observation cannot attest to internal model computation.

Net equals input minus cached plus output. Reasoning is a subset of output. Cache ratio divides summed cached tokens by summed input. Duration sums per-turn elapsed milliseconds, including concurrent work. Native timing measures local receipt intervals. Use first turns to study startup and followUp for continuation. Neither these counters nor a missing weekly measurement determine actual account cost.

For session turns, observed sums available measurements, including provisional readings. Total stays unknown if a participant lacks metering, a counter is missing, a turn is open or records predate telemetry. Inspect unmeteredRoles separately from unavailableTurns because the number of manual turns is unknown. Use session status for settled costs.

Keep detailed records local. No prompts, proposals or reasoning text are exported by these commands. The meter requires no new permission, API or model call. To roll back, retain local reports and use the prior version for new sessions after closing the active one.
