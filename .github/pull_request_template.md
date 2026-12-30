## Outcome

<!-- Link the sprint or issue. Describe the user-visible change, scope and important trade-off. -->

## Local verification

<!-- Record base, head, tree, affected LTS risk, selected regressions and elapsed time within 120 seconds. Explain any new test and why existing checks cannot detect the failure. Keep GitHub Actions disabled. -->

## Performance and tokens

<!-- Give baseline, workload, candidate and evidence. Include follow-up reads and retries. Explain unknown or inapplicable metrics. -->

## Risks and rollback

<!-- Cover compatibility, data migration, permission changes and recovery where relevant. -->

## Definition of done

- [ ] Scope matches the agreed work and excludes unrelated changes.
- [ ] Each new test covers a concrete gap, names its trigger and records its cost and retirement condition. Verification stayed within 120 seconds.
- [ ] Architecture, module boundaries and defaults are preserved or an ADR explains the change.
- [ ] Required local tests pass, including relevant failure cases. No GitHub Actions were started.
- [ ] Performance impact is measured or explained.
- [ ] Token impact is measured or explained.
- [ ] Scientific scope, provenance and independent verification are preserved.
- [ ] Documentation and Unreleased are updated.
- [ ] No credentials, private records or real agent traces are included.
- [ ] Final diff and feedback reviewed. Local verification covers the latest head, base and PR title before squash merge.
