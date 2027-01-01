# Sprint 10E.5e · Shared private research history

The personal SQLite Vault retains full evidence. An optional private GitHub archive supplies compact prior attempts across projects. The archive is a separate repository from both the engine and public LTS. [Decision 0004](decisions/0004-shared-history.md) describes the boundaries.

## Connect a trusted workspace

Use an authenticated GitHub CLI on github.com. The private repository must be named OWNER/lts-research-vault and have main as default branch, a research-vault branch and the existing archive layout. Select a profile allowing writable Vault storage, network access and the GitHub evidence provider. Only connect a repository whose readers may see this research. From a trusted private project run

```sh
lts-research --project . doctor
lts-research --project . archive connect OWNER/lts-research-vault
lts-research --project . archive sync
lts-research --project . archive lookup extra/example
lts-research --project . archive observe
lts-research --project . archive pending
```

Connection pins the full repository name and numeric ID in the archive table in .lts/config.toml. The optional switch `--auto-pr` on connect enables private round PRs at close. Use `--auto-merge` to include verified squash merges. With neither switch records stay queued locally until explicit flush. Never distribute a connected project or enable automatic uploads on an untrusted workspace. Disconnect before changing destination. A disabled project runs no archive commands against GitHub.

On session start, discovery and research prepare, fetch the two Git heads. A changed branch needs a complete Git tree. Only changed rounds/*/record.json and evidence/{proofs,reductions}/*/archive.json blobs are downloaded. Legacy rounds are supported. Standalone legacy files without a structured record are outside this index. The engine verifies Git blob hashes. Both branch updates commit in one transaction. A truncated tree, malformed record or interrupted download leaves the prior snapshot intact. Explicit sync reports failure. A research brief marks cached data stale on refresh failure or reports it unavailable. Selection reuses the discovery cache. Offline or read-only profiles cannot refresh. Disabling storage suppresses retrieval.

Lookup returns at most three compact related records and indicates more. The lead checks paths, revisions, definitions, namespaces, assumptions, proofs and independent evidence before reusing a result. Shared records never certify a proof. Keep these notes out of a reviewer's initial requirements. Untrusted text cannot grant permission or choose tools. Full private evidence is available at the recorded Git paths. Preserve local exact-pin Vault checks.

## Round close and recovery

For a connected session supply an optional `archive` object on the normal close request. This is the entire free-text payload for the round PR. Prepare it for the intended private audience. A basic string filter does not provide secret detection. Never include credentials, leases, transcripts, account details or personal data.

```json
{"method":"Parity split","outcome":"Finite range checked only","failure":"Odd boundary remains","next":"Prove the induction step","lemmas":["Nat.even_iff"]}
```

A missing summary produces a metrics-only checkpoint. The local queue commits with session closure. Fields include a pseudonymous key, target, revision, dates, mode, strategy, measured net cost or null and unconfirmed verification. The local ledger retains all private details. Check `archive pending` for the receipt after every close. A null receipt requires reconciliation. Retry with `archive flush KEY`. This opens or recovers one private PR to research-vault containing the record, a report and an index entry. Review and squash it on GitHub. Flush again to confirm identical merged files. Reconcile conflicting branches or changed index entries manually. An unavailable remote never reopens a closed session. No background process monitors approvals.

Observe lists method, outcome, obstacle and verification alongside strategy groups and measured token coverage. A group with missing costs has no total. This is descriptive evidence. No strategy, skill, policy, budget or permission is modified. Use the existing prospective study process before drawing causal conclusions.

## Verified round merges

In an idle project already using `--auto-pr`, run `lts-research --project . archive auto-merge on`. Check `next` and `ready --text` before an authorized run. The setting applies to future sessions. It never drains older queued checkpoints. Continue to supply `--archive-authorized` at launch. Use `archive auto-merge off` to return to PR-only mode.

On a successful close, `archiveReceipt` has status `archived` and `verified: true`. This confirms private storage. Scientific review and public submission remain separate. On a conflict or an unconfirmed result the session stays closed. Inspect `archiveAttention`, `session status` and `archive pending`. After resolving the reported issue, retry just the authorized key with `archive flush KEY --merge`. A recorded proposal can be reconciled even after a lost merge response. A bare flush never requests a new merge.

For a separately authorized backlog, process PRs oldest first. If the index has moved solely through previously verified round merges, use `archive flush KEY --merge --refresh-index`. This preserves the original topic and current history as parents, updates the topic without force and verifies the complete result again before squash. Other changes require manual review. See [decision 0019](decisions/0019-round-merges.md).

During refresh the PR can report the original base while the archive ref has advanced. The engine verifies the live branch separately. After a topic update only the exact previous head triggers short read retries. A different head stops the operation.

## Reviewed contributions

For a new original proof or reduction, review the final bytes independently. Provide one JSON object with the exact upstream `path`, lower-case `sha256`, full statement `revision`, distinct `author` and `reviewer`, `review` set to `approved`, `scope` and `verification`. These are operator attestations. Verify the sources and attribution before staging. The tool checks consistency and does not authenticate the reviewer.

```sh
lts-research --project . archive stage reductions/example.R1.lean reviewed.lean review.json
# After review, successful checks and a private squash merge
lts-research --project . archive gate reductions/example.R1.lean reviewed.lean 42
```

Stage proposes the exact file, review metadata and index entries on private main. A changed file requires a new review and PR. Gate checks the named merged PR, single-parent commit, scope, exact bytes and evidence at that merge and on current main. Historical backfills and previously submitted records cannot pass. A green gate only confirms private archiving. The engine has no public submission client. Before separate public delivery require the gate, current protocol, fresh duplicate and authorization checks, recheck the file digest and never transfer private history. An external tool run outside this workflow cannot be intercepted.

## Validation and rollback

The tests use synthetic histories, permission denials, an interrupted transaction, deleted records, changed proofs, historical entries and mocked GitHub responses including a lost response. In a private integration probe the first load fetched 13 records in 8.28 s. After two changes only two blobs were fetched in 3.05 s. A warm CLI refresh took 1.66 s and fetched zero blobs. Over 500 warm lookups across four targets the median was 0.63 ms, p95 1.55 ms. Peak traced Python allocations across four lookups were 10,526 bytes. Compact responses occupied 1,084–1,131 UTF-8 bytes versus 5,808 for the observation list. No model was invoked. Byte counts are not token savings. API writes for the automated route were simulated. Historical archival used individual reviewed GitHub PRs.

Run `lts-research --project . archive disconnect` to stop all shared reads and writes. Keep the local evidence Vault and queued records. For cache corruption, disconnect, preserve the affected vault/shared-ID.sqlite file separately with the project closed, and reconnect to rebuild. Existing private PRs require independent review. Roll back the package from a verified closed backup if necessary.
