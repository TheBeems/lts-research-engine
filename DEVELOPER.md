# Developing LTS Research Engine

For research or installation follow [AGENTS.md](AGENTS.md). Use this guide when changing the engine, its tests or its documentation.

**Engine PRs and merges use local tests only.** Keep GitHub Actions disabled. Never enable, dispatch, rerun or introduce automatic workflows for this repository. A request to merge when green means the local checks below must pass on the reviewed commit. Do not spend hosted runner minutes or wait for an optional GitHub run.

Build a local research assistant that helps people reach independently verified results with less time and fewer tokens. Use English for project files, diagnostics, commits and reviews. Work from this repository's root.

## Before editing

1. Read the user's request and inspect the branch, working tree and relevant code. Preserve other people's changes. Keep each PR to one coherent outcome.
2. Find the active item in the [sprint plan](docs/sprints.md). State the expected behavior, most important failure case and evidence of success. Keep later sprints out of scope.
3. Read only the relevant section of the [design](DESIGN.md), [module contract](docs/modules.md) or [benchmark protocol](docs/benchmark-protocol.md). Treat proposed commands and targets as plans until implemented and tested.

## Engineering rules

- **KISS and YAGNI.** Use the simplest design that handles the known cases. Prefer standard libraries. Justify a new dependency with a concrete need, measured cost and maintenance implications.
- **DRY.** Keep one source of truth for rules, schemas and defaults. Consider extracting shared mechanics after three similar uses. Separate independent scientific checks even when that duplicates code.
- **SOLID and composition.** Give modules one responsibility and small interfaces. Keep research logic independent of transports, databases and UI. Inject adapters at the edge. Compose capabilities through configuration. Avoid speculative abstractions.
- Improve nearby code only when needed for the change. Preserve compatibility or document migration and rollback. Record consequential trade-offs with an [ADR](docs/decisions/template.md).
- Validate external inputs. Report partial, stale, denied and unavailable evidence explicitly. Never silently broaden access, switch delivery routes or treat missing data as zero.

## Boundaries

- Keep saved module profiles, research effort and search strategy independent. Installation grants no permission. A disabled integration must incur zero starts, credential reads, network calls and tool-schema tokens.
- Keep the core usable offline. Prefer local retrieval, deduplicate identical reads, invalidate caches by source revision and scope, and load guidance on demand. Send compact results and references first. Retrieve complete evidence before drawing conclusions.
- Keep private Vault data, credentials, personal settings and real agent traces out of Git, CI and fixtures. Use synthetic data. Avoid paid credits. Never start a live research round, claim, sign, publish or submit LTS work as a development test.
- Local Lean is off by default. Engine tests stay offline with synthetic adapters; do not install or run Lean in this source checkout. A separate explicitly enabled, isolated private project can run the CLI backend. Only exact official upstream evidence establishes an LTS verdict.

## Scientific integrity

For experiments, state the hypothesis, prediction, cheapest falsifying test and stop condition. Preserve inputs, revisions, method, result, failed attempts, surviving claims and next test. Distinguish observation, conjecture, reduction, independent reproduction and official proof. An independent checker derives expectations from the original question.

Compare methods on equivalent workloads and budgets. Validate proposed improvements on unseen problems. Keep learned recommendations versioned, reversible and advisory. They cannot change permissions, verification or spending limits.

## Tests: protect core behavior

- Test the observable contract, not the current implementation or a copied model of it. Start with the cheapest layer that can expose the failure; add a higher-level test only for a distinct adapter, persistence, orchestration or end-to-end risk.
- Prioritize permissions, private-data isolation, exact evidence, freshness, duplicate/replay prevention, STOP, budgets, recovery and failure paths. Preserve independently derived scientific checks.
- Reuse fixtures and combine the assertions of genuinely identical scenarios. Do not repeat an offline benchmark inside a unit test when the full verification gate already runs it. Avoid arbitrary counts, prose snapshots and private implementation details unless they are a deliberate contract.
- Review both missing and excessive tests. Before deleting or moving a test, identify the behavior retained elsewhere and any unique assertion; overlapping line coverage is only a clue. Never delete to meet a count target or to make a check pass.
- When uncertain, show that a representative regression still fails on a separate disposable copy; keep fault-injected changes out of the candidate. Report before/after evidence and timings honestly. The full verification gate remains mandatory.

## Local test layers

Run `python -B tools/test_tiers.py core` during ordinary edits. Core includes
operational security, mathematical integrity, persistence and representative
integration paths. The extended layer adds orchestration variants, secondary
evaluation workflows and benchmark corpora, and archival checks validate recorded evidence rather than
current engine performance. Run either with `extended` or `archival`. Use
`python -B tools/test_tiers.py full` for every discovered Python test. Unclassified files
default to core; tests in explicitly extended modules/classes stay extended
unless selected as core representatives. Classify by purpose, not score. The release gate remains `tools/verify-pr.sh`, including
all Python layers, Node 24 and S01–S10; core alone never authorizes a merge.

## Verify and deliver

1. Run `node --test` with Node.js 24 and `git diff --check`. Add regression tests for changed behavior and relevant failure paths. Exercise changed integration boundaries separately. Label simulations and unavailable checks.
2. Measure affected paths against a fixed baseline. Report cold and warm timings, memory and complete token costs where relevant, including schemas, expansions, retries and every agent. Preserve unknown costs. Never claim savings from a smaller preview alone.
3. Update affected documentation and [Unreleased](CHANGELOG.md#unreleased). Follow the [contribution guide](CONTRIBUTING.md) and complete the [PR checklist](.github/pull_request_template.md).
4. Work on a topic branch. Never push to `main`. Open a PR with a Conventional Commit title. Review the final diff and resolve outstanding feedback. Run `sh tools/verify-pr.sh "actual PR title" origin/main` on the clean, reviewed head. Record the resulting SHA and scope. Repeat local verification after any change to the head, base or title. If a local check fails, fix it and rerun. If GitHub requires an unexpected hosted check, report the conflict and stop the merge. Never bypass protection or start a workflow.
5. When authorized, squash-merge the reviewed head, verify the resulting commit on `main` and confirm branch cleanup. Smoke-test S01 locally after the merge. Report what changed, test evidence, unverified boundaries and any follow-up.
