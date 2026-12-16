# LTS Research Engine

A local research assistant for [Left to Solve](https://lefttosolve.com/). The aim is to help researchers find relevant prior work, test promising methods and spend fewer tokens revisiting failed approaches.

## Choose a research setup

The [architecture](DESIGN.md) lets a user choose sources, individual research skills, history and method recommendations independently. Start with one of four [example profiles](examples/profiles.json).

| Profile | Intended use |
|---|---|
| `offline` | Explore an imported snapshot without accounts or network access. |
| `wiki-only` | Investigate a known target with the LTS Wiki MCP. |
| `research` | Combine local catalogue search, live Wiki evidence, private history and selected guidance per role. |
| `cli-preview` | Browse compact results from a shell. |

[How module selection works](docs/modules.md) · [Wiki checks, Lean options and CLI benchmarks](docs/evidence.md)

## Current prototype

These profiles are design examples. No provider is installed or started by this repository. The working [advisory comparison](policy.mjs) compares two methods under equal budgets and retains the baseline when evidence is weak. It has no credentials, network access or authority to change a live workflow.

Run the 20 synthetic policy checks and the example consistency tests with Node.js 20 or newer. No packages are required.

```sh
node --test policy.test.mjs examples/profiles.test.mjs
```

These checks cover decision logic. Real mathematical outcomes and independent reviews must be verified separately.

## First milestones

1. Implement profile resolution and resolve catalogue and file-based targets against a pinned revision. Test disabled modules, nested reductions and stale evidence.
2. Benchmark local SQLite search and compact responses against a reproducible public corpus.
3. Index a private Research Vault and resume one unresolved obligation with its evidence and next experiment.
4. Evaluate method recommendations on unseen problems under equal budgets.

Keep personal research records, database files and credentials outside the repository. Use synthetic fixtures for tests.
