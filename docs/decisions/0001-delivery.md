# 0001 — Review and squash changes through pull requests

**Date** — 2026-12-16

**Status** — Accepted

**Related** — [Sprint 00](../sprints.md#s00)

## Context

The engine has a single maintainer and a private repository. We want an auditable change per PR, cheap checks and no direct pushes to `main`. On 16 December 2026 both branch protection and ruleset reads returned HTTP 403 for this repository's plan. GitHub documents the [plan requirements for private repositories](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

## Decision

Use squash merges only, default to the PR title, leave the default commit body blank and delete merged branches automatically. The author reviews the final diff and resolves any feedback. Check the latest head and merge that SHA only when all required checks succeed.

On 18 December 2026 two PRs stalled waiting for hosted runners. We moved routine checks to [local verification](../../tools/verify-pr.sh) and retained the read-only [CI workflow](../../.github/workflows/ci.yml) for manual cross-platform validation. The workflow needs no project secrets or model calls. This reduces queue dependence at the cost of automatic cross-platform coverage. To restore that coverage, reintroduce the PR and push triggers and verify a run before making hosted checks mandatory.

### Local push guard

Until GitHub can enforce the policy, install a reviewed copy of [pre-push](../../tools/hooks/pre-push) in each contributing checkout. Inspect `git config --show-origin --get core.hooksPath` and `git rev-parse --git-path hooks/pre-push` first. Preserve existing hooks. For a standard checkout without a custom hook path or pre-push file, use Git Bash or a POSIX shell at the repository root.

```sh
hook=$(git rev-parse --git-path hooks/pre-push)
test ! -e "$hook" && test ! -L "$hook" &&
  mkdir -p "$(dirname "$hook")" &&
  cp tools/hooks/pre-push "$hook" && chmod +x "$hook"
```

The copy rejects updates and deletions targeting `refs/heads/main`, including a refspec from a differently named local branch and pushes containing multiple refs. Refresh it explicitly after reviewing a change. Other clones, the web interface, the API and clients that skip hooks remain outside this control.

### Server policy when supported

The proposal below is inactive. Do not apply it while the workflow is manual.

Inspect existing rules and permissions first. Preserve stricter rules. For an unprotected `main`, require pull requests, apply the rule to administrators, require branches to be current and require **Engine checks** from GitHub Actions. Require conversation resolution and linear history. Keep force pushes and deletion disabled. Allow zero mandatory external approvals for the solo maintainer. Revisit this when another reviewer is available.

The [proposed protection configuration](main-protection.json) pins the check to the GitHub Actions app ID observed on [PR #1](https://github.com/TheBeems/lts-research-engine/pull/1). It is inactive until applied. Once the plan supports protection, confirm the repository, check name and app ID, then apply this only to an unprotected branch with no conflicting rules. Updating an existing rule can replace its settings.

```sh
gh api --method PUT repos/TheBeems/lts-research-engine/branches/main/protection --input docs/decisions/main-protection.json
gh api repos/TheBeems/lts-research-engine/branches/main/protection
```

Verify the effective rule via the [protection API](https://docs.github.com/en/rest/branches/branch-protection#get-branch-protection) and inspect required checks on the next PR. Until then, a successful CI run is evidence of a test result only. It cannot prevent direct pushes or premature merging.

## Alternatives

Direct pushes bypass PR review. Merge commits and rebases make the number of commits per change variable. A hosted rule provides stronger enforcement than a local hook. Changing the repository's visibility or billing requires a separate owner decision.

## Consequences

The default branch records one commit per PR. Intermediate commits stay available via PR history. Reviewers must check the final head explicitly. A missed hook installation or skipped CI check remains a risk until hosted protection is available.

## Verification and rollback

Read back the merge settings, exercise both guard outcomes, inspect the PR run and compare the merged tree with the reviewed content. Verify the push run on `main`. For rollback, revert through a new PR. Remove a local hook only after verifying it matches the installed copy. If the owner reverses the settings decision, the previous configuration allowed all three merge methods, retained merged branches and used `COMMIT_OR_PR_TITLE` with `COMMIT_MESSAGES`.
