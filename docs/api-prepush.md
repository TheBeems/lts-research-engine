# Live API topology gate for a new individual Lean addition

The user's local delivery policy now supports an authenticated GitHub API
verification of **new individual math Lean additions** as an alternative
to the local Git-object pre-push topology check. This is not a change to
LTS's official checker or external protocol. The original local
`lts-delivery.mjs pre-push` route remains valid, and is still required
for the previously supported local route and repairs. Diverged/modified
repair branches, other domains, batches, file mode changes and unsafe
or incomplete evidence are not supported by this new gate.

The older `delivery remote-evidence PACKET --confirmed` remains an
offline *advisory*. A caller-supplied capture, edited JSON, old result,
or digest alone never satisfies the new gate. Only the actual live
`api-prepush` operation on an authorized authenticated GitHub host can
produce its topology result. There is no automatic fallback after rate
limits or unavailable access, no credential export, and no public write.

## Standalone for a trusted Dot coordinator

On the authenticated host (for example the authorized local gh/WSL
environment), use a small private engine project with the existing
GitHub evidence read permission. No native metered research session or
prospective attempt journal is invented or needed for topology checking.
Place the exact independently reviewed Lean file and a project-local
`experiments/spec.json`:

```json
{
  "origin": "original",
  "owner": "OWNER",
  "branch": "lts-proof-EXACT_TOPIC",
  "head": "<40-hex staged topic commit>",
  "path": "reductions/EXACT_LEAF.R1.lean",
  "file": "proofs/EXACT_LEAF.R1.lean",
  "sha256": "<64-hex independently reviewed exact candidate bytes>"
}
```

The file's basename must match the upstream contribution. Stage only
the separately authorized exact candidate to the holder's verified
fork branch by the documented official manual route; the engine
topology gate does not stage/create refs itself. Select the exact
screened **topic base** and target:

```sh
lts-research --project PROJECT delivery api-prepush experiments/spec.json \
  --base EXACT_SCREENED_TOPIC_BASE_SHA --target extra/ROOT/R1/H2
```

A qualified dotted leaf is also accepted and normalized to the same
ordered R/H lineage (with exact-case root). Add
`--dependency reductions/EXACT_OTHER_FILE.lean` for a known additional
registered import path if a fresh targeted source comparison requires
it. No dependency path is assumed valid just because it was supplied.

The command uses only bounded authenticated official REST GETs through
the already authorized gh host and shared GitHub cooldown. It verifies
actual authenticated holder identity, exact public upstream/fork
repository IDs and parent, writable fork permission, exact topic/ref,
complete ahead comparison from the screened immutable topic base,
1–100 linear single-parent outgoing commits with exactly one Lean path,
regular mode 100644, complete raw textual changes, all intermediate
blob hashes, and final remote Git blob bytes identical to the locally
reviewed SHA-256. All raw response media, pagination, hunk-count and
content-integrity checks use the same strict verifier as the advisory.
The actual authenticated immutable compare may carry a sole GitHub
`rel="first"` pointer to the very same requested first page. Only that
exact API host, named or verified numeric repository identity, commit pair
and page query are allowed; the pointer is not followed and all compare
cardinality/file checks still apply. Multiple Link headers, any other
relation, other request types or redirects remain unconfirmed.
The holder and topic head are rechecked; a pre-existing branch PR
requires reconciliation. Headers and raw response bodies are never
emitted or persisted; only selected metadata and response digests bind
the evidence capture. No alternate identity or token is requested.

## Current main can advance

The topic's immutable base is not required to stay equal to the latest
global main at every read. If the gate observes a newer main Q, compare
**Q to the exact topic head**, verifying that the original screened
base is still their merge base and that only the exact same single-file
outgoing addition and ordered commits remain. This is a bounded
topic comparison, not the potentially huge diff from base to Q.

For that observed Q, the targeted guard checks candidate and all exact
ancestor proof paths are absent, the root statement and ordered ancestor
reductions have unchanged content, and the reachable registered
prerequisite/import files have identical exact Git blob IDs and base
source bytes. For the registered modules in this scope, verify uniqueness against each
revision's complete flat `reductions` or `statements` subtree using the
shared module normalization (for example, filenames with underscores
and dots can collide). Reject a new reduction or statement whose
normalized module already exists. Exact selected contents or an
incomplete search index cannot establish the absence of aliases.

### Compact complete registry evidence

