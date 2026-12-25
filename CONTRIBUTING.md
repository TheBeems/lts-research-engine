# Contributing to LTS Research Engine

Start with the [sprint plan](docs/sprints.md) and the [engineering rules](DEVELOPER.md). One sprint may span several PRs. Keep each PR small enough to review, test and revert independently.

## Verify engine PRs and merges locally

After reviewing the change, fetch the base and run `sh tools/verify-pr.sh "type: actual PR title" origin/main` on the clean PR head. Use Git Bash on Windows and set `PYTHON` if the interpreter is not named python. Record the printed base, head and scope. The script checks title, diff and changelog. Changes limited to README.md, CONTRIBUTING.md, DESIGN.md, CHANGELOG.md and Markdown under docs/ stop there. Other paths, including packaged instructions, also run the push guard, Node 24, all Python test layers and ten offline benchmark suites. Run the relevant integration checks for changes to packaging or the UI.

Keep GitHub Actions disabled in this repository. Never dispatch or rerun a workflow for a PR, a merge, a release check or a failed local test. Run packaging checks locally with `python -B tools/check_distribution.py`. Add `--launchers` when the operating system permits generated launchers. Report any platforms or browsers that were not tested. If GitHub unexpectedly requires a hosted check, stop and report the blocking rule. Preserve branch protections. This policy applies to engine development. Official LTS verdicts still require the upstream project's own evidence.

Use Git, Node.js 24 and Python 3.11 or newer. No package installation, API keys, model calls, database, MCP server or Lean toolchain are required for source tests. Run from the repository root.

```sh
node --test
python -B tools/test_tiers.py full -v
python -B -m lts_research bench verify --suite S01 --offline
python -B -m lts_research bench verify --suite S02 --offline
python -B -m lts_research bench verify --suite S03 --offline
python -B -m lts_research bench verify --suite S04 --offline
python -B -m lts_research bench verify --suite S05 --offline
python -B -m lts_research bench verify --suite S06 --offline
python -B -m lts_research bench verify --suite S07 --offline
python -B -m lts_research bench verify --suite S08 --offline
python -B -m lts_research bench verify --suite S09 --offline
python -B -m lts_research bench verify --suite S10 --offline
git diff --check
```

For quick local iteration, use `python -B tools/test_tiers.py core`. Run `extended` for additional integration variants, secondary evaluation and benchmark fixture checks, or `archival` for historical reports. `full` runs unfiltered unittest discovery; the narrower commands never replace the release gate.

The suites cover the advisory policy, configuration examples, offline accounting, exact target resolution and the paired team comparison. The local distribution check builds the package in a temporary environment and tests the installed entry point. Include the relevant failure case in each change. Follow the [benchmark protocol](docs/benchmark-protocol.md) for affected measurements. Distinguish a measured zero from an unknown cost. Explain any inapplicable metric.

## Branch and review

1. Start a topic branch from current `main`, for example `feat/profile-store`. Keep unrelated edits separate. Never push directly to `main`. An optional [local push guard](docs/decisions/0001-delivery.md#local-push-guard) helps catch mistakes.
2. Implement one outcome, test it and inspect the diff. Use synthetic fixtures. Document compatibility, data migrations and rollback when relevant. Use the [decision template](docs/decisions/template.md) for durable choices with substantial alternatives.
3. Update [Unreleased](CHANGELOG.md#unreleased) in every PR. Describe the effect in plain language. Group related work and include a PR or evidence link where useful. Keep implementation details in the diff.
4. Push the topic branch and open a PR against `main`. Use a [Conventional Commit](https://www.conventionalcommits.org/en/v1.0.0/) title such as `feat(profiles): save a personal profile` or `perf(search): reuse identical catalogue reads`. Use a lowercase type, optional scope, optional `!` for a breaking change and a short description. Explain migration for breaking changes.
5. Complete the [PR template](.github/pull_request_template.md). Review the full diff, resolve comments and verify the latest head and title locally. Repeat when the base, head or title changes. Record the base and head SHAs, scope and local results in the PR before merging.
6. Squash-merge the verified head when authorized. Preserve the PR title and number. Confirm the result on `main` and automatic deletion of the remote branch. Refresh the local checkout with a fast-forward and smoke-test the merged CLI with S01.

The [delivery decision](docs/decisions/0001-delivery.md) describes the GitHub settings and their enforcement limits. Keep repository changes separate from LTS research submissions.

## Release notes

Use [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) categories plus **Performance** for measured latency, memory and token changes. Link the benchmark and state the workload and trade-offs. Omit empty categories. On an authorized release, move the pending entries under a dated version, add comparison links and reopen Unreleased. Follow [Semantic Versioning](https://semver.org/) for the public interface. Do not invent historical releases.
