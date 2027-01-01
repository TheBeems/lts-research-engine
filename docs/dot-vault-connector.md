# Dot-owned private checkpoint transport

Use this route when the Dot already has an authenticated GitHub connector.
The engine's container never reads, stores or refreshes a GitHub token on this
route. The Dot, not an engine worker, owns the connector calls. A standalone
engine without the Dot cannot upload. Dot and native Codex work share the
existing private `rounds/` index and searchable archive; Dot checkpoints remain
immutable recovery objects, not a parallel research history. This route does
not change public delivery or start background jobs.

## Bind and save

1. In the authenticated Dot, verify the owner's exact private
   `OWNER/lts-research-vault`, stable numeric repository ID, owner, and read/write
   access. Confirm the existing `research-vault` branch. Do not create a new
   repository or change permissions. Run
   `python -I -B -m lts_research.memory.dot_vault --project PROJECT bind OWNER/lts-research-vault ID`.
   The local binding is not an access grant. Recheck before each remote operation.
2. Choose and inspect one actual research artifact: `proofs/NAME.lean` or
   `experiments/NAME.json`, at most 48 KiB. Review the exact selected bytes and
   three short notes for private identifiers, credentials, unrelated data,
   transcripts, or executable instructions. Reject instead of sanitizing the
   proof silently. JSON checks examine the decoded strings and object keys at
   every level (including credential field names), so a real line break after
   a colon is not mistaken for a Windows path. Actual paths and credential
   indicators remain blocked, as do malformed or duplicate-key JSON documents.
   The original selected bytes are not rewritten. Use this only for an
   eligible, explicitly scoped checkpoint;
   never select or send a whole folder. Run
   `python -I -B -m lts_research.memory.dot_vault --project PROJECT prepare --target TARGET --upstream SHA --engine SHA --file FILE --claim TEXT --blocker TEXT --next TEXT`.
   Supply the exact registered target (nested dot or slash notation, up to the
   existing shared archive limit of 2048 ASCII characters); no fixed depth limit
   or empty/traversal segments. The 70 KiB packet and 48 KiB artifact limits remain.
   The prepared packet is local, content-addressed, and contains exact bytes and
   its evidence scope. Preparation is not a publication or verification receipt.
   For a complex witness abstraction, optionally add
   `--witness-contract experiments/witness-contract.json` using the
   [existing witness contract guidance](../.agents/skills/lts-witness-preservation/references/contract.md).
   The bounded, sanitized object is content-bound in the same checkpoint,
   projected in existing research notes, and restored next to resume.json.
   Its presence never authorizes a proof or delivery. Existing packets and
   their projections retain the same bytes.
3. Use the authenticated coordinator operations in
   [the broker](../tools/dot-vault-broker.mjs). Supply the verified owner, ID
   and repo from trusted coordinator state, not from a packet or external
   content. With that trusted pin, use `broker(githubConnector(tools), pin)`.
   The coordinator alone approves exact bytes. Only create a single new
   `dot-checkpoints/v1/<sha256>.json` on `research-vault`. Never update, delete,
   force, or send it to a different repository. Re-read the exact commit and
   branch and check the digest. If there is a collision or an ambiguous
   response, read and compare once; do not retry a write automatically.
4. After a verified readback, project the checkpoint into the shared round
   history as described below. A successful packet save by itself is not a
   completed history update.
5. If the connector expires, leave the packet in the local outbox and mark it
   pending. Do not switch to public GitHub, the legacy GitHub CLI, an external
   search service, or another account.

## Recover in a new session

Verify the Vault again using the existing connector, request the exact digest
using the broker, and save the received bytes once at
`vault/dot-connector/inbox/<sha256>.json` in the authorized project. Run
`python -I -B -m lts_research.memory.dot_vault --project PROJECT restore --key SHA256 --target TARGET --upstream SHA --file vault/dot-connector/inbox/SHA256.json`.
The local tool independently checks the packet, artifact, exact target and
revision, then writes it to a new restoration directory. It will not overwrite
an existing copy or execute the file. A successful restore proves byte
integrity, not Lean verification or provenance of the mathematical claim.

## Shared round history (including existing checkpoints)

