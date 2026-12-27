# Observe and Evolve for Dot-coordinated rounds

This is an optional **measurement adapter**, not a second research engine or
an authorization route. It uses the selected project's existing writable
private Vault and Observe or Evolve setting (`observer observe` or `observer
evolve`). When learning is off or storage is not writable, status is disabled
and all other Dot-observer commands reject without opening the event ledger.
Native Codex observation, selection, instruction trials, permissions, STOP,
verification and submission gates are unchanged. The Dot's real coordinator
still controls and cancels agents, handles authenticated connectors and decides
whether a result is ready for independent review and the official LTS route.

## 1. Freeze the real round before work

Work in the trusted private project. Do not use this interface to simulate a
live round or open a lease. After the normal authorization and exact target
screen, the coordinator obtains a stable 24-hex ID with:

    lts-research --project PROJECT dot-observer new-id

Reuse this ID throughout the round and recovery. Write one small project-relative
`experiments/dot-round-start.json` using the **actual** start Unix timestamp
(UTC whole seconds), exact public problem target, pinned public source revision,
engine commit, actual configured profile and workload labels. Example schema
(values are illustrative, not observations):

```json
{
  "version": 1, "id": "111111111111111111111111",
  "target": "catalogue/example.R1.H2", "family": "graph-theory",
  "upstream": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "engine": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "started": 1800000000, "profile": "research-five", "kind": "step",
  "difficulty": null, "budgetSeconds": 900,
  "method": "quick-wins", "selectionPolicy": "shadow", "experiment": null,
  "dotSession": null
}
```

    lts-research --project PROJECT dot-observer begin experiments/dot-round-start.json

An identical retry is idempotent. A changed start for the same ID is a conflict.
If this round actually used the existing `dot open` ledger, optionally include
its real 32-hex `dotSession` from the trial. The local engine checks its target
and revision; external or historically unknown admissions omit it or use null.
`selectionPolicy` is only `lead` or `shadow`. Shadow means independent advice
for human/coordinator comparison, never automatic skill selection or changes
to the work, proof, or publication authorization. `family` is the mathematical
workload class chosen before work; an exact root is independently derived from
the target, so different leaves of one problem are not independent roots.

## 2. Close actual measured work

When agents have really stopped, write `experiments/dot-round-close.json`
with the matching ID, actual end timestamp, actual participants only (slots
are local ordinal labels, not handles or agent IDs), and actual observations.
`researchSeconds` and `infraSeconds` are non-overlapping portions of elapsed
round time; leave unmeasured portions null. Never assume elapsed time is all
research or assign zero for unknown tokens. `tokens` is actual gross tokens
or null. Each known skill version is a SHA-256 of the exact skill content.
`recommended`, `chosen` and `used` are separate lists for each observed role;
null is unknown, `[]` is known empty. For Shadow, record advice for the relevant
role in `recommended` and the lead's own choice in `chosen`. Only record a skill
in `used` when the coordinator actually observed its use. Read advice does not
imply a skill was chosen or used. `agents: null` means the actual roster was
unavailable. Do not fill it from intended settings.

```json
{
  "version": 1, "id": "111111111111111111111111", "ended": 1800000060,
  "outcome": "completed", "researchSeconds": 40, "infraSeconds": 10,
  "tokens": null,
  "agents": [
    {"slot": 0, "role": "lead", "model": "gpt-6.2-sol", "effort": "high",
     "recommended": null, "chosen": [], "used": null}
  ],
  "artifacts": [], "strategistReport": null
}
```

Outcome is `completed`, `partial` or `stopped`. Each artifact, when available,
is `{ "resultId": "<stable 24 hex>", "file": "proofs/EXACT_NAME.lean", "sha256": "<64 hex>", "kind":
"reduction", "checkpointSha256": null }`. A JSON experiment may instead be
selected under `experiments/`. Give one mathematical result one stable result ID,
even when its proof is rewritten, recompiled, independently rechecked, or split
across multiple artifact byte versions. Reuse that ID in later rounds about
the same mathematical result, not for unrelated conclusions. Use kinds proof, reduction, lemma, bound,
counterexample, refutation, ruled-out-approach or observation. Only list actual
selected artifacts. The engine reads and hashes these exact bounded files,
rejects a mismatch or sensitive metadata and records no proof contents or
transcripts. When the existing private Dot checkpoint is actually saved and
verified, its packet hash can be included in `checkpointSha256` (otherwise
null). Archive proof bytes via the existing Dot Vault connector, not this
metrics store.