The authenticated current commit and canonical root tree still bind
each registry subtree SHA. The capture now retains complete flat tree
objects by immutable SHA, independently of the requested alias
projection, in the project's `workspace/registry-trees-v1/` directory.
Only canonical binary Git tree bytes (public names, modes, object IDs)
are cached, not raw API response bodies, headers, tokens or private
research. Each disk load checks the bounded representation, all
entries, canonical ordering and the exact Git tree SHA. The cache is
expendable, retains a small set of recent objects and is not itself
authorization or a statement/PR verdict. A malformed or mismatched
object is unconfirmed. If cache persistence alone is unavailable
after a valid proof, the current proof remains usable in memory and
its persistence status is explicitly reported.

Existing exact tree objects in the project's bare source cache may
be imported locally by their bound SHA, with lazy fetching and Git
protocols disabled; no fetch or clone is attempted as a fallback.
For two authenticated root bindings with different registry SHAs,
when a complete earlier object is already available, use the bounded
authenticated forward comparison as a change proposal for that flat
registry. Apply its explicit regular file adds, modifications and
removals, retaining old modes where applicable, then recompute the
complete resulting canonical tree SHA. Only equality with the newer
authenticated root entry proves completeness. Omitted paths, aliases,
mode changes, unsupported nested/renamed paths, malformed comparison,
or any mismatch remain unconfirmed; do not treat the changed-file
list as a completeness oracle. Do not automatically try another
route after a comparison failure, denial or unavailable read.

Select complete acquisition *before* an unsuitable comparison when
the already authenticated current-main/topic topology reports more
than 100 intervening commits. A trusted pre-claim coordinator without
topic topology can select `Capture(..., registry_acquisition="full")`
before any registry comparison; immutable cache hits still win. A
successful, structurally valid forward compare whose complete commit
page reports exactly the documented 300-file cap also selects one
full SHA-bound acquisition without attempting reconstruction. The cap
is never proof of alias absence; malformed cap evidence, incomplete
commit pages and actual read failures still stop without a second
request. The full proof records the acquisition reason separately.
The same `Capture.tree(..., large=True)` boundary is used by the
trusted pre-claim source screen and the live API topology gate.

If no verified complete object or earlier bound delta anchor is
available, a cold authenticated nonrecursive full registry tree read
is still necessary. It is a single bounded request (up to 90 seconds
within the existing capture expiry and cooldown; response limit 64
MiB), not a repeated retry. A genuinely truncated, oversized or
unavailable read remains unconfirmed. Subsequent captures with the
same immutable subtree SHA re-use the verified local object instead
of downloading it again; unrelated main advances that preserve the
registry SHA do not require a full registry read. This changes
acquisition cost, not the alias proof, exact scoped dependency
closure or independent live source/duplicate/STOP checks.

It also checks checker/guard files
(`tools/check.sh`, `tools/lint.py`, `tools/oma_stage.lean`,
`tools/oma_guard.lean`). If catalogue metadata changed, use a bounded
hash-verified raw read of each pinned catalogue, comparing only the
exact relevant root entry (or the absence of a catalogue entry for
registered extras) and Formal Conjectures revision pin. Unrelated
catalogue entries do not block that proof of compatibility. The raw
catalogue limit is 16 MiB and the registered source closure limit is
48 exact files. A missing, changed, ambiguous or unresolvable
dependency is not cleared; re-screen/review that precise source or
restage on an appropriate reviewed base. Unknown custom imports and
unsupported source responses are not silently treated as stable.

If Q equals the reviewed topic base, the result explicitly labels the
scope as same-base topology only. The trusted coordinator's actual
fresh target/source/collision screen remains necessary. Source identity
on advancing main is at the immutable observed Q; the gate does not
pretend Q will be the live head forever after a successful capture.
There is no claim of global repository immutability or exhaustive
public PR search from the topology result.

## What the result means

A successful actual live operation returns `status: api-topology-verified`,
`topologyVerified: true`, method `authenticated-github-api-v1`, exact
base/head, candidate path/SHA and Git blob, repository/fork identities,
ordered commits, scope checked main, capture digest and receipt expiry. Local registry proof methods and their
separate digest distinguish hash-verified cached/local/reconstructed evidence
from actual authenticated full-tree GETs.
It explicitly says `publicAuthorized: false`, `submitted: false`,
`localGitPrepushPerformed: false` and
`requiresIndependentReviewLeanLeaseDuplicateWorkflow: true`.
It is the supported API topology proof, not a relabelled advisory or
an invented local Git receipt.