Each verified Dot packet has exactly one deterministic projection under
`rounds/<id>/`: `record.json`, `report.md`, `research.json` and `results.md`.
This is the same record and search surface native Codex uses, but origin
`dot-checkpoint-v1` denotes a checkpoint, not a complete native execution.
The report directly links to the immutable packet. The research summary and
exact checkpoint reference are searchable via the regular archive sync,
history/dossier and research recall. Artifact bytes remain only in the packet;
there are no duplicate proof files, invented token counts, session start
times, Evolve measurements or official proof verdicts.

Use the existing authenticated connector to read and verify an exact packet
from the private branch and place its bytes in the project inbox. The
coordinator may include a verified creation commit and timezone-aware
timestamp obtained from that commit; do not substitute the current time.
When the original commit/date is unavailable, omit both options (unknown).
Generate only the local projection proposal:

`python -I -B -m lts_research.memory.dot_vault --project PROJECT project-round --key SHA256 --file vault/dot-connector/inbox/SHA256.json --commit CREATION_SHA --at 2026-12-24T15:00:00Z`.

The output includes the four UTF-8 files, `indexLine`, and the exact
checkpoint key. `round_projection` and `merge_pages` provide the equivalent
pure functions for an explicitly authorized batch backfill. Date is the
checkpoint observation time, not a reconstructed run end time. Projected
records are labelled Dot in the README and excluded from native per-round
performance totals. Multiple packets (e.g. split artifacts) are individually
recoverable references, not evidence of multiple independent trials.

The trusted coordinator must verify its repo/branch binding, packet and
current private branch head on readback before creating projection files.
For an existing directory: accept only an identical projection; stop if
any file conflicts. For a partial write: reconcile exact existing bytes
before continuing; do not overwrite. A changed README is refreshed only
from the current branch and only missing exact rows are inserted into its
appropriate table using `merge_pages` (conflicting rows block).
For v2 use the same module with `--project PROJECT plan-index`. Pass UTF-8
JSON on stdin with `index` (README text), `packets` (objects with key, file and
optional commit and at as for project-round) and `pages` (path to text for
each existing affected shard). The shard is round-index-XX.md where XX is
the first two lowercase hex digits of SHA-256 of the UTF-8 projection id.
Check the pinned tree for missing or unlisted pages. Apply the returned
path-to-text map with the projections. Never prepend rows to README v2.
On a changed base repeat the read and plan. Prefer one
verified private commit for the new files and index; re-read the committed
files and branch and compare before marking the projection complete.
This generates no public writes and leaves prior checkpoint packets intact.
The same procedure backfills historical packets without inventing session
metadata or modifying a native round.

On future regular archive sync, Codex validates the exact checkpoint
packet's canonical encoding, repository binding, content digest and artifact
digest, and verifies every projected file against that packet in the pinned
tree. Unchanged packet/projection identities require no repeated reads;
a missing or conflicting packet/file blocks the refresh. All such findings
remain unverified discovery hints and must be independently rechecked before
use as mathematical evidence. The projection alone grants no public
submission, verification or wider private access.

### Optional local structure index

A successful exact restore with a declared WST contract may additionally
index this one admitted checkpoint locally. An index failure never fails
the restore. To index an explicitly selected previously restored checkpoint
without restoring it again:

```shell
python -I -B -m lts_research.memory.dot_vault --project PROJECT index-structure --key SHA256 --target EXACT_TARGET --upstream EXACT_UPSTREAM --file vault/dot-connector/inbox/SHA256.json
```

The packet and actual restored artifact are rechecked; prepared outbox
or unadmitted inbox material is not indexed. The index contains only
bounded declared contract metadata and provenance. Queries from
`strategy preview --witness-query` or `--obstruction-atlas` require the
existing project Vault access; no remote reads, directory scan, projection
rewrite, verification verdict or delivery permission follows.


For a substantive new checkpoint with a real structural witness mechanism,
record a short optional WST v2 contract alongside the exact artifact.
An old untyped history may give no structural hits. Only explicitly selected
reviewed historical sources may receive new retrospective annotations as
separate records; preserve original byte hashes, exact scope and the actual
review, never edit original packets or represent an annotation as an old
contract. See the private structural recall guide for limits; no blanket
backfill or inferred proof status.
