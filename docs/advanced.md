# Advanced examples and developer workflows

For ordinary research use [guided installation](../INSTALL.md). These low-level examples are for developers reproducing isolated experiments. Historical defaults apply only to those examples. Local Lean is disabled in this workspace.

## Choose your own setup

To share research across workspaces, [connect a private GitHub Vault](sprint-10e5e.md). Local-only operation remains the default.

Start from an empty selection or copy one of three [example profiles](../lts_research/templates/profiles.json). Select individual modules and skills, preview access and save the combination under your own name. The [architecture](../DESIGN.md) keeps four choices separate.

| Choice | What it controls | Example |
|---|---|---|
| Saved profile | Tools, references, roles, data access, history and output | Quick research |
| Saved agent team | Who can work, model and reasoning per role, maximum concurrency | Balanced |
| Research mode | How much effort to spend on this run | Focused |
| Search strategy | Which problems to prioritize for this run | One Proof Away |

### Three starting points

| Profile | Useful when you want to… | Initial settings |
|---|---|---|
| **Quick research** | Inspect a candidate or find a lemma | Researcher role, local search, Wiki, read-only history and compact results |
| **Deep research** | Compare approaches and resume earlier work | Five available roles, multiple sources, a writable Vault and adaptive detail |
| **Formalization** | Turn an argument into a Lean draft and review it | Three available roles, proof references, full detail and official evidence |

Only official upstream evidence establishes an LTS verdict.

See the [example run](../examples/run.json). Switch from One Proof Away to Counterexample and the same profile, team and mode stay selected. Offline access, Wiki access and CLI previews are individual settings.

[How module selection works](modules.md) · [Wiki checks, Lean options and CLI benchmarks](evidence.md)

### Research teams

Choose [Solo](../lts_research/templates/teams/solo.json) for one lead, [Balanced](../lts_research/templates/teams/balanced.json) for up to three active agents or [Advanced](../lts_research/templates/teams/advanced.json) for up to five. Guided installation selects Research Five. The low-level editor starts with Balanced. Only assign specialists when their work could change the next decision. A team cannot enable tools or grant independent verification.

See the [orchestration design](orchestration.md) and [Codex examples](../examples/codex/README.md) for all seven specialist definitions and team variants. The examples are static. The preview adapter is available. Model dispatch remains outside the preview.

## Advanced initialization with `init` and `init --pilot`

After [installation](sprint-10a.md), use `lts-research init my-research` from a private parent directory outside the development checkout. Add `--pilot` for Deep research and a new Vault. Run `lts-research --project my-research doctor` before using `lts-research --project my-research ui`. See [workspace isolation and instructions](sprint-10e1.md).

## Try the local workspace

From the checkout with Python 3.11 or newer, run `python -m lts_research ui`. Open the private link in your browser. The demo uses synthetic targets. Explore the dashboard, change **Profiles** and **Teams**, then apply your choices in **Research**. Simulations start no workers. Stop the server with Ctrl+C.

[Install, verify and recover](sprint-10a.md) · [Edit profiles in your browser](sprint-10b.md) · [Configure a team and explore local research](sprint-10c.md) · [Offline team evaluation and stability](sprint-10d.md)

## Current prototype

[Public Wiki reads and Codex previews](sprint-05.md) are optional. Inspect a team offline with `python -m lts_research codex preview --team balanced`. The isolated host probe reports unsupported models without selecting replacements.

[Offline search](sprint-04.md) supports a local SQLite index, flat snapshots and optional Hawktalktech search. Use `catalogue serve` for the read-only MCP interface.

With Python 3.11 or newer, try the [local editor](modules.md#cli) without installing anything. Preview a run or copy a template to change it. The preview uses declared capabilities and never starts research.

```sh
python -m lts_research run preview --profile deep-research --team solo
python -m lts_research profile save-as deep-research "My research" --disable hawktalk
python -m lts_research profile list
```

See the [Sprint 02 scorecard](sprint-02.md) for the selection demo. To try the [offline target resolver](targets.md), choose an unused output path for the synthetic snapshot.

```sh
python -m lts_research snapshot import examples/targets.json --output pinned.json --profile deep-research
python -m lts_research target explain pinned.json catalogue/alpha/r/x --profile deep-research
python -m lts_research target open pinned.json catalogue/alpha/r/x --raw --profile deep-research
python -m lts_research target rank pinned.json --profile deep-research --strategy quick-wins
python -m lts_research target plan pinned.json catalogue/alpha/r/x --profile deep-research --team balanced --mode focused --tokens 6000 --seconds 900
```

The [Sprint 03 scorecard](sprint-03.md) covers exact-path checks, timing and payload costs. The plan previews work and reserves review capacity. It never dispatches an agent.

Reproduce the [Sprint 01 reference](../tools/studies/reference.json) from a clean checkout. This uses the standard library, a temporary directory and synthetic data only.

```sh
python -m tools.studies.offline_bench bench verify --suite S01 --offline
python -m tools.studies.offline_bench bench verify --suite S02 --offline
python -m tools.studies.offline_bench bench verify --suite S03 --offline
python -m tools.studies.offline_bench bench verify --suite S04 --offline
python -m tools.studies.offline_bench bench verify --suite S05 --offline
python -m tools.studies.offline_bench bench verify --suite S06 --offline
python -m tools.studies.offline_bench bench verify --suite S07 --offline
python -m tools.studies.offline_bench bench verify --suite S08 --offline
python -m tools.studies.offline_bench bench verify --suite S09 --offline
python -m tools.studies.offline_bench bench verify --suite S10 --offline
```

The [offline runner](benchmark-protocol.md#offline-runner) generates and checks target, search and agent fixtures. It compares optional metrics against mandatory budget accounting. See the [scorecard](sprint-01.md) for measured costs and limits.

Local Lean is off by default. Saving a request for it shows a blocked backend. Hawktalktech requires a separately prepared local installation and an authorized route. The working [advisory comparison](policy.mjs) compares two methods under equal budgets and retains the baseline when evidence is weak. It has no credentials, network access or authority to change a live workflow.

Run the policy and example tests locally with Node.js 24. No packages are required. Follow the [local PR and merge checks](../CONTRIBUTING.md#verify-engine-prs-and-merges-locally). Keep GitHub Actions disabled.

```sh
node --test
```

These checks cover decision logic. Real mathematical outcomes and independent reviews must be verified separately.

## Implementation roadmap

The [implementation plan](sprints.md) starts with Sprint 00 and retains ten product sprints. Each sprint includes a working demo and checks for functionality, performance and token efficiency. The [benchmark protocol](benchmark-protocol.md) specifies how to compare builds and report missing evidence.

| Milestone | Planned result |
|---|---|
| [S00](sprints.md#s00) | Engineering foundation, automated checks, changelog and PR workflow |
| [S01–S04](sprints.md#s01) | Offline alpha with personal profiles, separate run controls, exact targets and fast local search |
| [S05–S07](sprints.md#s05) | Research beta with live discovery, private recovery, method selection and simulated diagnostics |
| [S08–S09](sprints.md#s08) | Official evidence tracking and observation of alternative strategies |
| [S10](sprints.md#s10) | Local editors, packaging and [offline evaluation](sprint-10d.md) on Windows and Linux. Live evaluation and release deferred. |

Keep personal research records, database files and credentials outside the repository. Use synthetic fixtures for tests.