The coordinator still must establish the actual independent review,
private archive, Lean/statement guard and official mathematical check
where applicable, correct current exact target and prerequisites, fresh
complete indexed competing PR search (including batches and history),
workflow policy, protocol and a live real lease/STOP/authorization
before the PR (or the separately verified, explicitly chosen documented desk-busy exception below). If main has advanced since the checked pin, refresh
**those targeted source/target/collision/duplicate checks** immediately
before creating the PR, not an unconditional global-SHA stability
requirement. If the exact topic or candidate changes, or the
five-minute receipt expires, run the live topology gate again. Do not
fabricate approval, checker/verdict or registration, or infer success
from the verified branch. The actual official PR, attribution,
registration, verdict and release remain separately tracked operations.

## Existing complete handoff integration

Where actual native handoff review, screen and archive evidence exist,
choose the new route explicitly:

```sh
lts-research --project PROJECT delivery prepare SPEC EVIDENCE --api-topology
```

Optionally pass `--api-dependency EXACT_REGISTERED_PATH`. The existing
handoff verifies saved public permission, exact target, independent
review, source screen, scoped reduction and duplicate inventory, archive
where connected, current lease and protocol/STOP/workflow checks. The
live API gate runs afresh in that same operation; no supplied topology
JSON is accepted as its output. On a compatible main advance, the
existing scoped PR indexed search is refreshed for the exact target
and proposed contribution and the fork head/branch state rechecked.
The scoped shortlist uses bounded GraphQL alias groups and reuses complete in-response file lists. It reads complete REST file pages for longer lists and renames, and refreshes every PR identity after collection. An incomplete search, refused read, missing identity, changed base/head or incomplete file list still prevents delivery. The exhaustive inventory retains its separate GraphQL traversal.
The verified topology summary is stored in the same existing delivery
job only after the handoff checks. The result does not create a PR.
The authorized lead still performs the actual operation and reconciles
the real receipt; do not use a stored job as authorization to retry.
Default `delivery prepare`, native automatic staging behavior, and
repair/local Git pre-push remain unchanged. The separate offline
prospective/research-only path remains held until its own protocol and
authority requirements are satisfied.


## Documented HTTP 503 busy exception (manual named math step only)

