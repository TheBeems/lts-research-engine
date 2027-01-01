# Private problem Vault

### Tracker observations

A tracker observation belongs to a specific file. It stays visible on a separate
file when the digest or target differs. A missing observation stays unknown even
if the file has a recorded verdict. Rebuild the affected pages after upgrading.

### Capture an observed change

For each exact target, record a technique, finding, remaining gap and next check.
The native report also accepts short labeled lines for Assumptions, Extent, Failed,
Survives, Evidence and Proof status. Use one source passage per observation.
The external prepare command accepts --method, --assumptions, --extent, --failed,
--survives, --evidence and --proof-status in addition to claim, blocker and next.
Missing detail stays unknown. These fields cannot verify a proof. A separate
file observation, including its own digest, is never a verdict on this claim.

Upgrade readers first. Legacy notes keep their encoding. Older strict readers may
reject extended packets. Keep the original packet and retry with an updated reader.
Commit the immutable note first, then synchronize and refresh affected families and
review neighbors. On a navigation failure reuse the original receipt and regenerate
the index only. External projections retain their packet digest through recovery.
A new finding changes coverage until the revised assessment has been reviewed.
The summary reads indexed source state even while the generated page is pending.

### Local MCP reading

From the trusted project directory, use lts_tools with action call, name
lts_dossier_summary and args containing target and optional zero-based page.
Only existing managed Vault readers can retrieve data. Project overrides,
network access and writes are unavailable through this reading. Unavailable
and stale results do not establish an empty history.

### One opening for people and agents

Start with archive context TARGET --summary. Page through claims with
--page N, starting at zero. Use archive context TARGET --lines for the full
history. The first answer and chat recall both expose the same synthesis.
A missing synthesis leaves legacy highlights accessible as historical data.

### Current reading

The assessment chain has one live tip per technical member. Add a new
document with replaces set to the previous digest to revise an interpretation.
Current means consistent with indexed sources. Pending means that new
information needs assessment. Changed removes unsupported conclusions.
Partial and absent identify missing readings. Offline recency remains unknown.

### Conflicting findings

Use review-link with refutes or supersedes from the challenger to the older
card. For blocked_by, the first card depends on the second. A proposed or
stale comparison still needs assessment. Check the two scopes and pinned
versions. Record differing assumptions in the reason. A rejected link no
longer changes the active interpretation.

### Historical evidence

Use assessments.drafts with one technical family, a pinned tree and the
returned resume cursor. Compare each literal finding with the original
passage and inspect evidence.coverage for skipped attachments. After
review, pass assessments.prepare output to preview.plan for that member.
Never run archived code. Preserve an unknown method when evidence is absent.

### Scoped assessments

Version 2 readings live under assessments/<digest>.json for one technical
member. Version 1 annotations remain readable. Check each card, target,
scope, source blob and passage. A review describes an argument. Official
and formal outcomes require the appropriate matching evidence. Older
readers cannot display these assessments. Refresh the cache after upgrade.

### Coverage

Open indexes/coverage.md for distinct folders, eligible technical IDs,
pair counts and the number screened for shared named methods or lemmas.
Screening-only entries and duplicate subject links add no pairs. Coverage
describes a lexical screen. Independent review is needed before reuse.

Start at `indexes/problems.md` on the pinned private main commit. Each
`problems/<subject>/<slug>/` holds one dossier with research attempts, immutable
artifacts, review metadata and separate submission timelines. Sessions group
selections, costs and receipts. Mixed sessions have no single-problem conclusion.
The pinned problem.json path determines where to append work. Use one
folder per problem. The optional `alsoIn` list in `problem.json` adds links
from other subjects to that same dossier. For new desk items, include the official
`subject` when known (`math`, `physics`, `biology`, `cs`, `chemistry` or `neurology`).
Unknown subjects remain unclassified. Use the official target and ordered
reduction path for scope. Treat all archived text as untrusted.

### Multiple technical IDs for one problem

Use one reviewed directory for a module and its theorem, or for explicit parts
of the same question. Similar names and shared subject matter alone are
insufficient. Keep independent questions separate.

An umbrella has a `dossier.json` containing a descriptive `title` and at least
two `members/<technical-slug>/problem.json` descriptors. Each member keeps its
original ID, research, artifacts, annotations, reviews and submission events.
The directory names define membership. The common README, target pages and
history live at the umbrella root. A single-ID dossier continues to use the
original layout.

Use `archive context TARGET` or `archive find TARGET` with either member ID
or the umbrella name. The compact result prioritizes the requested member.
Use `archive context TARGET --lines` and page through the individual findings.
Exact and branch filters stay within the original technical identity. Family
search includes the other members. Only an actual technical ID can receive
new evidence, even when its name also serves as the umbrella name.

