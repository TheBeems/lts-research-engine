# Research agent orchestration

[Architecture](../DESIGN.md) · [Decision](decisions/0002-research-teams.md) · [Module controls](modules.md) · [Codex examples](../examples/codex/README.md) · [Evaluation](benchmark-protocol.md#team-evaluation)

[CLI team editing](modules.md#cli) and offline previews are available. The [simulator](sprint-07.md) tests the runtime contract below. [Codex-native delegation](sprint-10e2.md) supports lead-operated host calls with a persistent project ledger. Validation with live workers remains deferred. The team JSON files supply the installed templates. [Staged Codex files and isolated configuration checks](sprint-05.md) are available. No agent starts during preview.

## Four choices per run

A user selects **one module profile**, **one team**, **one research mode** and **one search strategy**. Changing any one preserves the other three. A direct assignment bypasses discovery for this run. The selected strategy remains saved. Research effort controls checkpoints and stopping conditions. Model reasoning effort applies to one worker. Neither can increase the authorized budget.

A team can be created from scratch or copied, named, saved, renamed, duplicated, imported, exported and deleted independently of module profiles. Store local, immutable revisions under stable IDs. Validate before atomic save and detect conflicting edits. Editing a team affects future runs. Revoking permission or reducing a hard limit takes effect immediately. Deletion retains past evidence. Imported choices grant no permissions.

[Run v2](../examples/run.json) adds `teamId`. At start, pin both IDs, revisions and content digests, the selected mode and strategy, adapter version, effective permissions, limits and model settings. An older run without a team opens in Solo with delegation disabled. Confirm the lead model before paid or metered work. Never infer historical settings from current defaults.

## Team templates

| Assignment | [Solo](../lts_research/templates/teams/solo.json) | [Balanced](../lts_research/templates/teams/balanced.json) | [Advanced](../lts_research/templates/teams/advanced.json) |
|---|---|---|---|
| Lead | Sol High | Astra High | Astra High |
| Wiki scout | — | Sol Medium | Sol Medium |
| Reducer | — | Astra High | Astra High |
| Search engineer | — | Sol High | Sol High |
| Lean formalizer | — | Sol High | Sol High |
| Proof reviewer | — | Sol High | Sol Max |
| Strategist | — | Astra Max for a blocker | Astra Max for a blocker or exceptional opening plan |
| CI reader | — | Luna Medium | Luna Medium |
| Concurrent agents including lead | 1 | 3 | 5 |

Balanced is the proposed default for new, explicitly configured research sessions. It is an initial hypothesis. All specialists are on demand. A roster of seven defines available assignments. The maximum is a ceiling, with no minimum number of starts. Solo supports discovery, research, drafting and handoff by one lead. Self-checks cannot establish independent reproduction.

Model IDs and supported effort levels vary by host. The fixtures use `gpt-6.3-astra`, `gpt-6.2-sol` and `gpt-6-luna` from the [harness](https://github.com/TheBeems/lts-proof-harness/tree/ff7bf0059540d1450fc2d531a067e532747f7ba5/.codex). Custom teams may use any explicitly supported pairing. Reject invalid capacities, duplicate names, missing leads and unknown settings. Show unavailable models, unsupported effort and any requested versus effective differences before work. Require an explicit replacement or leave the task unavailable. Never silently substitute models or increase effort.

## Access and isolation

A **specialist** names the job. A **module role** limits operations and guidance for that job. Resolve one role per task and intersect its grants with the assignment, user permissions, project policy, remaining budget and actual host restrictions. Never union roles. A team has no authority to enable providers, skills, local Lean or delivery.

| Assignment | Module role or input | When to use it |
|---|---|---|
| Lead | `lead` for coordination or one explicitly selected task role for its own work | Own the plan, budget, research record and integration. Only the lead may delegate. |
| Wiki scout | `scout` | Find prior attempts and candidate lemmas with exact references. |
| Reducer | `researcher` | Establish the implication to the root and list unresolved siblings. |
| Search engineer | `researcher` | Establish finite bounds, cost, coverage and a checkable certificate. |
| Lean formalizer | `formalizer` | Check feasibility early and later draft or repair a specific step. Local execution stays off unless separately permitted. |
| Proof reviewer | `reviewer` in a fresh context | Derive requirements independently, then check the candidate. |
| Strategist | `researcher` | Reconsider a specific blocker or, when allowed, plan an exceptional target. |
| CI reader | A scoped evidence copy from the lead | Interpret changed, ambiguous per-file diagnostics. No direct GitHub grant. |

A lead can coordinate without provider access. A missing role grants no operations or skills. A permitted evidence-only task may use a bounded input with no tools. Show what remains unavailable. For example, Quick research grants `researcher`, so a reducer can examine a proof route while a scout gets no automatic Wiki grant. A review without independent sources remains pending. With Solo and Deep research, the lead can perform a permitted research task itself. It cannot certify its own work.

The portable core plans work and owns the ledger. A host adapter reports supported models, efforts, thread limits, isolation, cancellation and usage visibility. It previews a configuration diff and validates effective settings before dispatch. A Codex export targets an isolated research project only. Never edit user-wide settings, overwrite existing files silently or conflate the research instructions with [development instructions](../DEVELOPER.md). If inherited tools or context would bypass a required restriction, block that dispatch. A configured role alone cannot guarantee isolation.

## How the lead delegates

1. **Retrieve first.** Identify the exact question, revision, branch and hardest obligation. Search the permitted Vault and local catalogue. Use deterministic code for filtering, lookups, deduplication, routine checks and unchanged CI polls.
2. **Choose the cheapest decisive test.** Ask what result could change the next decision. Compare working alone, a deterministic test and a specialist, including context, queueing and review costs. Skip a handoff without a distinct question or sufficient evidence of value. Record the choice and alternatives.
3. **Reserve resources before dispatch.** Use one ledger for the entire tree. Reserve time and tokens for review and closeout. Atomically reserve a slot and bounded task budget before startup. The lower of the team, user, project and host limits wins. Count the lead once and translate the host limit to total agents. Include waiting open threads in the host cap. With unknown required allowance, pause spending.
4. **Schedule dependencies.** Parallelize independent questions on the same target. Keep dependent steps queued. Give the formalizer an early feasibility check before costly search. Reuse the same specialist for revisions to the same question and send only the changed facts. Keep one author per artifact and a single writer for shared records.
5. **Stop and reconcile.** On completion, rejection of a premise, timeout, cancellation or permission change, stop affected work and invalidate dependent tasks. Release reservations only after reconciling actual use. Keep missing cost unknown, quarantine late replies and deduplicate retries by task and attempt. Never silently restart a task after an uncertain dispatch.
6. **Review and verify.** Keep author, proof reviewer and CI reader distinct. Give the reviewer the original target and independent evidence first. Record their requirements before exposing the proposed argument. If the artifact changes, review its final digest. Keep local feedback, independent checks and the official file verdict separate. No research task authorizes a claim, publication or submission.

## Worked example

A synthetic target requires proving a property for every natural number. The Vault contains an earlier failed induction and an apparent lemma for positive inputs. The lead selects **Deep research + Balanced + Focused + One Proof Away**.

| Stage | Active work | Decision |
|---|---|---|
| Retrieve | Lead only | Read the prior failure and exact statement once. |
| Explore | Lead, Wiki scout and reducer | The scout checks the lemma's hypotheses. The reducer independently tests the implication at zero. A third specialist waits. |
| Narrow | Lead and formalizer | A valid positive-input lemma leaves the zero case. Check the exact imports and goal before authoring a draft. If the lemma fails, cancel that branch. |
| Review | Lead and fresh reviewer | Derive obligations from the original question before reading the draft. Record any remaining gap. |
| Monitor | Deterministic reader | No agent for unchanged evidence. A new ambiguous official diagnostic may warrant a CI reader. |

A compact brief for the reducer could read as follows.

> Task R2, target demo/root, revision r17. Does a result for all positive integers imply the natural-number target? Derive the missing cases before reading the author's proposal. See declaration D1 and failed induction A3. Check zero first. No remote reads. Stop after two minutes or 1,000 tokens, whichever comes first. Return the implication, counterexample or gap, its exact scope and the next test.

## Context and records

A brief carries task and parent IDs, target and revision, assumptions, current obstruction, excluded dead ends, selected skill excerpts, evidence references, permitted actions, prediction, falsifier, output, budget and stop condition. Retrieve full relevant sources on demand. Share compatible immutable reads across roles only after validating their permissions. Keep private drafts and author reasoning out of a reviewer's initial context.

Each result records the claim, scope, method, test, outcome, artifact digest, verification level, failure, surviving facts and next obligation. Link an attempt to the worker, role, requested and effective model and effort, team revision, skill revision, available alternatives, latency, usage and official evidence when available. Record queueing, retries, model calls, expansions, handoffs and abandoned work. Charge each call once. With read-only or disabled history, respect the storage policy and retain only permitted session state.

## Learning without granting authority

- **Observe.** Compare Solo, Balanced and Advanced under equal total allowances. Track success and cost by family, obstruction, method, role, actual model, effort and team. Preserve failed attempts, unavailable resources and uncertainty. Keep historical evaluation separate from prospective tests.
- **Recommend.** After held-out and prospective validation, propose a bounded change with evidence, uncertainty, costs and a rollback version. Examples include trying a different reviewer effort or serializing two expensive searches. Sparse or conflicting evidence keeps the baseline.
- **Adapt.** A future, separately enabled option may choose only among validated alternatives explicitly allowed by the user. Require a versioned policy, a fixed baseline, monitoring and automatic rollback on drift. Preserve independent review, module settings, budget ceilings and local execution restrictions. S09 and S10 never automatically change live assignments.

These stages govern team selection. Module learning settings still control storage and method advice. The policy cannot widen either setting. See [the comparison protocol](benchmark-protocol.md#team-evaluation).
