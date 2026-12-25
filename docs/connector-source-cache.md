# Exact connector source cache (11L)

The existing `prepare` source routes remain unchanged. When the Dot coordinator has authorized the existing GitHub connector and a complete local public Git-tree anchor, explicitly select the compare route **before** starting preparation:

```sh
lts-research --project <private-project> prepare --target <exact-LTS-ID> \
  --github-connector workspace/github-connector-<new-id> --compare-source-cache
```

The private mailbox must be a new, empty workspace directory, as for existing connector preparation. Do not combine this option with `--git-source-cache` or `--connector-check-prs`. It is default-off and does not authorize network access, research, Lean, publication, or a different provider. Honor the existing GitHub cooldown and authorization checks. Do not switch to a different route after a denial.

The engine authenticates the live main SHA through the connector, verifies the complete old Git tree against its exact commit, and obtains bounded forward comparisons. An authenticated comparison with 300 files may be capped. Before splitting, the engine checks that the remaining read budget covers complete commit metadata pages (up to 100 commits per page) and at least two segment comparisons and commit reads. It validates every page against the same exact forward pair and matches the first metadata page's capped paths, statuses, object SHAs and previous filenames to the original cap response (ignoring patch bodies). It requires a complete, unique, acyclic ahead-commit graph reachable backward from the new pin, and chooses a longest explicit ordered-parent path from the old anchor. Outside parent references are historical boundaries, not traversed. The path midpoint, never a chronological-list midpoint, determines the split; nested capped segments reuse its subpaths. Adjacent capped edges, missing paths, malformed/truncated pages and budget excess stop without fallback. Both segments must independently establish forward ancestry, reconstruct the exact authenticated commit/root, and agree with the planned endpoint parent order. Every reconstructed tree must reproduce the exact Git root, including modes and names; every new commit must reconstruct to the exact requested Git object SHA. Verified signed commits use their authenticated GitHub verification payload. Ordinary genuinely unsigned commits use exact tree, ordered parents, identities and timestamp instants. For messages shorter than 16 KiB the bounded search of modern numeric offsets (quarter-hour grid within ±14 hours plus explicitly supplied offsets) is unchanged. For messages from 16 KiB up to but excluding 256 KiB, only each authenticated explicit offset and canonical +0000/-0000 are tried (at most 18 candidate objects, including the two message representations). Only exact API message bytes or one terminal LF are considered. An unsigned result must match exactly one candidate object SHA; no signature is fabricated or claimed. Unsupported or unverifiable metadata, extra headers, unsupported offsets, messages at or beyond 256 KiB, unsupported signatures, nonregular changed paths, ambiguous changes, missing entries, divergent comparisons and hash mismatches fail closed. The route allows at most 18 reconstruction reads and depth 7. The first compare response may itself be oversized; this remains a hard stop, not a reason to retry another route. New paths assume ordinary nonexecutable files only, and the full root hash rejects any different mode. Raw main/Wiki source bytes must hash to the exact corresponding Git blob. Existing separately validated historical PR-head raw reads retain their pinned route.

The explicit comparison route also maintains a separate project-local public object CAS at `workspace/connector-blobs-v1.sqlite`. Only UTF-8 bytes of a source from an authenticated exact public tree and a permitted raw connector path may be retained, keyed by its verified Git blob SHA. Each lookup first checks the authorized revision and exact path-to-blob binding, the existing permission, capture deadline and shared cooldown, and rehashes the returned bytes. It does not cache source revisions or currentness, private drafts, other repositories, or separately validated PR-head historical source reads. A corrupt object, unavailable cache or refused connector read is terminal, never a cache miss or reason to switch routes. Valid objects larger than 16 MiB are returned without caching. SQLite transactions serialize writes and atomically retain at most 256 objects and 64 MiB of raw bytes (FIFO eviction); the database is capped at 96 MiB plus bounded rollback journal. This cache is optional for recovery and independent of the tree anchors. Absence incurs ordinary authorized raw reads; do not restore arbitrary third-party cache bytes. Fresh main, comparison, PR, desk, protocol, duplicate and final source checks are unchanged.