If the existing `strategy compare` or `strategy history` CLI recorded an actual
verified shadow replay, save its output privately and set `strategistReport`
to `{ "file": "reports/actual-shadow.json", "sha256": "<exact report hash>" }`.
The observer links one matching target/revision and actual strategist
model/effort with verified isolation and actual advice; where reported, the
recommendation names must match its advice. A planned preview is not an actual
consultation. Only the hash and file reference are retained, not the native
report, thread ID, or transcript. If there is no such exact observed report,
leave it null; the individual actual skill observations remain useful.

    lts-research --project PROJECT dot-observer close experiments/dot-round-close.json

Optionally include the compact [proof-progress feedback](proof-progress-feedback.md)
when the actual first unsupported implication and its evidence scope were recorded.
This adds no delivery requirement and does not replace separate review or Lean events.

The completed observation is immutable. Artifact existence alone is **not**
independent verification, local Lean success or a public submission.

## 3. Append verified evidence, including later official results

After actual independent review/check/public verification, write a bounded
compact observation in `reports/dot-event.json` and select the original exact
local receipt or a compact coordinator receipt in `reports/dot-evidence.json`.
The coordinator checks the original independently and computes all SHA-256
values; no titles, transcripts, leases, credentials, raw account responses or
private prose belong in these records. `--confirmed` explicitly attests the
coordinator checked the evidence and the exact artifact, not that the engine
made a network request or executed Lean.

```json
{
  "version": 1, "round": "111111111111111111111111",
  "artifactSha256": "<actual artifact SHA-256>",
  "kind": "independent-verified", "observedAt": 1800000090,
  "source": "independent-review", "evidenceSha256": "<exact selected receipt SHA-256>",
  "review": {"author": 0, "reviewer": 1}, "pr": null
}
```

Supported kinds and their explicit source receipts:

- `independent-verified`, `refutation`, `ruled-out-approach` with
  `independent-review`: a distinct actual author and proof-reviewer slot,
  including for negative evidence. For refutations or ruled-out approaches,
  classify the exact artifact accordingly. The compact evidence receipt has
  `kind`, `source`, `artifactSha256`, `review`, `pr: null` and
  `sourceReceiptSha256` of the independently observed review. No claim is
  upgraded based on its title or an unreviewed reasoning trace.
- `lean-pass` with `local-lean`: select the exact successful native isolated
  CLI receipt (`digest`, `status: completed`, `exitCode: 0`, `passed: true`)
  with `kind: local-lts-check` and an accepted local checker verdict. A
  `local-diagnostic` compile or a standalone isolated receipt with matching
  `sourceSha256` additionally needs explicit standard-axiom audit diagnostics,
  not merely exit code zero. Admitted-declaration warnings, including
  `declaration uses 'sorry'` and `sorryAx`, are not Lean passes.
  For an actual trusted statement-guard run whose compiled bytes differ from
  the original file, the coordinator must verify that binding and supply the
  compact receipt with `kind: lean-pass`, `artifactSha256`, `checkedSha256`,
  `checkerReceiptSha256`, `guard: ok`, `status: completed`, `exitCode: 0` and
  actual `axioms` (only the three standard axioms). The original checker
  receipt remains outside the observer. Local passes never count as official.
- `submitted`, `merged` with source `github`, and `accepted`, `rejected` with
  source `lts`: after checking live exact upstream PR head and content, supply
  `pr: {"number": NUMBER, "url": "https://github.com/lefttosolve2/open-math-agents/pull/NUMBER",
  "path": "reductions/EXACT_NAME.lean", "head": "<40 hex>", "merge": null}`.
  Set merge to the verified 40-hex merge commit only for `merged`. The compact
  evidence receipt must have matching `kind`, `source`, `artifactSha256`,
  `review: null`, `pr`, `sourceReceiptSha256` of the live observation, and
  `github: open` or `github: merged` for the GitHub events, or an explicit
  official `verdict: accepted`/`rejected` for the LTS events. A successful GitHub
  merge is **not** inferred acceptance. The coordinator must confirm the
  upstream exact file bytes hash to the recorded artifact, not merely the same
  filename. A desk-only `sent` without an actual PR is not submitted evidence
  here; record it separately in the normal desk flow. No leases or raw tokens.

    lts-research --project PROJECT dot-observer event reports/dot-event.json --evidence-file reports/dot-evidence.json --confirmed

The tool verifies the selected local evidence digest and required content
bindings, records the exact compact event-receipt SHA itself and appends the
fact. Submit evidence must exist for the exact artifact and PR head before
later accepted/merged/rejected events. No status rewrites the close record or
another status. Exact facts are idempotent, including refreshed receipts for
the same already recorded fact; distinct changed heads retain distinct facts,
but status totals count each PR once per category. Do not manufacture missing
historical receipts in order to fill metrics. Persist actual later evidence
when official confirmation is available.

## 4. Preserve and restore via the existing private Vault v2

After verifying the existing private connector binding as in
[Dot checkpoint transport](dot-vault-connector.md), run:

    lts-research --project PROJECT dot-observer export ROUND_ID

