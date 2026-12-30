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

## Offline pilot protocol

Use `plan` once per completed panel. Supply digest, gap (one nominated by
the panel), why, lead, reviewer (fresh), capacity including lead and reviewer,
now and deadline (positive epoch seconds), budget and reserve (integer gross
tokens), stop (boolean), and workers (two or three objects with actor, method,
deliverable and limit). Allocate distinct methods. Keep synthesis room beyond
worker limits and reserve. Send each worker only its question and inputs.

Read `pilot` after each step. `synthesize` twice as lead. Supply actor, now,
spent (cumulative gross tokens), stop, inputs (actor to distinct report
hash), structure, witnesses, compatibility, argument and gaps (list).
First identify common structure and unresolved interfaces. Then incorporate
targeted results and include previous (first draft digest). `challenge` takes
actor, now, spent, stop, draft (second digest), attack, evidence (SHA-256)
and verdict (gap, refuted or survived). Require a fresh attempt to break
the composition. Only a surviving gap-free draft becomes a candidate for
separate formalization. Graph or review changes retire the plan.

`halt` takes a reason. STOP, deadline, budget exhaustion or encroaching on
the reserve during synthesis ends planning. Time and totals are supplied
observations. Per-worker limits are assignments, enforced by the host.
This offline record does not supervise live work, dispatch or authorize Lean.

## Skill assessment

Read `rubric` for registered methods and checks. GLN and CFSG are reference
tags. WST maps to lts-witness-preservation and ATG to lts-arithmetic-tensor.
Use `rate` with id, binding and assessment. Include method, actor, reviewer,
applicable, recognized, selected, performed, correct, useful, mode (explicit,
implicit, absent or unknown), evidence (digest), reason and effect. Booleans
may be null. Use independent reviewers, one assessment per reviewer, actor,
method and exact obligation. Review actual mathematical work and record
harm or avoidable effort in effect. A skill name or invocation is insufficient.

The ordinal anchors are missed (0), recognized (1), selected (2), attempted
incorrectly (3), correct without demonstrated benefit (4) and correct with
demonstrated benefit (5). Implicit execution can qualify with evidence.
Unknown stages stay null. For inapplicable or uncertain opportunities use
null stages and unknown mode. `ratings` reports distributions and measured
denominators per stage. Counts are reviews, including disagreements, and
cannot be treated as independent runs or automatic training decisions.

## Blinded retrospective

Use `proof-study ACTION NAME` with the same storage and version rules as
proof-map, in a separate namespace. Freeze the candidate manifest before
viewing results. Choose an independent seed in advance. Keep inputs locally.

- `sample` takes seed (SHA-256) and candidates. Each has question (the create
  object, public and available at intake), source (private assignment digest),
  actor, eligible, reason, sanitized and original (commitment below). Verify
  question text and use canonical target names. Only eligible, sanitized,
  distinct targets can enter. First 12 by fingerprint of [seed, source] win.
- Give independent readers only individual `questions` packets. Never grant
  access to the project, later material, the lead decision or the coordinator
  report. Sanitization and temporal eligibility require human review.
- `predict` freezes case, digest, reviewer, method (or null), reason and test.
- After all twelve, `disclose` takes case, original and assessment (rubric).
  Original is the exact precommitted object containing source, method or
  null, work digest and random 32-byte hex nonce. Commit with the engine
  fingerprint. Assess the predicted method on the original work, falling
  back to the historical method for abstentions. When both abstain use null.
- `comparison` is coordinator-only. Inspect exclusions, pending cases,
  agreement and quality separately. Preserve the raw manifest externally
  for replay. No outcome retrieval, model calls or policy promotion.

## Prospective comparisons

Use a separate `proof-study` name and `register` before intake. Freeze seed
(SHA-256), primary (reviewed-gap, verified-root or correct-method), pairs
(5–500), seen (historical target names), contrast (factor, control and
candidate IDs), controls and strata. Controls contain configuration and
intake policy hashes, lead and reviewer IDs, maxTokens and maxSeconds.
Strata map IDs to family, task, gap and difficulty (A, B or C). Specify
definitions and ordering before allocating. Keep the seed and allocations
away from intake selectors. Check unseen status against external history.

`enroll` takes question (exact create object), stratum, round (local ID),
intake (case digest) and fresh=true. Always enroll in the frozen order.
`design` shows the immutable protocol, assignments and subsequent observations.
Within stratum each successive pair receives both arms in seeded order.
Whole roots including reduction aliases are reserved across studies in this
database, including prior replay samples. Keep the database for audit.

`observe` once with target, assignment digest, controls (fingerprint of used
controls), treatment ID, seconds, tokens, reviewer, evidence digest, success
(boolean) and deviation (reason or null). Use null for unknown measurements,
reviewer, evidence or outcome. Preserve deviations against the assigned arm.
`analysis` counts attrition, matched pairs and outcomes. Completion counts
recorded rows. Only complete comparable pairs enter outcome totals. This
is descriptive and requires independent checks of the supplied evidence.

## Isolated pilot designs

Use `proof-study preset` in place of register. Keep seed, primary, seen,
controls and strata. Supply mix=fixed, otherTrials=[] and one test. The
engine chooses pair count and contrast. No live trial configuration changes.

| test | Control | Candidate | Pairs |
| --- | --- | --- | ---: |
| reducer | normal role selection | early Reducer only | 8 |
| bc | enhanced lead B | same lead plus independent Strategist C | 4 |
| targeted | free specialist brief | same specialist with gap-directed brief | 8 |

B/C requires mode=adaptive, an advisor (model, reasoningEffort,
allowOpeningPlan) and baseline rows. Supply five distinct comparable roots
over at least two rounds per planned stratum. Each row takes target, round,
controls fingerprint, evidence hash, stratum, usable=true, advised=false,
trial=false. Baseline roots are excluded from allocation. Eligibility uses
the existing strategy phase, signal and time allowance. B and C are arms,
independent of the difficulty labels.

Include context at enrollment with mix=fixed, otherTrials=[], phase
(opening or blocker), signal ID, available=true and opportunity digest.
Reducer timing starts at opening. Freeze actual settings, question,
specialist availability and the opportunity before seeing the arm.
During observe keep treatment set to the assigned ID. Include delivery
with otherTrials=[] and the following fields for the actual intervention.

- Reducer uses earlyReducer (boolean).
- B/C uses enhancedLead=true and advisor (null or the frozen advisor).
- Brief comparison uses targeted (boolean).

Unknown delivery (null) and protocol deviations remain visible as attrition.
A full matched pilot becomes readyForReview only. Review evidence, costs,
confounders and dissent before proposing changes. No replacements, automatic
policy changes, live research, external checks or distribution are triggered.
