# Sprint 10E.7 · Modular research installation

Say **Install LTS Research** in a trusted checkout. Follow [the installation skill](../.agents/skills/lts-install/SKILL.md) for a private environment, official MCP providers and connection tests. Open the private project and say **Start LTS research**.

## Research Five

The [native lead configuration](../lts_research/templates/codex/config.toml) and the [roster](../lts_research/templates/codex/roster.toml) supply the initial team. Guided installation saves an editable private selection and writes the lead to `.codex/config.toml` and the four specialists to `.codex/agents/`.

| Agent | Model | Reasoning effort |
| --- | --- | --- |
| Lead | gpt-6.3-astra | high |
| [Wiki scout](../lts_research/templates/codex/agents/lts_wiki_scout.toml) | gpt-6.2-sol | medium |
| [Reducer](../lts_research/templates/codex/agents/lts_reducer.toml) | gpt-6.3-astra | high |
| [Lean formalizer](../lts_research/templates/codex/agents/lts_lean_formalizer.toml) | gpt-6.2-sol | high |
| [Independent proof reviewer](../lts_research/templates/codex/agents/lts_proof_reviewer.toml) | gpt-6.2-sol | max |

The lead counts toward the limit of five. These roles cover discovery, reduction, static drafting and independent review. Research starts with the lead. Each specialist requires a useful question, budget and authorized reservation. Search engineer, strategist and CI reader remain available in the larger template library. Existing private teams and the low-level editor retain their settings.

## Module boundaries

The official [lts-mcp](https://github.com/Hawktalktech/lts-mcp) distribution provides local search. The [Wiki](https://wiki.lefttosolve.com/agents.txt) serves Streamable HTTP. The engine includes client adapters for scoped reads. The separate lts-research-mcp entry point exposes the engine's own catalogue. It is unnecessary for either upstream integration.

The [registration block](../lts_research/templates/codex/mcp.toml) limits native tool visibility to catalogue search and six Wiki reads. The installer uses the trusted environment's absolute Python path. Registration leaves both servers untested until the host checks them. Keep the project trusted only while those connections are authorized. The settings store rejects profile edits, deletions and selections that would revoke registered tools. Disconnect before switching to incompatible profiles or changing interpreters. Removal preserves other configuration and works even after a team change. An isolated lead receives prepared evidence without direct tool access.

The [skill index](../lts_research/templates/skills.json) maps existing grant IDs to ten Markdown methods and lists eight supporting skills. The [installed files](../.agents/skills) adapt the original proof harness methods, including a new delivery checklist for this engine. They draw on [Kimihiro64's research methodology](https://github.com/kimihiro64/math-research-template/tree/2c0408a399f9380611f7f0c9a0436dd36676fb08) and the [static Lean references](evidence.md#decisions). External build instructions are excluded. Managed preparation returns the method name and compact description. The isolated lead receives the selected Markdown only, without private history. Profile permissions, independent review and delivery checks still apply.

## Verification and rollback

The Windows wheel check installed 18 skills. Compared with [10E.6](sprint-10e6.md), the fresh process ready check took 279.43 ms versus 272.55 ms. Warm p95 was 36.54 ms versus 30.13 ms and peak Python allocation was 171,773 versus 166,179 bytes. This includes integrity checks on the expanded skill set. The installation took 6.55 seconds. Single-machine measurements use five warmups and 50 repeats. No model calls were made. Full model token costs are unknown.

Use `lts-research --project . setup codex --disconnect-mcp` before changing the interpreter and restart the host. A side-by-side upgrade leaves the previous project intact, keeps its team and reports modified skills as conflicts. Use the original environment with that original project for rollback. Installing or registering connections never authorizes a live round or publication.
