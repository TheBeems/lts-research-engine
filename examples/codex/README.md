# Codex research examples

These are static, project-scoped examples for a separate, trusted research workspace. The repository's [development rules](../../AGENTS.md) remain in force here. No sample activates an agent, installs tools, changes global settings or grants access to the Vault. Use the [S05 adapter](../../docs/sprint-05.md) to preview settings or test a temporary Codex home.

## Choose one variant

[Balanced](../../lts_research/templates/teams/balanced.json) is the proposed starting point. The complete [Advanced example](.codex/config.toml) shows every specialist from the [proof harness](https://github.com/TheBeems/lts-proof-harness/tree/ff7bf0059540d1450fc2d531a067e532747f7ba5/.codex). Each row describes the final contents of a **new** project, with [research instructions](../../lts_research/templates/codex/AGENTS.md) at the root.

| Team | Project `.codex/config.toml` | Project `.codex/agents/` | Limit including lead |
|---|---|---|---:|
| [Solo](../../lts_research/templates/teams/solo.json) | [Solo configuration](variants/solo/config.toml) | Empty. Delegation disabled. | 1 |
| [Balanced](../../lts_research/templates/teams/balanced.json) | [Balanced configuration](variants/balanced/config.toml) | Use the [shared definitions](../../lts_research/templates/codex/agents/) except for the reviewer. Select the [High reviewer](variants/balanced/lts_proof_reviewer.toml) instead. | 3 |
| [Advanced](../../lts_research/templates/teams/advanced.json) | [Advanced configuration](.codex/config.toml) | All seven [definitions](../../lts_research/templates/codex/agents/), including the Max reviewer | 5 |

Use one definition per name. For an existing project, review a proposed diff first and preserve unrelated configuration. Do not copy these files into a global Codex directory or overwrite existing instructions. An installed team has no authority to spend a budget.

## How to read the settings

- The lead uses the top-level model and effort. The two example multi-agent configurations reserve two or four **additional** concurrent threads. Both use Sol Medium as the default for unspecified specialists. The research plan permits only the explicitly selected roster.
- A named agent's TOML takes precedence for the fields it supplies. Each example pins both model and effort. Check availability and the effective settings on the actual host before use. An unsupported model or effort needs an explicit choice.
- Model names are examples from the harness. They make no promise about account access, pricing or the best model for a task. Codex inherits the provider, permissions and MCP servers from the parent. A prompt alone cannot enforce role-specific access. Use an isolated host and a restricted tool broker or keep delegation disabled. See the [official subagent guide](https://learn.chatgpt.com/docs/agent-configuration/subagents) and [configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference).

## Example request for a future managed session

> Use Balanced with the Deep research module profile and Focused mode. For the assigned target and revision, retrieve earlier attempts first. Ask the scout to check the proposed reuse and the reducer to test the implication independently if both questions are still open. Stop after the first decisive result or the supplied time and token limits. Preserve a review reserve and report the exact remaining obligation.

A valid handoff is one bounded question with revision, permitted inputs, prediction, falsifier, remaining budget and expected evidence. See [the decision flow](../../docs/orchestration.md#worked-example) for an example. Team selection, storage, policy enforcement and automatic scheduling are engine responsibilities. Codex TOML alone provides none of those guarantees.