The assignment-only JSON `steps_paused` HTTP 503 is **not** a qualifying busy
response. It pauses new assignments while the solved-step list is renewed.
Follow the [assignment pause policy](decisions/0024-native-chat.md#temporary-assignment-pause);
do not use pause status as a lease substitute or to bypass the actual proof checks.

Current official [join.txt](https://lefttosolve.com/join.txt) explicitly says
that a checked proof may be filed when the desk answers **503 (busy)**, with
`Lease: none` in the manual PR attribution. The maintainer confirmed to the
user that the direct exact named-desk HTTP 503 with the specific plain
Cloudflare 1102 response also falls under this exception. This is not
permission to ignore other Cloudflare errors or access/rate restrictions.

Opt in only for an exact existing named math step and one newly added proof
or reduction, with an already independently reviewed and locally imported
OMA-guard-checked exact file. The trusted manual coordinator observes a
genuine direct named request on the ordinary authorized route after its
existing source, duplicate, desk and STOP checks. The accepted response
shapes are **only** HTTP 503 with either:

- origin JSON (`application/json` or `application/problem+json`) explicitly
  reporting `"error":"busy"` without contradictory or owner-action flags; or
- `text/plain` with the exact observed 17 UTF-8 bytes
  `error code: 1102
` (one LF, no CR).

Capture the actual response headers and exact bounded UTF-8 body, not a
reconstructed response. No redirect, challenge, other edge refusal,
rate restriction, unknown HTML, owner action, missing/uncertain response,
pending/settled/held step, competing claimant or STOP is allowed. The
actual selected header values must be captured; old responses without
headers cannot be reconstructed into this evidence.

The standard is **wait at least 120 seconds, retry exactly once**, respecting
a later valid first-response HTTP Retry-After (seconds or HTTP date). This
uses the private project's persisted one-shot retry budget, rather than a
sleep loop, resettable counter, or a second request to manufacture evidence.
A real lease on either request takes priority and follows the ordinary
lease workflow. If the sole retry does not independently qualify as busy, the exception
stops; never issue another retry here.

### First direct response and due time

Save a private project JSON packet in `experiments/` or `reports/`:

- `version: 2`, exact `owner`, `agent`, `model`, canonical qualified
  `target`, exact upstream `path`, project-relative Lean `file`, exact
  `sha256`; `review` is the existing exact independent review object.
- `response`: `method: "GET"`, exact `requestedUrl` and `finalUrl`
  (equal), actual integer `observedAt` epoch seconds, actual `status: 503`,
  `contentType`, exact UTF-8 `body` and `bodySha256`,
  `headersCaptured: true` only with actual header capture, selected actual
  `retryAfter`, `location`, `cfMitigated` (each null only if absent).
  The direct URL is `https://lefttosolve.com/api/desk/next` with the exact
  `handle`, `agent`, `model`, `problem=<exact dotted step target>` and
  either the documented manual `kind=open` or `kind=step&exact=1`.
  No generic next, force or extra query parameters.
- `lean`: project-relative `receiptFile`, `receiptSha256`,
  `guardedFile`, `guardedSha256`, `bindingReviewed: true` only after
  an actual independent audit of the official imported guard binding.
  The actual isolated checker must exit zero, with exact source/readback
  and `OMA guard: ok`, explicit standard-only axiom audit and no error or
  sorry diagnostic. Include project-relative `lintFile` and exact
  `lintSha256` for the official full lint receipt with the exact path.
- `archive`: project-relative exact private ZIP `file`, its `sha256`,
  and `member` containing the exact review-approved candidate bytes.
  This validates previously retained evidence; it is not a new Vault store.

```sh
lts-research --project PROJECT delivery desk-busy-first experiments/busy-first.json --confirmed
```

This checks the exact first response and local proof/archive evidence,
current official join instructions and exact open step, complete empty
desk team/STOP/brief evidence and authenticated GitHub holder. It stores
a candidate-bound one-shot retry budget, response digest and due time,
without publishing, acquiring a lease or implying public authorization.
Changing the review or first response does not reset this budget.

### Sole actual retry

After the reported due time, and after the coordinator rechecks the
ordinary authorized exact named request preconditions, run:

```sh
lts-research --project PROJECT delivery desk-busy-retry experiments/busy-first.json --confirmed --authorized
```

Before the due time this returns only a local wait result. When due it
checks the current exact private candidate, protocol and live step/STOP,
holder and explicit user/public authority, then atomically commits one
retry intent. The result includes the original exact GET URL and a local
`retryIntent`, not a lease. Dispatch that exact URL once through the
existing authorized direct coordinator transport with redirects disabled
and capture the actual response and headers. No retry loop, sleep,
automatic claim, or other provider is involved. Re-reading or re-invoking
the command cannot reissue the intent. A lost response is unresolved;
do not send another request to manufacture evidence.

If the second request returns an actual valid lease, use the ordinary
lease workflow and do not create a busy exception packet containing its
credential. The retry intent is already consumed. Other outcomes stop
this exception. For a second actual busy response, copy the original
packet to a new private JSON file, add `retryIntent` from the committed
intent and `retryResponse` with the same response schema and actual
second observation. The exact request URL must match the first. Both actual responses must
qualify independently; the classified busy type may differ (origin busy
then affirmed 1102, or vice versa). Verify it:

```sh
lts-research --project PROJECT delivery desk-busy experiments/busy-final.json --confirmed
```

The journal binds the second outcome to the issued intent. A different or
unconfirmed response cannot replace a recorded outcome. There is no
further desk retry even when the second response includes Retry-After.
This command is a **coordinator-observed attribution check**, not a
transport attestation, live acquisition, public grant, PR operation or
substitute for API topology. The same exact verified final observation
may be rechecked within its freshness window, without reissuing a request.
The result contains only selected digests, exact attribution and the
second observation's short freshness window, not raw HTTP response,
secrets, a fictitious lease ID or expiry.

### Authorized individual PR

For the native handoff that already has the full existing screened,
reviewed, archived and authorized evidence, set `deskBusy` to the same
final packet, **omit** `leaseUntil`, retain actual `observedAt`,
`deskClear`, `stop`, `protocolCurrent` and `workflowSafe`, then explicitly
choose:

```sh
lts-research --project PROJECT delivery prepare SPEC EVIDENCE --api-topology --desk-busy
```

Ordinary lease evidence, automatic native scheduling, prospective, repair,
local pre-push and other domains are unchanged. Automatic paths which do
not have the independently checked manual two-observation evidence must
not silently use this exception. The manual API handoff still runs actual
fresh source/topology/collision/duplicate checks, verifies holder identity
and refuses stale or conflicting evidence. No beat/release can occur for
a nonexistent lease. Use `Lease: none` only for the fully verified exception,
retain the real Agent/Model, and reconcile the exact official PR/receipt
and evaluation attempt.
