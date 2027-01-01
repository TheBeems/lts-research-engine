# Method Strategist

Implementation of the [proposal](method-strategist.md) for the native chat
workflow. See [the decision](decisions/0032-method-strategist.md) and the
[installed instructions and JSON shapes](../.agents/skills/lts-skill-selection/references/workflow.md).
Use the verified project interpreter from INSTALLATION.md. Commands below
follow the standard lts-research project CLI convention.

## Reading a suggestion

Each suggestion includes the matched signals, a small `firstTest` and stop conditions.
Use the test only if its assumptions hold. A failed test can rule out a route without
disproving the target. Unknown signals may yield an empty list. Profile grants and
trial eligibility come from the same register and grant no new authority.

## Installation and controls

New installs include the [native skill catalogue](../lts_research/templates/methods.json)
and the offline method registry.
Use the normal side-by-side upgrade for an existing project. Resolve local
edits explicitly. No global configuration, credentials or agent files change.
Check delivery settings separately if changing observer mode.

```sh
lts-research strategy status
lts-research chat skills --details --role reducer
lts-research strategy preview example --domain algebra --gap quotient
lts-research configure --methods lead
```

Preview is read-only even when selection is off. Omitting --gap uses a
prior usable local gap for this exact target in lead or adaptive mode when
available. Confirm the premise again. A missing match returns no methods.
The registry separates required workflows from optional methods. The CLI
ranks by uncovered tags, complementarity, cost class
and stable name after role and exclusion checks. These are suggestions.
The lead verifies necessary inputs, mathematical fit and stop criteria.

| Mode | Lead | Independent input |
|---|---|---|
| off | Existing procedure | No added role |
| lead | Apply selection | None |
| shadow | Existing procedure | Replay only after close |
| adaptive | Apply selection | Eligible opening or blocker and changed evidence |

Use `configure --methods MODE` between rounds. The private settings file is
.lts/policy.json (methods). An explicitly configured strategist keeps the
selected model, effort and opening permission. Stock Research Five uses
the project worker model and effort light, standard or deep (medium,
high or max when supported). Solo and unavailable roles fall back to lead.
Recheck chat models and actual host capacity at each handoff. A reserve
role is an option, never a sixth slot.

Live advice receives zero seconds up to five minutes, 5% through fifteen,
8% through thirty and 10% thereafter, rounded down. One initial window
and up to two additional windows share that allowance. New milestones
require a distinct evidence digest. A partial result with MCP refresh or
reassign can trigger a rethink. The host and lead enforce actual time,
capacity and cost. An overrun cannot be made free by rejecting the advice.

## Exact structural and dynamical methods

The GLN proof-method and Gaussian-model ATG references are installed locally,
with source commit/blob provenance and scope checks. The weighted planar cut
extension requires an actual planar map, additive nonnegative vertex masses,
and distinct crossing darts. It bounds the cut inventory, not arbitrary graph
optimization or Collatz termination. For the new optional skills, use concrete
gaps instead of domain names:

```sh
lts-research strategy preview TARGET --gap gln-constructive-improvement
lts-research strategy preview TARGET --gap weighted-planar-cut
lts-research strategy preview TARGET --gap gaussian-patch-response
lts-research strategy preview TARGET --gap invariant-synthesis
lts-research strategy preview TARGET --gap transfer-operator
```

Inspect the installed skill or reference selected for the actual obstruction.
Invariant synthesis needs a complete transition domain, candidate search and
separate exact replay. Transfer operators need actual nonnegative rows, a
positive test vector and a separately proved original-theorem implication.
No advice, local check or external Lean declaration is an official LTS verdict.

## Optional public Math literature

