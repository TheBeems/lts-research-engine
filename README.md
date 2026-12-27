# LTS Research Engine

Investigate a mathematical problem with AI agents, check their reasoning and
keep a searchable record of what worked. The engine supports contributions
to [Left to Solve](https://lefttosolve.com/), a collaborative research project.

For example, ask a specialist to look for a counterexample and a second to
check the argument independently. The lead records the result, remaining
assumptions and next test. A failed approach can save the next team a repeat
attempt. See a [sample report](docs/first-round.md).

## Choose your host

| | Codex | Dot (experimental) |
|---|---|---|
| Best for | Desk assignments and reviewed contributions | A short private trial on an existing, screened mathematics target |
| Who runs workers? | The active Codex chat | The active Dot coordinator, which must be able to cancel workers |
| Capacity | Research Five includes the lead and up to four specialists | Lead plus up to four workers for at most 15 minutes |
| Sources | Official desk client, GitHub CLI and two MCP services for connected setup | Pinned evidence or the existing GitHub connector for preparation |
| Delivery | Separate authorization and review required | No claims, submission or Lean in the trial |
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

> Read the installed Dot guide. Check the project, trial ledger and ability to
> stop workers. Report what is missing. Do not start a trial or connect a Vault.

Then supply an exact eligible path and request a private plan. Review the
plan before authorizing a timed trial. [Dot instructions](docs/dot-mode.md)
cover preparation, interrupted workers and closeout. Dot can inspect an
installation without a Codex login. A successful inspection alone does not
establish that Dot can run a trial.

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

## Further reading

- [Agent instructions](AGENTS.md) · [Install, upgrade and recover](INSTALL.md) · [Troubleshooting and settings](CONFIGURATION.md)
- [Research methods, desk routes and Vault](docs/research-workflow.md) · [Advanced examples](docs/advanced.md)
- [Developer guide](DEVELOPER.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
