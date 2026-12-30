# Research workflow in Codex

Use `chat models` in the private project to preview explicit launch settings. The lead reports
the [observed model and reasoning effort](decisions/0026-agent-models.md) for each worker.
Missing host evidence stays unverified. Use `chat summary ROUND` for comparisons after an observed round.
The configured lead is a default. A verified session override such as medium gets its own
`byLead` results and Evolve comparisons. An unavailable specialist affects only that role.

For authorized automatic work the official desk assigns the ID first. MCP adds context and
flags possible conflicts, including activity that may be your own. Check ownership with the
official client. Missing optional evidence can be recovered from authorized official sources.
See [desk allocation, fallback and migration](decisions/0031-official-desk.md).

## Choose the assignment

The official [LTS desk](https://lefttosolve.com/join.txt) assigns one problem per lease. With no route or assignment specified, `lts-research --project . chat route ROUND` targets 30% step, 30% open and 40% formalize across requests in that round, including empty results. Use `--allow ROUTES...` to restrict advice to a specified mix. Explicit choices take precedence, including next, level warmup and kind warmup. The old Quick Wins phrase maps to level warmup. Only a live authorized lead may issue next. The private project command `lts-research --project . chat status` displays the six routes without executing one.

[Hawktalk lts-mcp 0.3.0](https://github.com/hawktalktech/lts-mcp/releases/tag/v0.3.0) starts with six core tools. The lead checks freshness and live evidence, loads relevant skills and tools on demand, consults prior attempts and coordinates independent sublemmas. The official isolated client handles assignments. Keep private work local. Only independently reviewed and authorized results can go to LTS. See [the workflow](../.agents/skills/lts-research/SKILL.md) and [migration notes](decisions/0027-mcp-core.md).

## Private observer

`chat summary ROUND` and `observer advice` group reported MCP signals by official route and returned problem kind. The observer compares skill outcomes, avoided repeats, team work and stall recommendations. Missing fields remain unmeasured.

Use `chat summary ROUND` for one private round. A visible observer interprets the evidence after the specialists finish. `observer advice` compares recorded roles and skills with the validated local Vault index. Use `archive sync` to refresh it. The [observer contract](decisions/0025-desk-observer.md) defines evidence, unknowns, diary snapshots and trial thresholds.

`observer status` and `observer advice` include desk counts by route, returned kind, topic, source and lemma availability, durations, measured tokens, unknown counts, failed selections and reported LTS outcomes. Investigate repeated reasons on distinct IDs. Compare equivalent workloads and separate pending outcomes from rejections. Observe leaves tasks unchanged. Off omits the learning diary and sample. Evolve allows the lead to test one small reversible improvement at a time.

## Several rounds

Record each assignment with `chat record` and close once with `chat close`. When automatic private archiving is authorized, add `--archive`. Each round has one selection log and at most one private PR. Individual attempts remain searchable. Never pass live credentials, prompts or raw sessions to the archive.

The close command still waits for its archive receipt. A host running consecutive rounds can monitor it concurrently. After local closure and checkpoint persistence, the campaign lock is free for the next assignment. Private publication, merge verification and chat follow-up use a separate writer lock. If busy or interrupted, inspect `archive pending` and retry the same close after the writer exits. A proposed receipt can already have a remote merge. Only verified readback confirms archival. Keep existing freshness and delivery requirements.

Keep the SQLite cache on local storage. Refresh uses WAL so readers can see the last committed snapshot while both branch references advance atomically. Stop writers and close readers before moving the cache. Preserve SQLite sidecars or rebuild via `archive sync`. A Dot projection must include every expected file. Refresh reuses the generated research note only after matching the pinned Git blob and still validates the note against its record.

## Reuse private research

In a closed project with a connected private Vault, use `archive research-notes on` to include screened lead findings, specialist responses, candidate text and final assessments in future private round PRs. This expands what leaves the machine. Keep it off for local-only work. Reconfirm settings after changing this option. Existing automatic PR and merge choices still apply. Use `archive research-notes off` to stop future detailed exports. Existing records stay in place.

Run `archive sync` and then `archive lookup TARGET` for compact unverified leads. Add `--full` for private working text. The lead can compare an exact match with a related attempt. Check the original sources independently. In Observe or Evolve, `observer advice` also shows review stages by method and family after three distinct problems. See [scope and limitations](decisions/0023-research-notes.md).

## Installed research components

[Tool and Python inventory](chat-inventory.md)

- [Research Five](../lts_research/templates/codex/roster.toml) selects the [lead](../lts_research/templates/codex/config.toml) and four [specialists](../lts_research/templates/codex/agents).
- [Method Strategist](strategy-guide.md) offers optional lead selection, blind replay and controlled Evolve comparisons within the team limit. Selection defaults to off.
- [Native Markdown skills](../.agents/skills) cover installation, research, independent review, delegation and delivery. Use [`$lts-witness-preservation`](../.agents/skills/lts-witness-preservation/SKILL.md) to check what a reduction retains. When derivatives or shifts can recover a missing quantity or yield a recurrence, try [`$lts-differential-reconstruction`](../.agents/skills/lts-differential-reconstruction/SKILL.md).
- Try [symmetry analysis](../.agents/skills/lts-symmetry-analysis/SKILL.md) for equivalent cases, decomposition, symmetry breaking or invariants. Use [structural obstruction](../.agents/skills/lts-structural-obstruction/SKILL.md) to test what a contradiction actually excludes. Both support [optional Evolve comparisons](benchmark-protocol.md#structural-methods).
- Candidate reviews use the [proof coverage audit](../.agents/skills/lts-lean-review/references/coverage.md) in both arms. Check mathematical validity, coverage, formal evidence and novelty separately.
- [Install the two external MCP connections](../.agents/skills/lts-install/SKILL.md#connect-the-official-servers). The [project registration](../lts_research/templates/codex/mcp.toml) uses Hawktalktech's core pack and the hosted LTS Wiki.


[Parent workspace template](parent-workspace.md) · [Advanced setup, demos and historical references](advanced.md)
