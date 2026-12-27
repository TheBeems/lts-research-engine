# Private Vault v2 problem navigation

The two existing branches remain authoritative. `main` contains contribution
files and review metadata. `research-vault` contains original rounds,
checkpoint packets, supplements, and dated delivery evidence. Navigation is a
derived view, never another research store or a publication prerequisite.

## Read the problem first

On `research-vault`, start at `PROBLEMS.md`; select the whole problem's
`problems/<slug>/README.md`. Recent work, separately recorded independent core
results, exact native reviews, negative findings, Lean/public outcome evidence
and next checks link to the original private sources. The adjacent
`index.json` contains the complete projected evidence list and hashes. Use
`NOTES.md` for families with notes, ordered by the latest note date, and the
existing detailed round index for all attempts. The original paginated pages
stay where they were. If the previous generated PROBLEMS/NOTES root is
replaced, its exact bytes are retained in `PROBLEMS-legacy.md` or
`NOTES-legacy.md`. No original round, checkpoint, supplement or contribution
is relocated or deleted.

The single resolver `shared.identity` gives the normalized root and ordered
leaf components, including equivalent slash, dotted and Lean proof paths;
different hypotheses remain different. Slugs are deterministic and
path-safe. Mixed discovery parents/invalid or historical unrecognized
records are reported as unmapped, not silently attributed to an unrelated
problem. Exact source paths, SHA-256 and Git blob IDs are always retained in
the machine cards; optional notes are attached only to their exact parent.

A recorded local Lean pass, independent review, native review, GitHub merge
and explicit LTS acceptance are distinct. Negative results and reduction
hypotheses are scoped to the recorded leaf. No machine view establishes
whole-problem resolution, actual credit, or a live verdict. An unknown
measurement is not a failure or zero-quality result. Dot Evolve outcomes
appear only when actual immutable event records exist; a later public status
must link to the same recorded submitted head. Do not treat the display
counts as research productivity rankings.

Use `archive overview TARGET` to obtain a compact offline view from the
existing SQLite dossier, followed by `archive context TARGET`,
`archive lookup TARGET --full` or `archive find TARGET --all` for exact
scope, original sources and connections. The cache supplies its refs and
explicit unknown freshness; verify the current private/official sources
before acting. A connector-only Dot can open the same generated problem
page, then read the linked exact records through its approved connector.
If the page is absent or stale, use the original records or cached dossier.

## Native writers

When installed navigation is current, `shared.indexed_files` derives only
the affected family indexes plus the global directory and notes pages in
the same private atomic round archive. It retains the existing paginated
round register. The optional derived patch is verified with the normal
private proposal; an exact original-only proposal remains valid when the
overview is unavailable. Follow-up status evidence uses the same optional
incremental planner. Neither missing navigation nor failure to rebuild it
can hold the original checkpoint or public Lean submission.

`archive catalog` under existing detailed private archive permissions
rebuilds navigation from the already synchronized SQLite records,
research notes and selected supplements, not a fresh full raw download.
Only differing generated files are written. The existing detailed
catalogue remains under `PROBLEMS-detail.md` and `NOTES-detail.md`;
earlier paginated links/files are preserved. The main submission register
continues through the existing writer. If derived material is unavailable
or manual content conflicts, preserve it and report the need for a
pinned backfill.

## Connector-only / backfill (read-only plan)

A trusted coordinator verifies the selected repository is private, its
numeric ID and binding, and one exact `research-vault` commit. Read the
complete pinned tree, including pagination/truncation checks. Also pin
`main` if contribution metadata is included. It is not necessary to read
proof files, checkpoints, scripts, or raw transcripts for navigation.
The selected source objects are round `record.json`, bound
`research.json`, `updates/<sha>.json`, typed Dot observation event JSON,
and optional main `evidence/.../archive.json`. Report unmapped sources
without modifying them. Unverified Dot checkpoint projections remain
recorded claims, not fabricated independent review or Lean evidence.

Select `experiments/navigation-plan.json`:

- `vault: {"repo":"OWNER/lts-research-vault","id":123}`, `head` (exact
  40-hex history commit), `mainHead` (exact main commit or omitted; its
  coverage is unknown), and `mode: "backfill"`.
- `history` / `main`: map of selected repository-relative paths to
  `{"sha256":"<64-hex>","text":"<exact UTF-8 bytes>"}`. For large
  inventories, use `{"sha256":"<64-hex>","file":"experiments/snapshot/..."}`
  referencing an exact staged regular unlinked project file, instead of
  embedding the raw object. No arbitrary outside directory is accessed.
- `prior`: existing exact generated `README.md`, `PROBLEMS.md`,
  `NOTES.md`, any preserved legacy files, detail pages, and generated
  machine index files as needed, using the same object format. Include all
  existing generated filenames that may be replaced; the coordinator must
  verify absent paths against the pinned tree, not a failed lookup.
- `inventory`: optional full selected history path→Git-blob mapping
  (required for incremental). Backfill requires every object in it; the
  complete inventory is the coordinator's verified readback responsibility.

```sh
lts-research --project PROJECT archive navigation-plan experiments/navigation-plan.json --confirmed
```

This returns `applied: false`, the two pins, unmapped paths, root count and
the exact changed `files` to propose (text + SHA-256), with no network or
Vault writes. The manifest is bounded to 32 MiB; individual inputs/outputs
to 4 MiB. A staged-file inventory avoids a giant embedded packet. The
native pure function `problem_navigation.backfill(history_tree, main_tree,
read, repo)` accepts verified full path→Git-blob maps and a
`read(branch,path)` exact-bytes callback, processing source notes one at a
time; pass `None` for an unavailable main inventory.

For an incremental connector change, use `mode: "incremental"`, the
complete base selected-source `inventory`, prior global
`problems/index.json`, affected family machine indexes and relevant prior
navigation pages. `new` contains the exact newly projected record, bound
note, or typed outcome event (reports may accompany it). `history` need
only include additional exact source objects required for the affected
round; for a later Dot status include its parent observation and earlier
matching event objects. The content-pinned global directory detects
missing/stale prior coverage. If it cannot validate a complete increment,
the plan may report a stale or incomplete index; publish the original
research evidence normally, and use a pinned backfill for navigation.
A change to the prior main contribution archive is picked up by a
full/cache-based backfill, not invented during an incremental history
update. The fingerprint is of immutable source paths/blob IDs, not of the
current branch head: committing the generated files does not change it.

Before connector publication, verify the current history head still
equals the pinned head. Combine changed derived files with the intended
original archival projection and existing round-index patch in one private
proposal when possible. On collision or changed head, re-read and replan.
Confirm exact proposal paths and bytes (no deletions, no main edit from this
plan); after authorized squash verify all resulting hashes and that original
objects are unchanged. For large migrations, divide the derived patch into
bounded batches at verified successive heads, putting the global directory
and entry pages last. The engine PR and private generated migration are
separate changes. A plan is not a migration receipt, write authorization,
or a public submission gate.

## Rollback

Keep previous source snapshots and both original branches. A prior engine
can continue reading original rounds and the detailed index. Rebuilding
missing or stale navigation is a pure derivation; it never reconstructs
unrecorded proofs, verdicts or agent measurements.
