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

## Implementation roadmap

The [ten-sprint plan](docs/sprints.md) defines a working demo and acceptance tests for functionality, performance and token efficiency in every sprint. The [benchmark protocol](docs/benchmark-protocol.md) specifies how to compare builds and report missing evidence.

| Milestone | Planned result |
|---|---|
| [S01–S04](docs/sprints.md#s01) | Offline alpha with measured costs, selectable modules, exact targets and fast local search |
| [S05–S07](docs/sprints.md#s05) | Research beta with live discovery, private recovery, method selection and independent review |
| [S08–S09](docs/sprints.md#s08) | Official evidence tracking and observation of alternative strategies |
| [S10](docs/sprints.md#s10) | Release candidate tested on Windows and Linux |

Keep personal research records, database files and credentials outside the repository. Use synthetic fixtures for tests.