`workspace/connector-source-v1.sqlite` is a dedicated local **public** anchor database, not research history or a Vault. It stores only exact commit bytes, complete tree path/mode/object IDs and hashes, not proof blobs or private research. The cache retains at most the current, preceding and Wiki anchors; 64 MB expanded tree, 16 MB compressed tree, 1 MB commit and 96 MB database limits are checked. A stored anchor is read back and exact commit/root hashes are revalidated before use. Slot rotation is transactional and compare-and-set guarded; a failed write cannot replace a valid older anchor. The original local Git source/cache and comparison refs remain unchanged. The next round still obtains fresh main and duplicate evidence. If an exact older Wiki pin is unavailable, an authenticated forward comparison can use a retained earlier anchor. An authenticated behind response may exclude a too-new anchor; no transport or integrity denial permits trying another. If no valid older anchor exists, preparation stops without inventing bytes.

Connector transport, malformed evidence, budget, anchor corruption or source hash failures are sticky for the route. The optional-Wiki catch cannot downgrade a terminal failure into a prepared packet; prior-history handling cannot hide it before staging. Exact, valid changes that disqualify a mathematical scope remain ordinary scope disqualifications. Existing duplicate search, complete PR file comparison, Wiki source scope and final revision gates are retained; this acquisition route does not change automatic handoff or the Dot's separate exact-main delivery gate.

Offline synthetic tests cover exact trees, capped chains, corruption, durable rotation, restart, refusal latching, bounded storage and no staging on failed evidence. They do not establish live connector availability or official Lean acceptance.


