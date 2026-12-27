# Advisory official GitHub one-file evidence

This optional, read-only adapter can diagnose a normal linear topic branch
without cloning or fetching a large upstream checkout. It verifies the
internal consistency of already obtained, bounded official GitHub REST GET
responses against the selected local candidate.

**This caller-captured advisory is not a topology gate and is not permission
or readiness to push or open a PR.** The user's separately authorized
[live authenticated public API gate](api-prepush.md) is supported for new
individual Lean additions only; this advisory command cannot fulfill it
or the local Git pre-push route.
No public or private GitHub write, network request, automatic retry, lease,
checker receipt, or delivery journal is made by this command. It does not
change any required local Lean, official pre-push, private archive, independent
review, Wiki, source, protocol, permission, STOP, duplicate or submission
check. In particular, its result must never populate the mandatory
`prepushClear` or `prepushReceiptDigest` fields.

Scope: one Lean file in the official math repository
`lefttosolve2/open-math-agents`, in a verified public fork, with an ahead-only
topic branch based on the exact current main. It describes added or modified
regular-file topology, **not** eligibility for a new original contribution.
No merge/divergent history, existing-PR repair, force update, rename,
mode-only change, binary diff, symlink, executable file, batch, or
multi-file case is supported. Unavailable/incomplete evidence is a refusal
of this advisory, not a reason to retry automatically or bypass a gate.

## Trusted capture boundary

A user-authorized coordinator must first verify that the GETs are
authenticated official GitHub HTTPS responses from `api.github.com`.
Never obtain alternate credentials, send tokens to the engine, follow
redirects, or use a request that was blocked or whose result is unknown.
Make only the relevant bounded GETs, respecting existing service limits.
There is no capture/automated fetch adapter in this feature. The offline
verifier can check supplied bytes, identities and internal consistency;
it cannot establish that a supplied response actually came from GitHub.
That provenance confirmation belongs to the trusted coordinator.

Use a project-local regular unlinked file
`experiments/remote-evidence.json`. Do not include authentication headers,
credentials, request tokens, raw private records, or unrelated responses.
The packet is limited to 64 MiB, each response body to 2 MiB, exact file
bytes to 512 KiB and the outgoing history to 1–100 commits. Captured
responses must be ordered and within five minutes of this advisory read.
A large/incomplete capture is not a partial pass.

The packet schema is:

```json
{
  "version": 1,
  "spec": {
    "repository": "lefttosolve2/open-math-agents",
    "fork": "OWNER/open-math-agents",
    "branch": "individual-topic",
    "base": "<40-hex current upstream main>",
    "head": "<40-hex topic head>",
    "path": "proofs/EXACT_ID.lean",
    "file": "proofs/EXACT_ID.lean",
    "sha256": "<64-hex independently reviewed exact file digest>"
  },
  "responses": [
    {
      "method": "GET",
      "url": "<exact official HTTPS API request URL>",
      "finalUrl": "<same URL, no redirect>",
      "accept": "application/vnd.github+json",
      "contentType": "application/json; charset=utf-8",
      "status": 200,
      "link": null,
      "observedAt": 1760000000,
      "bodySha256": "<SHA-256 of the exact UTF-8 response body bytes>",
      "body": "<exact original response text, not reserialized JSON>"
    }
  ]
}
```

The example timestamp is illustrative, not a valid current capture. Use
actual observation timestamps in epoch seconds. `link: null` means the
coordinator saw no pagination Link header; never strip a present Link to
make a response look complete. For raw diff responses the Accept value is
`application/vnd.github.diff`, and the body is the exact textual diff
rather than a JSON object; the content type is the diff media type,
its GitHub v3 version (`application/vnd.github.v3.diff`), or text/plain. Do not normalize line endings or alter bytes, including a
missing final LF. The reviewed digest and its independent approval must
already exist outside this consistency check; a supplied digest is not
itself an approval.

## Required response sequence

All endpoints are under `https://api.github.com/repos/`. Substitute
the exact repositories, IDs and refs from the packet; preserve the full
request URL/query, captured response text and digest. No other response
can fill an expected position. Missing or extra observations fail.

1. Upstream repository metadata, then fork repository metadata. Verify
   the official public repository identity and fixed default main; verify
   its actual public fork (distinct numeric ID, matching parent). An
   unrelated or private repository is refused.
2. Upstream `git/ref/heads/main` and fork
   `git/ref/heads/<topic>` (exact `refs/heads/...` of type commit).
3. Upstream
   `compare/<base>...<head>?per_page=100&page=1` using exact commit
   SHAs. The ordered compare commits must be complete: status ahead,
   zero behind, matching base and merge base, total=ahead=returned
   commit count (1–100), ending at the pinned head. Its complete file
   list has exactly one expected added or modified path and final blob.
4. For a net modified file only, read upstream
   `contents/<exact-path>?ref=<base>`, including its exact base64 bytes,
   path, SHA and size. Verify its Git blob hash. For a new file there
   is no prior content.
5. For **each** compare commit, in chronological order, read fork
   `commits/<sha>?per_page=100&page=1` (JSON) and
   `commits/<sha>` (raw diff). Verify the actual commit SHA, exactly one
   parent equal to the preceding commit, one exact changed path, status,
   file blob, and complete stats. The first status matches the net
   compare status; all later changes are modifications of that one file.
6. Read fork `git/blobs/<final-blob-sha>` JSON with its exact base64
   bytes and size.
7. Re-read the upstream main and fork topic refs in that order. They
   must still equal the exact before pins. No inferred ref stability
   or fallback to an earlier read is accepted.

A complete per-commit JSON file list alone does not establish regular
file mode. The separate official diff must have exactly the expected
file header, mode 100644 for a new file or same-mode 100644 index for a
modification, and matching old/new blob-ID prefixes. The verifier
**replays the complete textual patch** against exact previous bytes,
checking coordinates, original hunk bytes, additions/deletions, line
endings and exact resulting full Git blob ID at every step. This also
rejects truncated or mismatched patch data without giant tree listings.
The final Git blob must independently hash to its full Git SHA-1 blob
ID, equal the replayed final bytes, and equal the selected reviewed
local bytes and SHA-256.

The trust boundary still includes GitHub's complete compare/commit
pagination and the authenticity of the captured official responses.
No raw Git commit object hashes or tree objects are reconstructed here.
If an API does not return the required full media type or file coverage,
report the advisory unavailable. Do not use this as equivalence to the
actual immutable local Git object checker.

## Run

```sh
lts-research --project PROJECT delivery remote-evidence experiments/remote-evidence.json --confirmed
```

A consistent packet returns `status: advisory-evidence-consistent`, the
repository/fork IDs, pinned base/head, exact path, Git blob and SHA-256,
commit order, observation times/count and SHA-256 of the evidence packet.
Its output explicitly says `advisoryOnly: true`, `publicAuthorized:
false`, `submitted: false` and `mandatoryLocalPrepushSatisfied: false`.
There is no `ready` field, checker receipt or persisted approval, even
when every check passes. Exit success means only that the supplied
evidence was internally consistent. Keep the required live topology evidence and all other existing delivery checks unchanged.

## Separate authenticated route

The supported live API topology implementation is documented in
[api-prepush.md](api-prepush.md). It obtains actual authenticated evidence
itself and only applies to new additions; it never consumes this advisory
as a receipt. Local Git pre-push remains valid and the separate repair,
prospective reporting and external checker requirements are not replaced.
Any further scope expansion needs separately approved, independently
reviewed evidence and appropriate official protocol confirmation. Do not
treat this offline consistency result as permission or an official check.
