# LTS Research Engine

A local research assistant for [Left to Solve](https://lefttosolve.com/). Start with the [research guide for agents](AGENTS.md).

## Start a research session

Open the private project in a fresh trusted Codex chat. Say **Start LTS research for one hour with five agents, level warmup, Observe and my private Vault**. The [lead skill](.agents/skills/lts-research/SKILL.md) coordinates native subagents and reports decisions here. A run needs the active chat.

Use `chat models` in the private project to preview explicit launch settings. The lead reports
the [observed model and reasoning effort](docs/decisions/0026-agent-models.md) for each worker.
Missing host evidence stays unverified. Use `chat summary ROUND` for comparisons after an observed round.
The configured lead is a default. A verified session override such as medium gets its own
`byLead` results and Evolve comparisons. An unavailable specialist affects only that role.

For authorized automatic work the official desk assigns the ID first. MCP adds context and
flags possible conflicts, including activity that may be your own. Check ownership with the
official client. Missing optional evidence can be recovered from authorized official sources.
See [desk allocation, fallback and migration](docs/decisions/0031-official-desk.md).

## New computer

Copy this message into an agent that can install software and work with files on your computer. You can start with an empty folder. The agent handles the download and setup.

```text
Set up LTS Research Engine on this computer so I can do research.
Get it from https://github.com/TheBeems/lts-research-engine using Git over HTTPS.
Follow “First installation” in INSTALL.md. Install anything missing,
connect both MCP services and check the skills and five agents. Keep my work private.
Show me which folder to open and what to say next.
Stop before starting research, spending credits or submitting anything.
```

If the repository is already open, say **Install LTS Research**. The agent follows the [installation guide](INSTALL.md) and [installation skill](.agents/skills/lts-install/SKILL.md).

[Developer guide](DEVELOPER.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Decisions](docs/decisions/0001-delivery.md)

## Choose the assignment

The official [LTS desk](https://lefttosolve.com/join.txt) assigns one problem per lease. With no route or assignment specified, `lts-research --project . chat route ROUND` targets 30% step, 30% open and 40% formalize across requests in that round, including empty results. Use `--allow ROUTES...` to restrict advice to a specified mix. Explicit choices take precedence, including next, level warmup and kind warmup. The old Quick Wins phrase maps to level warmup. Only a live authorized lead may issue next. The private project command `lts-research --project . chat status` displays the six routes without executing one.

[Hawktalk lts-mcp 0.3.0](https://github.com/hawktalktech/lts-mcp/releases/tag/v0.3.0) starts with six core tools. The lead checks freshness and live evidence, loads relevant skills and tools on demand, consults prior attempts and coordinates independent sublemmas. The official isolated client handles assignments. Keep private work local. Only independently reviewed and authorized results can go to LTS. See [the workflow](.agents/skills/lts-research/SKILL.md) and [migration notes](docs/decisions/0027-mcp-core.md).

## Private observer

`chat summary ROUND` and `observer advice` group reported MCP signals by official route and returned problem kind. The observer compares skill outcomes, avoided repeats, team work and stall recommendations. Missing fields remain unmeasured.

Use `chat summary ROUND` for one private round. A visible observer interprets the evidence after the specialists finish. `observer advice` compares recorded roles and skills with the validated local Vault index. Use `archive sync` to refresh it. The [observer contract](docs/decisions/0025-desk-observer.md) defines evidence, unknowns, diary snapshots and trial thresholds.

`observer status` and `observer advice` include desk counts by route, returned kind, topic, source and lemma availability, durations, measured tokens, unknown counts, failed selections and reported LTS outcomes. Investigate repeated reasons on distinct IDs. Compare equivalent workloads and separate pending outcomes from rejections. Observe leaves tasks unchanged. Off omits the learning diary and sample. Evolve allows the lead to test one small reversible improvement at a time.

## Several rounds

Record each assignment with `chat record` and close once with `chat close`. When automatic private archiving is authorized, add `--archive`. Each round has one selection log and at most one private PR. Individual attempts remain searchable. Never pass live credentials, prompts or raw sessions to the archive.

## Reuse private research

In a closed project with a connected private Vault, use `archive research-notes on` to include screened lead findings, specialist responses, candidate text and final assessments in future private round PRs. This expands what leaves the machine. Keep it off for local-only work. Reconfirm settings after changing this option. Existing automatic PR and merge choices still apply. Use `archive research-notes off` to stop future detailed exports. Existing records stay in place.

Run `archive sync` and then `archive lookup TARGET` for compact unverified leads. Add `--full` for private working text. The lead can compare an exact match with a related attempt. Check the original sources independently. In Observe or Evolve, `observer advice` also shows review stages by method and family after three distinct problems. See [scope and limitations](docs/decisions/0023-research-notes.md).

## Installed research components

[Tool and Python inventory](docs/chat-inventory.md)

- [Research Five](lts_research/templates/codex/roster.toml) selects the [lead](lts_research/templates/codex/config.toml) and four [specialists](lts_research/templates/codex/agents).
- [Method Strategist](docs/strategy-guide.md) offers optional lead selection, blind replay and controlled Evolve comparisons within the team limit. Selection defaults to off.
- [23 native Markdown skills](.agents/skills) cover installation, research, independent review, delegation and delivery. Use [`$lts-witness-preservation`](.agents/skills/lts-witness-preservation/SKILL.md) to check what a reduction retains. When derivatives or shifts can recover a missing quantity or yield a recurrence, try [`$lts-differential-reconstruction`](.agents/skills/lts-differential-reconstruction/SKILL.md).
- Try [symmetry analysis](.agents/skills/lts-symmetry-analysis/SKILL.md) for equivalent cases, decomposition, symmetry breaking or invariants. Use [structural obstruction](.agents/skills/lts-structural-obstruction/SKILL.md) to test what a contradiction actually excludes. Both support [optional Evolve comparisons](docs/benchmark-protocol.md#structural-methods).
- Candidate reviews use the [proof coverage audit](.agents/skills/lts-lean-review/references/coverage.md) in both arms. Check mathematical validity, coverage, formal evidence and novelty separately.
- [Install the two external MCP connections](.agents/skills/lts-install/SKILL.md#connect-the-official-servers). The [project registration](lts_research/templates/codex/mcp.toml) uses Hawktalktech's core pack and the hosted LTS Wiki.


[Parent workspace template](docs/parent-workspace.md) · [Advanced setup, demos and historical references](docs/advanced.md)
