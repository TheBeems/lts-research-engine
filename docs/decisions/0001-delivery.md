# 0001 — Review and squash changes through pull requests

**Date** — 2026-12-16

**Status** — Accepted

**Related** — [Sprint 00](../sprints.md#s00)

## Context

This decision originated during development in a private repository with a single maintainer. We want an auditable change per PR, cheap checks and no direct pushes to `main`. On 16 December 2026 both branch protection and ruleset reads returned HTTP 403 for this repository's plan. GitHub documents the [plan requirements for private repositories](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

## Decision

Use squash merges only, default to the PR title, leave the default commit body blank and delete merged branches automatically. The author reviews the final diff and resolves any feedback. Check the latest head and merge that SHA only when all required checks succeed.

Hosted runner delays and compute usage led the owner to disable the engine workflow. Use [local verification](../../tools/verify-pr.sh) for all engine PRs and merges. Leave [the retained workflow](../../.github/workflows/ci.yml) disabled, including manual dispatch and reruns. Record the tested operating systems and any missing coverage. Only the owner can authorize a policy change.

### Local push guard

Until GitHub can enforce the policy, install a reviewed copy of [pre-push](../../tools/hooks/pre-push) in each contributing checkout. Inspect `git config --show-origin --get core.hooksPath` and `git rev-parse --git-path hooks/pre-push` first. Preserve existing hooks. For a standard checkout without a custom hook path or pre-push file, use Git Bash or a POSIX shell at the repository root.

```sh
hook=$(git rev-parse --git-path hooks/pre-push)
test ! -e "$hook" && test ! -L "$hook" &&
  mkdir -p "$(dirname "$hook")" &&
  cp tools/hooks/pre-push "$hook" && chmod +x "$hook"
```

The copy rejects updates and deletions targeting `refs/heads/main`, including a refspec from a differently named local branch and pushes containing multiple refs. Refresh it explicitly after reviewing a change. Other clones, the web interface, the API and clients that skip hooks remain outside this control.

### Repository settings

The [old protection proposal](main-protection.json) requires a hosted check and is retired. Do not apply it. Preserve existing branch protections. Report an unexpected required hosted check to the owner before merging.

## Alternatives

Direct pushes bypass PR review. Merge commits and rebases make the number of commits per change variable. A hosted rule provides stronger enforcement than a local hook. Changing the repository's visibility or billing requires a separate owner decision.

## Consequences

The default branch records one commit per PR. Intermediate commits stay available via PR history. Reviewers must check the final head explicitly. The local checks depend on each contributor following the procedure and recording the exact revisions.

## Verification and rollback

Verify the reviewed head locally and compare its tree with the squash commit on main. Run the S01 smoke test locally. For rollback, revert through a new PR using the same local checks. Remove a local hook only after verifying it matches the installed copy.