The output is a **local** proposed immutable `rounds/ROUND_ID/record.json` and
`report.md` in the existing round hierarchy, plus individually content-addressed
`supplements/ROUND_ID/dot-observer-SHA.json` event files. No duplicate round for
an artifact and no rewrite of the older `dot-checkpoint-v1` projections (which
remain unmeasured). The record links exact artifact hashes and optional legacy
checkpoint hashes, preserves measured agent/skill metadata and stays an
unconfirmed discovery hint, not certification. Later event export adds only
missing supplements; original record/report bytes are identical. Use the
existing private GitHub connector with the already verified numeric repository
ID, owner, visibility, exact branch and pinned head. Create absent exact files
only; on conflict accept identical bytes only, otherwise stop and reconcile.
Neither the CLI nor this feature performs connector writes or retries after an
ambiguous response.

For the same v2 index, save a project `experiments/dot-index.json` containing
`{"id": "ROUND_ID", "index": "<current README text>", "pages": {"round-index-XX.md": "<current affected shard>"}}`.
Use the actual current branch tree to distinguish absent vs existing shard and
verify the readback. Run:

    lts-research --project PROJECT dot-observer plan-index experiments/dot-index.json

Apply the returned patch to README/appropriate shard only on the pinned head,
using the existing coordinator index workflow. Read back the exact files and
head, compare hashes, and make no claim of durable upload before confirmation.
Existing checkpoint broker remains scoped to its current checkpoint paths; for
observer records use the same authenticated coordinator's verified private
round/supplement/index write path, never a public repo or arbitrary URL.

After a cloud reset, use the trusted coordinator to verify the private repo
binding and **one pinned research-vault branch commit**. Read the exact round
record/report and all matching event supplement files for the selected ID at
that commit, including pagination/exact tree existence checks. Save a compact
`experiments/dot-restore.json` with the `vault`, `id` and `files` map (each file
contains its exact UTF-8 `text` and SHA-256, as in export), plus `head` equal to
the verified commit. The whole packet allows up to 512 files and 8 MiB of
encoded JSON; each decoded file is still capped at 128 KiB. Export validates
the same inventory and canonical packet limits. Do not trust arbitrary incoming
records or claim readback
from a mutable branch name alone. Run:

    lts-research --project PROJECT dot-observer restore experiments/dot-restore.json --confirmed

The local restore independently checks ID, binding, exact repository-relative
paths, canonical bytes/digests, complete round projection, event scope and
status sequence, and imports atomically/idempotently without mutating existing
rounds. The coordinator's confirmation is the trust boundary for the actual
pinned GitHub read. If evidence is missing or unreadable, report that coverage
as unknown; older checkpoints alone do not reconstruct actual timing, agents,
skill uses or verdicts. No original artifact/receipt file is reread during
restore; the exact previously archived observation and evidence digests are
preserved, not independently reverified as mathematics.

## 5. Read-only Evolve comparisons

    lts-research --project PROJECT dot-observer status
    lts-research --project PROJECT observer status

Dot metrics live in a separate section from native Codex. Stable mathematical result identities (not helper files or byte variants) and
per-PR outcomes are independently counted. Independent evidence is reported
by result kind, with separate core proof/reduction/counterexample/refutation/
bound versus helper lemma/observation/ruled-out approach categories. Local Lean
passes are exact byte-level checks, not extra mathematical results. No score
or raw-count ranking is computed. Research/infra times and actual tokens remain
unknown until the required coverage exists; known-count fields show coverage. The
native observer sample/proposal tables and prompt-selection mechanism are not
updated by Dot events.

For an expressly chosen comparison, use Evolve and freeze one axis before
work. Opening `experiment` may be e.g. `{"name":"method-a-b","axis":"method",
"arm":"control","control":"quick-wins","candidate":"alternate"}` (the opening
method must match the arm). Alternatively axis `selectionPolicy` compares
`lead` and `shadow` only; a shadow comparison must have observed an actual
strategist, matching existing shadow report and recommendations. The coordinator still chooses every method;
this is observation only, not automatic optimization or randomized dispatch.

Compare only like engine revision, workload family/kind/difficulty, profile,
budget, actual observed agent model/effort roster and non-intervention choice.
For method comparisons actual chosen and used skills/versions must match too;
for selection-policy comparisons their variation is the measured selection
outcome, with the fixed non-strategist roster. Unknown configuration, skills
or research timing excludes a round; repeated mathematical roots exclude
all their appearances within a cohort. Eight distinct roots in each equally
sized arm only makes a comparison ready for human review, not a proof of
causation; no native samples or changes to other controls are implied.

No new method is promoted, executed or made a prerequisite for proof
submission by these commands. A missing observer receipt or failed private
archive operation is **never** a new gate on the normal official delivery
route. Repair the measurement separately and disclose missing coverage.