For an operator-preselected registered mathematics leaf, the explicit `--desk-only` option keeps bounded Wiki guide, problem/frontier, failure and public ID lookups as unpinned advisory evidence without the expensive Wiki-to-Git comparison or importing unpinned declarations. It never activates as a fallback after a connector error. Exact desk/source checks remain mandatory; this mode is research-only pending truthful protocol reporting. See [explicit desk-only preparation](decisions/0015-problem-screening.md#explicit-desk-only-leaf-preparation). The default route remains unchanged.


### Historical main acquisition progress

An authenticated capped comparison can exhaust its unchanged 18-read budget after completing exact internal segments. When a verified main anchor is already retained, the explicit source-comparison route can checkpoint **one** historical intermediate, only after a verified segment of an authenticated explicit parent path towards the newly observed live main. The validated exact commit/tree and bounded compressed inventory are saved transactionally in a separate singleton progress table; main, previous and Wiki slots remain unchanged. The recognized v1 cache schema migrates to v2 only on a successful progress write. Historical progress is not an official anchor slot, current source, or Wiki pin.

A later separately authorized main acquisition verifies the retained base and stored intermediate, fresh base→progress ancestry and fresh progress→current main comparison, counting both requests within the original budget. A genuine authenticated behind relation may reject a newer checkpoint; divergence, denial, malformed metadata or hash disagreement ends acquisition without another route. A pin equal to the intermediate follows the ordinary exact retained-anchor route, not a shortcut. Only a fully reconstructed exact live revision can rotate main; progress is retired in the same transaction. Scope/Wiki comparisons never seed from the durable progress record. No new source fetch, retry loop, private proof, raw diff/patch, lease or publication authority is created.

This cache is still historical until live pin and all screening gates pass. Existing v1 public-anchor bundles recover the official three slots only. A progress-containing recovery bundle requires a separately verified progress-aware exporter/importer; do not label a three-slot bundle as complete progress recovery.

### Reusing historical split metadata

A completed exact capped-comparison plan can also retain one bounded historical
DAG in the separate `workspace/connector-source-v1.sqlite.plan.sqlite` sidecar.
This is a planning hint, not an anchor, authorized source revision, private
research record, or proof of current ancestry. It contains only the public
commit IDs/ordered parent IDs, exact planned path, retained-base/start/goal,
first commit and digest of the capped change metadata. The complete DAG and
derived path are revalidated on readback; one singleton record, at most 1,400
commits and 32 parents each, 2 MB canonical metadata and 4 MB database are
bounded. CAS prevents an older run from overwriting a newer plan. The current
anchor database, including its independent progress schema, is unchanged.

An explicit main acquisition still authenticates the current main and retained
base ancestry on each new run. If a valid previous plan covers the current
historical checkpoint and same goal, its path suffix can supply pivot choices
without fetching the same complete metadata pages. At the original pair, live
ahead count, first commit and capped change digest must agree. If main advanced,
the old goal may be a historical waypoint only after separately authenticating
that old-goal-to-current-main relation; every waypoint segment still needs its
own fresh exact forward compare, authenticated commit and complete tree hash.
Only a verified behind relation excludes a too-new goal; any divergence,
denial, malformed comparison, corruption or mismatch stops. Each request
counts against the unchanged 18-read budget and each split retains the depth
limit. A waypoint is never authorized for direct source/Wiki use. Advancing the
official main makes the old-base hint stale; a later complete plan replaces it
by CAS. A stored plan is never reused for Wiki or arbitrary source acquisition.

The sidecar is intended only for trusted engine-generated local cache bytes.
A locally coherent rewrite does not authenticate remote ancestry: fabricated
pivots can trigger a bounded request to the fixed public connector, but an
unknown or refused pair stops without fallback, progress or staging. Do not
import arbitrary third-party plan files.

The sidecar is optional for recovery, but must be separately backed up and
restored if retaining planning savings across a cloud reset. Keep it outside
private research artifacts and validate the singleton plan with the exact
engine before/after an exact byte copy. Existing 3-slot/progress archive
recovery remains valid without it; absence merely requires normal complete
replanning on a later authorized run, not weaker checks. Synthetic tests cover
same-goal and moved-goal reuse, fewer metadata reads, corrupt or coherently
rewritten plans, changed comparison metadata, CAS and strict authorization.
Live availability and official verification remain separate.

### Exact source scope under a moving main (private research only)

For the already explicit `--desk-only --compare-source-cache` original
registered leaf route, a changed global main may be irrelevant to the exact
mathematical target. This is not a new source route or a public delivery
option. The original captured revision P, Graph, complete inventory, desk
board labels and capture timestamp remain unchanged. Strict same-pin captures
and older strict private packets without an observed-main field remain valid
under their original freshness checks.

If main changed, the engine rechecks the same reviewed guide identity
(including actual prompt labels), exact target registration and clear live
status, all ancestor open status and exact boards, and the complete scoped PR
inventory once. Any change, positive conflict, failure or timeout stops;
nothing is treated as empty or retried by this path. The engine then observes
the final immutable Q and verifies a complete authenticated forward P→Q
comparison and both exact Git trees using the selected connector. No second
tip equality is asserted after this immutable scope check and no further live
coordination reads occur. The original 300-second capture deadline is never
reset. The source and all checks are historical observations through Q, not
claims that a globally moving main is still current.

The full root file inventory and transitive registered dependency blob IDs
must agree, including exact unique normalized Lean module names at both pins.
New dash/underscore aliases, changed references named in the original definitions,
bare aggregate or unsupported registered imports without explicit closure,
positive descendant evidence, target/ancestor proof files, changed relevant
source, shared files (including documentation), nonregular/mode-changing
paths, malformed or incomplete comparisons fail closed. Catalogue leaves
additionally require the unchanged exact catalogue blob and immutable
formal-conjectures revision, complete included/omitted root reduction partition
and exact dependency binding. No omitted branch becomes proved. Unrelated
ordinary problem changes alone may qualify.

The packet and public context share a bounded `scopeReceipt` binding P, Q,
observation/check times, root/dependency/alias and declaration-binding
digests, exact guide identity, unchanged pinned duplicate inventory and desk
evidence. The complete diff digest is a trusted exact-capture attestation,
not independent remote authentication reproducible from packet fields alone.
This private provenance never grants source-currentness, lease/attempt,
checker or publication authority. Existing `researchOnly` and desk-only
delivery holds remain; a real submission requires separately fresh complete
exact-current source and all existing authorized delivery checks. No new
claim, report or public effect is performed by this scope check.
