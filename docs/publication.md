# Publication checklist

A private PR prepares a beta candidate. Merging it does not change repository
visibility. Recheck these items on the exact release revision before the owner
decides whether to publish.

## Repository owner

- [ ] Review MIT attribution, third-party provenance, copied examples and license compatibility. External services and research data have separate terms.
- [ ] Scan all intended refs and reachable history for secrets, local paths, private research and identifiers. Inspect historical PRs, reviews, issue threads, release assets and wiki if present. Review flags privately. A pattern scan alone is insufficient.
- [ ] Review Actions history, remaining artifacts and available logs. [Visibility changes](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility) can expose previous logs. Disabled workflows retain history.
- [ ] Verify repository-level Actions policy separately from each workflow. Keep engine automation disabled. Check branch protections and the private [security reporting](../SECURITY.md) channel.
- [ ] Confirm release version, changelog and exact SHA. Obtain explicit authorization for visibility, tagging and distribution separately.

## Offline acceptance

Run [local verification](../DEVELOPER.md#verify-and-deliver) and
`python -B tools/check_distribution.py --launchers` with temporary storage.
Use synthetic fixtures only. Do not start a live run or submit work.

| Check | Codex | Dot |
|---|---|---|
| Open installed AGENTS.md | Research skill resolves | Private guide resolves without skill discovery |
| Inspect | Doctor, setup preview, ready | Doctor, run preview, dot status |
| Simulate first use | Offline trial and blocked unauthorized start | Pinned plan, reserve, bind, finish and close |
| Interrupt | Reconcile the existing journal | Confirm workers stopped before closing |
| Upgrade | Preserve customized files | Install missing guide and flag conflicting edits |

Repeat first-use inspection on fresh Windows and Linux workspaces. Record
host versions, unavailable capabilities and whether a real host was exercised.
A simulated coordinator cannot establish live cancellation or account access.
For an existing project use the [staged upgrade](../INSTALL.md#start-and-recover).
Keep the old environment and project together for rollback. Do not run both.
