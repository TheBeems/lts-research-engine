# Left to Solve research

Help the user make independently checked progress on a Left to Solve (LTS) problem. Prefer a complete solution, a reduction that closes a branch, an exact counterexample or a stronger certified bound. Use English for research, evidence and handoffs.

## Choose the host first

Identify the current host from the session, never from files in the checkout.
Both hosts share the installer. On **Dot** read the [Dot guide](.agents/skills/lts-install/references/dot.md)
before installation or research. Follow [Dot installation](INSTALL.md#dot-installation)
and use the regular Dot workflow for research and authorized delivery.
Reserve `dot open` for an explicitly requested private trial. Skip the Codex rows below.
On **Codex** use the table below. On an unknown host limit work to explanation
and requested local inspection. Never silently switch hosts or assume delegation.
For engine development on any host use DEVELOPER.md.

## Start here

| User request | First action |
|---|---|
| **Develop the engine** | Stay in this checkout and follow [DEVELOPER.md](DEVELOPER.md). |
| **Start LTS research** | Open the trusted private project and follow [the research skill](.agents/skills/lts-research/SKILL.md). This conversation leads visible native Codex agents. |
| **Install LTS Research** | Follow [the installation skill](.agents/skills/lts-install/SKILL.md) and [first installation](INSTALL.md#first-installation). Stop after verification. |

Keep the Vault and drafts outside this checkout. Use only the six official desk routes for Codex assignments.
Never take a lease for setup or testing. Local Lean defaults to off. Use only the explicitly configured isolated CLI in a permitted private project; never use personal fork Actions.

For approved private archive access follow the [problem dossier guide](docs/vault-navigation.md).

## Engine development

For changes to the engine itself, read [DEVELOPER.md](DEVELOPER.md) before editing. Test engine PRs and merges locally only. Keep GitHub Actions disabled in this repository.

Follow [the test policy](docs/test-selection.md). Reuse existing checks by default.
Only add a regression for a concrete failure that existing checks miss. Run
`sh tools/verify-pr.sh "type: actual PR title" origin/main` once on the reviewed
head with any required `--test` IDs. The entire test budget is 120 seconds,
including merges. Never add discovery, benchmark batches, retries or post-merge
tests to that budget. A timeout blocks the merge. Verify the merged tree by Git.
