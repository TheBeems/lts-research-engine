# Root-first proof maps

Sprint 11U and 11AA · Optional local bookkeeping. Use the verified project
interpreter with `-I -B -m lts_research --project PROJECT proof-map ACTION NAME`.
All writes read one UTF-8 JSON object from stdin (up to 1 MiB).
Choose a lowercase local name. No provider, agent, trial or lease starts.

1. `create grid` with `{"target":"grid","revision":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","statement":"Every cell has a label"}`.
2. `node grid --at 1` with `{"id":"edge","author":"alice","claim":"Boundary cells have labels","assumptions":"finite grid","status":"open"}`.
3. `show grid`, `show grid --at 1` and `history grid` read snapshots.
   Each write after creation requires the current version. A stale update fails.
   A node replaces the same ID. Use open, working, partial, blocked, candidate,
   refuted or superseded. Include a reason beyond open or working.
4. `revise` accepts the create fields for the same target. It starts an empty
   graph while retaining earlier versions for separate inspection.

Keep the private SQLite file in vault/proof-maps.sqlite. Snapshots and their
index commit together under a write lock. This trades disk space for exact
replay. Keep secrets out of records. No remote sync or official proof verdict
is implied. Roll back by retaining the database and stopping use of this CLI.

## Dependencies

Read `graph` for the current graph hash and bindings (exact statement and assumptions).
Write `route` with id, parent (root or node ID), output (parent binding),
inputs (node ID to binding object), op, author and bridge (argument from inputs
to output). AND needs all premises, OR needs any independently sufficient
premise, IMPLIES needs one. CASES needs all plus a coverage argument in
coverage. DEPENDS records context only. Routes with different IDs are alternatives.
Reusing a route ID replaces it. Reconnect stale bindings after node edits.

Write `review` with graph, kind (node or route), id, reviewer, decision
(accept or reject), evidence (private SHA-256) and rationale. Independently
check each candidate and bridge including case coverage, quantifiers and
witnesses. Names and evidence are local attestations. Latest decision applies.
Graph edits clear reviews. Read reviewed, remaining and via on `graph` for the
local result. A rejected direct argument does not refute a distinct derivation.
Use refuted status for a false claim. No Lean or official verdict is inferred.

## Existing evidence

Use `link` with round (YYYYMMDD-suffix), number (one-based), id,
binding (from graph) and work (canonical engine fingerprint of report.work).
Only a closed local chat round with the same target and revision is accepted.
Link an assignment once. The snapshot stores hashes and the validated
proofProgress observation, never the raw attachment. `progress` reports
captured observations without rereading files. Missing observations are
unknown. Reported closure is descriptive and cannot close graph nodes.
Changed bindings are listed as stale. Use history to inspect original links.

## Turn costs

`charge` takes turn (stable private SHA-256 of host thread and turn ID),
id and binding (one graph scope), role, model, effort, phase, input, cached,
output, reasoning and durationMs. Use null for unknown counters or model
settings. Send per-turn deltas only. Include all agents, retries and follow-ups.
Use root for shared work. Dedupe within this map revision by turn hash.
Phases are initial, follow-up, retry, review, synthesis and formalize.

`costs` reports captured turns, including stale work. Gross is input including
cache plus output including reasoning. Net excludes cache. The existing
standard rate card weights uncached, cached and output tokens separately.
One unit is one ten-millionth of an estimated credit. Stored estimates survive
rate changes. Partial sums cover priced turns only. Durations sum worker time,
which can exceed elapsed time. Never use these estimates as account readings,
authorization, or proof of complete host capture.

## Read-only dashboard

`dashboard` walks back from the theorem. Inspect gaps, outstanding claims,
bridges awaiting review and paths (including blocked alternatives). For OR,
any one sufficient input can discharge the route. No percentage or preferred
route is inferred. Costs cover all recorded work, including unused branches.

`receipt` records graph, source (local-lean or official-ci), artifact and
evidence (SHA-256 each), outcome (pass, fail or pending) and scope (text).
The latest report per artifact and channel is visible, older snapshots remain
readable. This is an offline transcription. The official field stays null.
Use the normal verifier workflow for authority. Graph edits invalidate receipts.

## Historical reconstruction

For a historical dossier (including a future Faber replay), freeze the
original theorem first. Prepare extracts locally, keeping exact source
locators and revisions. Never import secrets. `reconstruct` on an empty map
takes root (exact create object), sources (1–512) and routes (possibly empty).
Each source has sha256 (engine config.fingerprint of extract) and extract with

- root (the root binding from graph), type (vault, wiki, paper, lean, review or pr),
  ref (specific locator), revision (source version),
- id, claim and assumptions for the obligation,
- kind (lemma, family, witness, obstruction, counterexample or gap) and finding.

Routes use the route schema with children (node ID list) replacing inputs
and output. Distinguish family coverage from examples and keep incompatible
hypotheses under distinct IDs. A single locator may supply multiple nodes.
Use `inventory` to find different accounts of one claim, and `show` to audit
extracts. Hash checks establish consistency only. Every imported node starts
open. Originals stay untouched. No retrieval or proof search occurs.

## Independent gap assessment

Distribute only the packet and digest from `brief` in three separate contexts.
Ask mathematics, method and critic reviewers to select the gap with greatest
impact on the theorem and justify a discriminating test. Each privately
prepares digest, role, actor, gap, approach, obstruction, test, impact and
nonce (fresh random 32 bytes as lowercase hex). Keep the exact JSON.

1. Collect `seal` objects with digest, role, actor and commitment (engine
   config.fingerprint of that complete private response).
2. After all three are sealed, use `reveal` with each original response.
3. Read `panel` to compare gap choices, reasoning and objections. Review
   or graph changes retire the panel. No decision follows automatically.

Only the coordinator may access the database and raw snapshots. Separate
contexts and honest identity attribution are operator responsibilities.
Commitments bind submitted answers. They cannot prevent collusion.
