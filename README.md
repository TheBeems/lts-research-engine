# LTS Research Engine

Investigate a mathematical problem with AI agents, check their reasoning and
keep a searchable record of what worked. The engine supports contributions
to [Left to Solve](https://lefttosolve.com/), a collaborative research project.

For example, ask a specialist to look for a counterexample and a second to
check the argument independently. The lead records the result, remaining
assumptions and next test. A failed approach can save the next team a repeat
attempt. See a [sample report](docs/first-round.md).

## Open your private project in Codex or Dot

Ask in the current conversation, for example, “Show my settings and the last
unfinished assignment. Start nothing.” For a round, try “Continue the open
problem for up to 20 minutes. Use a specialist if useful. Keep results private.”
The active conversation coordinates the work. Opening the folder starts nothing.
See [project settings](CONFIGURATION.md) for permanent and temporary choices.

## Choose your host

| | Codex | Dot |
|---|---|---|
| Research | Desk assignments and reviewed contributions | Dot-coordinated research and reviewed contributions |
| Who runs workers? | The active Codex chat | The active Dot coordinator, which must be able to cancel workers |
| Capacity | Research Five includes the lead and up to four specialists | Determined by Dot, project limits and the authorized budget |
| Sources | [Official MCP and optional local and Wiki supplements](INSTALL.md#external-mcp-connections), official desk client and GitHub CLI | Official LTS sources and authorized connectors |
| Delivery | Authorized lead uses the official LTS route after review | Authorized Dot coordinator can submit through the official LTS route after review |
| Start here | [Codex setup](INSTALL.md#first-installation) | [Dot setup](INSTALL.md#dot-installation) |

Both need local command execution, Git, Python 3.11+ with pip, venv and SQLite
FTS5 trigram support, and persistent private storage. Windows and Linux are
the primary platforms. A browser-only chat without local execution cannot
install the engine. Available models, worker limits and account usage vary.

## New computer

Paste this into your agent. If you already have this checkout open, say
**Install LTS Research for my current host**.

```text
Install LTS Research Engine for the current host. Identify Codex or Dot first.
Use https://github.com/TheBeems/lts-research-engine over Git HTTPS.
Read AGENTS.md and follow the matching route in INSTALL.md.
Keep the environment and private project separate from the checkout.
Use local storage. Verify the installation and report the project path,
working capabilities, missing prerequisites and the next safe prompt.
Stop before research, claims, spending extra credits, uploads or submissions.
```

Open the **private project** in a fresh trusted session after installation.
Keep the checkout for upgrades and development. Opening either starts no research.

### Quick start with Codex

> Check my LTS installation, available models, usage reserve and source access.
> Show the proposed team and next step. Do not start research or claim a problem.

When ready, try **Start LTS research for 15 minutes with up to five agents,
level warmup, Observe, local Vault, no publication or extra credits.**
The first assignment may be an offline trial. The [lead skill](.agents/skills/lts-research/SKILL.md)
handles confirmation and recovery. For an exact problem give its ID or path.
Automatic work uses the official desk first. Stay in the active chat.

### Quick start with Dot

> Read the installed Dot guide. Inspect my project and explain which tools,
> permissions and checks are available for a regular round. Stop before work.

For a **regular round**, ask Dot to research a problem within your budget.
Dot can coordinate specialists, arrange independent review and submit approved
work. The engine helps prepare evidence, recall earlier attempts and track
results. Submission requires permission and the applicable official checks.

The optional **private trial** (`dot open`) is a separate rehearsal on an
existing target. Its 15-minute limit, four-worker cap and restrictions on
claims, Lean and submission apply only to that trial. It is never a prerequisite
for regular Dot work. [Compare both routes](docs/dot-mode.md).

## Configure a round

Use the [settings guide](CONFIGURATION.md) to choose time, team, sources,
storage and learning. Start with **Observe** to record evidence or **Off**
to omit learning samples. **Evolve** permits controlled comparisons of
small changes. None grants permission to publish.

Research history is plaintext. Keep it outside Git and synced folders.
External searches, model calls and official assignments can send data to
providers and consume account usage. A private GitHub Vault is optional.
Connecting it and exporting detailed notes are separate choices. Review
[privacy and reporting](SECURITY.md) before sharing anything.

## Credits

Thank you to the people behind these projects.

- [kimihiro64/math-research-template](https://github.com/kimihiro64/math-research-template)
  shaped the coverage, obstruction and falsification checks in the research skills.
- [hawktalktech/lts-mcp](https://github.com/hawktalktech/lts-mcp) provides local
  analysis and coordination tools for connected research.
- [Hugh Armstrong – ThEbLoBiNc, Witness State Theory](https://github.com/theblobinc/Witness-State-Theory)
  informed the Collatz research guides. The engine summarizes and reorganizes
  selected material under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [Cameron Freer’s Lean 4 Skills](https://github.com/cameronfreer/lean4-skills)
  informed the Lean drafting and review workflow.

See [credits and source notices](CREDITS.md) for the Left to Solve community,
additional projects, pinned sources, adaptations and third-party terms.

## Further reading

- [Agent instructions](AGENTS.md) · [Install, upgrade and recover](INSTALL.md) · [Troubleshooting and settings](CONFIGURATION.md)
- [Research methods, desk routes and Vault](docs/research-workflow.md) · [Advanced examples](docs/advanced.md)
- [Optional private proof maps, skill assessment and offline study plans](docs/proof-maps.md)
- [Developer guide](DEVELOPER.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