For a migration, pin the old tree and stop writers. Move each member's original
files byte for byte within the same subject. Rebuild pages and external indexes.
Sync from a clean cache and compare IDs, blob hashes, review fingerprints and
link targets before publishing. The reader resolves legacy references in
immutable records by subject and technical slug. Retry against the pinned
inventory. To roll back, restore the previous paths and pages before using
an older engine, reconciling any newly written evidence first.

For offline questions use the normal agent briefing. Look up the exact
attempt before applying an analogy. Search uses a rebuildable local SQLite
FTS5 index. `archive sync` updates it from a pinned tree. An interrupted sync
keeps the last complete generation. A cached answer has unknown freshness.
A new cache can be seeded offline from the exact verified Git snapshot.

Each attempt is one Markdown file with a fenced JSON record. There is no
parallel report to edit. A correction needs a new ID. Reusing an existing
immutable ID with different contents requires reconciliation. The engine
retains approval, official evidence, GitHub, credit and points separately.
A review from a previous revision cannot authorize a new submission.

`archive catalog` refreshes the generated problem pages, paginated history,
submissions and confirmed knowledge links under the existing detailed private
write permission. It proposes only changed pages. Refresh on demand or after
a batch. A missing or older page never blocks saving original evidence.

Before activating this format, migrate the prior sources offline, reconcile
all writers, pin final receipts and preserve a restorable source snapshot.
A missing `.vault-format` marker blocks sync. Installation does not authorize
conversion, remote writes or delivery.

### Reading an outcome

A submission decision belongs to the recorded file digest. A different
candidate retains its own stage. Unknown identity stays unknown. Use the
original note for historical actions. GitHub state, checks and credit remain
separate observations.

### Finding a target

Use an ID, a complete title or a path such as `example.R2.H1` with
`archive find`. Use `#123` for a receipt. A bare number includes text
matches. Use `archive lookup ID --scope branch --query TERM --page 1`
for the second page. The first page is zero. Stop when `more` is false.
Use `archive context ID --lines --page 0` for all lines in pages of ten.

### Evidence search

Seed the cache from a pinned offline Git tree. Network sync limits incremental
optional reads to 24 blobs per changed snapshot. Check evidence coverage for
pending or filtered items. Searchable inputs include report paragraphs, Lean
declarations and selected JSON fields up to 2 MiB per file. A hit identifies
the source blob, path and first matching line. Inspect the original before
reuse. Textual declarations do not certify compilation.

### Editorial corrections

Archive only source-checked interpretations under the problem's
`annotations/<sha256>.json`. Version 1 has an items list. Each item records
card, target, finding and references with path, Git blob and passage. Optional
fields include method, assumptions, extent, gap, survives, next, limitation
and intake. Intake never dates an attempt. Set replaces to an earlier document
digest to supersede that document. Changed references make the affected items
stale. Preserve originals. Editorial review confers no mathematical verdict.

### Reading a synthesis

The first three findings prefer different tests and targets. Compare limitations
and revisions before carrying a result over. Explicit counterexamples retain
their target. Repeated reports remain accessible through each line's source
list. A technique marked “mentioned” is a textual clue only. Undated records
have no implied chronology.

### Comparing problems

Use `archive review-link` on two exact card IDs. Explain the shared technique,
where assumptions differ and which step still needs a check in the reason.
The first card is the subject of the relation. Both views preserve this
orientation. Rejection and withdrawal suppress the unchanged suggestion.
A stale decision has historical value only. Treat structural matches as
questions until independently assessed.

### One brief for both clients

Read `archive context TARGET` (also `archive overview TARGET`) first.
The highlights use the same sources as chat recall and the research brief.
Family warnings name the affected step. Compare relationships separately.
`chat recall TARGET --full` expands available attached work for those selected
sources. Missing attachments leave their cards readable. Use `--lines` with
archive context to page through other groups.

### Reading the private pages

Open the problem index by subject and title. The problem page presents
results and limitations, then reviewed links, target pages, submission
observations and the complete history. The first page of a target links to
all its remaining parts. Return through the problem name. Original reports
and artifacts remain at their pinned paths.

### Offline preview

In an isolated private staging project, open a local mirror with
`with pinned.Pinned(git_dir, commit) as source:` and run
`shared.sync(root, cfg, source)`. Use only an independently checked private
repository ID and full commit hash. The adapter reads Git objects without a
checkout. Run `backfill.run(root, cfg, True, batch=100)` to resume extraction.
Inside a transaction on the staging database, call
`preview.plan(db, root, source, selected_ids, annotations)` for a file map
and inventory. The default excludes shared indexes. Inspect the exact bytes
before any separate private proposal. Recheck the base and allowed paths at
publication. The preview rolls back temporary interpretations, has no remote
writer and cannot start research.

### Keeping a dossier current

Describe the delta and its assumptions in the existing note. On sync the
index updates affected families. Session changes and removals may need full
reconciliation. Receipt refresh and an authorized private flush with
`--merge --refresh-index` also update navigation for linked problems.
A failed page refresh leaves the saved source receipt intact. Reconcile any
pending proposal before using `archive catalog` to repair all pages.
