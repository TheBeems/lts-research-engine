# Contributing to LTS Research Engine

Start with the [sprint plan](docs/sprints.md) and the [engineering rules](DEVELOPER.md). One sprint may span several PRs. Keep each PR small enough to review, test and revert independently.

## Verify engine PRs and merges locally

After reviewing the change, fetch the base and run the following once from a clean checkout.
Use Git Bash on Windows and set `PYTHON` if needed. Python 3.11+ and Git are required.
Node 24 is used only for affected JavaScript checks.

```sh
sh tools/verify-pr.sh "type: actual PR title" origin/main
```

The entire local test budget is 120 seconds, including merges. The wrapper checks the
title, diff and changelog. Documentation-only changes stop there unless a regression
was requested. Other changes run the push guard, fixed LTS controls and applicable
regressions. Append `--test test_module.Class.test_method` for a specific issue outside
the path mapping. Review the [selection and admission rules](docs/test-selection.md).
Record the selected checks, elapsed seconds and verified Git tree. A timeout or skipped
check is incomplete. Never split a run to evade the limit.

Keep GitHub Actions disabled. Do not dispatch hosted checks or bypass branch protections.
Official LTS verdicts still require upstream evidence. Historical tests, benchmark suites
and packaging experiments are outside routine verification.

## Branch and review

1. Start a topic branch from current `main`, for example `feat/profile-store`. Keep unrelated edits separate. Never push directly to `main`. An optional [local push guard](docs/decisions/0001-delivery.md#local-push-guard) helps catch mistakes.
2. Implement one outcome, test it and inspect the diff. Use synthetic fixtures. Document compatibility, data migrations and rollback when relevant. Use the [decision template](docs/decisions/template.md) for durable choices with substantial alternatives.
3. Update [Unreleased](CHANGELOG.md#unreleased) in every PR. Describe the effect in plain language. Group related work and include a PR or evidence link where useful. Keep implementation details in the diff.
4. Push the topic branch and open a PR against `main`. Use a [Conventional Commit](https://www.conventionalcommits.org/en/v1.0.0/) title such as `feat(profiles): save a personal profile` or `perf(search): reuse identical catalogue reads`. Use a lowercase type, optional scope, optional `!` for a breaking change and a short description. Explain migration for breaking changes.
5. Complete the [PR template](.github/pull_request_template.md). Review the full diff, resolve comments and verify the latest head and title locally. Repeat when the base, head or title changes. Record the base and head SHAs, scope and local results in the PR before merging.
6. Squash-merge the verified head when authorized. Preserve the PR title and number. Confirm the result on `main` and automatic deletion of the remote branch. Fast-forward the local checkout and compare the resulting tree with the verified tree. Do not rerun tests for the same tree.

The [delivery decision](docs/decisions/0001-delivery.md) describes the GitHub settings and their enforcement limits. Keep repository changes separate from LTS research submissions.

## Release notes

Use [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) categories plus **Performance** for measured latency, memory and token changes. Link the benchmark and state the workload and trade-offs. Omit empty categories. On an authorized release, move the pending entries under a dated version, add comparison links and reopen Unreleased. Follow [Semantic Versioning](https://semver.org/) for the public interface. Do not invent historical releases.