Use the maintained [OpenAI Math catalogue](https://github.com/openai/math),
its public history, formalization catalogue, and published reasoning summary
index as leads for method discovery. This is not an additional model or a
dependency of a research round. No network read occurs on installation,
ordinary preview, search, or status. A lead with verification.read enabled
can explicitly refresh the index:

```sh
lts-research --project PROJECT math-sources refresh --if-stale
lts-research --project PROJECT math-sources status
lts-research --project PROJECT math-sources search "graph symmetry quotient"
lts-research --project PROJECT strategy preview TARGET --domain algebra --gap quotient --source-query "group action quotient"
```

Refresh retrieves only four fixed public metadata files from a single pinned
commit; it does not retrieve PDFs, run Lean, send queries, or install the
external library. The check is skipped for 24 hours with --if-stale. Network
failure preserves the last successful snapshot (and a rate-limit cooldown).
Use the displayed timestamp to distinguish cached from stale evidence.
A new revision reports added, removed and changed papers and history changes.
Snapshots are immutable per revision in workspace/openai-math; use
`math-sources search "..." --revision SHA` or
`strategy preview ... --source-query "..." --source-revision SHA` to replay
the exact historical metadata. A withdrawn paper is never a candidate; its
historical availability does not make it admissible.

Queries are processed locally and are not written to the index. Only compact
title/family references and matched search terms are returned. Partial lexical
matches are explicitly marked; they do not establish mathematical relevance. A manuscript listed in formalization.yaml
or linked to a family scope page is not an independently checked theorem.
Read the exact pinned source, scope, version notes and hypotheses before
using it; any needed Lean proof remains subject to normal independent checks.
The source results are separate from method ranking, Evolve evidence and
publication gates. In a blind shadow trial, freeze a public revision and
provide the same public evidence to both agents before independent decisions;
never refresh or inject sources after the lead's original decision. The
reasoning summaries may suggest methods or a separate reviewed skill proposal,
but cannot themselves change skills or claim a measured improvement.

## Local evidence

Only private Vault projects with Observe or Evolve can journal. Use the
workflow's start, choose, record and close sequence. The method_plans
table in vault/observer.sqlite is local. Never export it. The journal
does not save worker IDs or transcripts. Shadow can retain short structured
mathematical statements and a separate local assessment as described below. Standard
chat records and archive policy are unchanged. The result is joined on
the chat round, attempt, target, route, kind and revision. Missing or
mismatched coverage remains outside usable comparisons.

After close, optionally classify the reviewed work with
`strategy result ROUND NUMBER` using a single JSON object on stdin
`{"result":"bound","overclaim":false,"repeated":null}`. The result uses
the prediction vocabulary. Unknown diagnostics are null. This annotation
cannot grant independent review, official acceptance or credit. Late
official verdicts are read from local chat outcomes when reporting.

- `strategy history TARGET` shows recorded context, choices, use and results.
- `strategy compare ROUND` separates the first decision, advice and deviations.

Record the methods actually used and their concrete effects. Compare historical
outcomes on a detached copy. Saved evidence alone cannot authorize a new action.

For discovery, pass kind and skills to `strategy signal ROUND NUMBER`.
Use missing-method or unrecorded-method with no skill, conflict or overlap
with two, and split, not-applied, narrow-fit or harm with one. Recurring
co-use suggests testing a combination. A missing skill is never inferred
from a single abstention. Three separate roots normally trigger review.
A harm signal is flagged immediately. Review evidence and overlap, draft a
separate proposal, add positive and negative tests and require a separate
reviewed PR before changing a skill.

## Blind proof routes

Use the [installed examples](../.agents/skills/lts-skill-selection/references/workflow.md)
for exact JSON. In shadow only, add a top-level `proofRoute` to start and
independently to advise. Each has six required fields for the obstacle,
method, reason, lemma, falsifying test and remaining work. Keep them short,
public and mathematical. These statements stay in the private method journal
and surface in local history and compare. Do not export those reports.
After freezing, use a fresh handoff and run
`chat models --check ROLE THREAD SINCE --round ROUND --assignment NUMBER --attest`
for every specialist turn. This local check keeps temporary references under
.lts until the record succeeds. Omit threads and use --measure-from on record.
A later turn invalidates an earlier check. Missing measurements remain unknown.
Legacy direct references remain supported. For a sensitive-looking bare ID,
retry the same record with the frozen assignment and exact upstream PR receipt.
The native submission check must verify the public path, head, candidate and
private review at the pinned revision. Free text still goes through the full filter.

`strategy replay ROUND NUMBER` returns context, roles, since and the exact
one-use Strategist spawn and role file. Retry with the same lead to recover
an outstanding handoff. Give the worker only the original public evidence.
Use advise with that child and since. Only explicit host evidence of
fork_turns=none with no fork origin qualifies for a strict blind pair.
The host may attest this directly or link the parent spawn call to the
started child by call ID, parent, child and exact issued path.
Unverified isolation retains the advice and cost with an exclusion reason.

After close and verified advice, inspect leadRoute and strategistRoute.
Use `strategy assess ROUND NUMBER` once per routeComparable pair. Record the relation
between opening routes, quality of the mathematical rationale, test outcome
and supporting evidence. A useful test can refute an alternative even when
the motivation was compelling. The same skill can support different proofs.
This descriptive judgment does not change skill agreement, trial scoring,
learning, review or delivery. The workflow calls for both routes. CLI fields
are optional to preserve old clients and incomplete observations. Do not
backfill either route. No database migration is required.

Check routeExclusions and excludedRoles in compare. routeComparable requires
a verified lead and matching frozen scope, both routes and verified isolation
on a fresh problem. Verified lead overrides qualify. A GPT-6.3 Astra lead at
medium matches the standard high setting. Both values remain visible in the
runtime evidence. Specialists must still match exactly.
teamComparable requires all research workers to match. costComparable also
requires time and consistent role tokens plus advisory costs. outcomeComparable
requires verified independent review and a definitive recorded verdict.
Partial evidence never qualifies an otherwise unusable trial for promotion.
A missing replay is separate from a receipt with incomplete route data.

## Offline evaluation

Use `strategy compare ROUND` to review a local decision. For a separate study,
use the analysis functions in `tools/studies/strategy_trials.py` and
`tools/studies/strategy_discovery.py` on detached data in the source checkout.
Study code is excluded from the installed engine. Review proposed changes
separately. To turn selection off between rounds, request `configure --methods off`.
