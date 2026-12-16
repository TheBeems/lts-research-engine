# LTS Research Engine

A local research assistant for [Left to Solve](https://lefttosolve.com/). The aim is to help researchers find relevant prior work, test promising methods and spend fewer tokens revisiting failed approaches.

## Current prototype

The [design](DESIGN.md) describes the planned system. The first working component is an advisory [method comparison](policy.mjs). It compares two methods under equal budgets and retains the baseline when evidence is weak. It has no credentials, network access or authority to change a live workflow.

Run the 20 synthetic checks with Node.js 20 or newer. No packages are required.

```sh
node --test policy.test.mjs
```

These checks cover decision logic. Real mathematical outcomes and independent reviews must be verified separately.

## First milestones

1. Resolve catalogue and file-based targets against a pinned revision. Test nested reductions and stale evidence.
2. Benchmark local SQLite search and compact responses against a reproducible public corpus.
3. Index a private Research Vault and resume one unresolved obligation with its evidence and next experiment.
4. Evaluate method recommendations on unseen problems under equal budgets.

Keep personal research records, database files and credentials outside the repository. Use synthetic fixtures for tests.
