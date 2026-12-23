# Public LTS source cache and GitHub cooldown

`lts-research --project . source-cache sync` fills the private project's bare
Git cache from the official public LTS GitHub repository. It first pins the
live `main` SHA with the already authorized GitHub evidence route. It then
fetches only `main` at depth one, with no checkout, submodules, redirects or
credential prompts. The cache is marked ready only if the fetched commit
matches the pin exactly. Rerun sync deliberately when needed; none of the
preparation commands starts a Git fetch in response to an API refusal.

`source-cache status` is offline. Its SHA is a stored snapshot, not a claim
about the current upstream branch. When preparation, screening or automatic
pre-submit checks freshly pin the same revision, tree and immutable source
reads can use the cache. A missing or older cache does not establish current
main or stand in for live requests. Desk status, competing PRs (including
batches), parent and exact submission authorization remain live requirements.
No local Lean, proof execution, leases, publication, Vault transfers or
private files are part of synchronizing the source cache.

The same project keeps a durable wait record for GitHub evidence reads
and cache synchronization. A confirmed rate limit pauses new requests in
those paths for at least 15 minutes, longer for repeated refusals or a later
`Retry-After` or rate-limit reset. This persists across process restarts and
serializes starts in the same project. Reads from the already pinned local
copy do not start new requests. Missing verification is not a green result.
A missing or invalid GitHub CLI login is reported separately from a
rate limit. The ChatGPT GitHub connection does not sign in the CLI on the
machine running the engine. Verify that machine with
`gh auth status --hostname github.com`; use GitHub's normal sign-in if needed.
The engine does not read out credentials or switch providers to bypass a refusal.
This
is not a cross-account/global limiter and does not control another tool,
a different workspace, or standalone Actions-status polling.

The bare clone and cooldown live under the project's private workspace.
They are not Vault content or repository files. Keep the workspace on
persistent storage. Roll back by using an unmodified engine; do not remove
a cooldown to bypass a provider's limit.
