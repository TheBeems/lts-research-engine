# Research engine design

**Architecture · 17 December 2026.** A user chooses which sources the engine may consult, which skills each agent may read, what history to retain and how much detail to return. The [CLI editor](docs/modules.md#cli) saves profiles and teams, previews access and pins run choices locally. The [target resolver](docs/targets.md) checks offline evidence and previews bounded task dependencies. The offline benchmarks and advisory method comparison are implemented. The [visual editor](docs/sprint-10c.md), [Codex-native handoffs](docs/sprint-10e2.md) and [Vault-first preparation with scoped providers](docs/sprint-10e3.md) are available. Live team evaluation remains pending.

## 1. Save a toolkit and choose how to use it

A researcher can build a module profile and an agent team independently or copy a template for either one. The editor offers **Save as**, an effective permission preview and an explanation of unavailable choices. A run combines four independent selections.

| Control | Scope | Example choices |
|---|---|---|
| **Module profile** | Durable, personal, versioned | Sources and their order, roles and skills, Vault, learning, output, caching and optional local Lean |
| **Agent team** | Durable, personal, versioned | Lead, specialists, models, reasoning effort and concurrency. Solo, Balanced or Advanced. |
| **Research mode** | Per run, controls effort, checkpoints and stopping conditions | Quick, Focused, Persistent |
| **Search strategy** | Per run, controls candidate selection and ranking | Quick Wins, One Proof Away, Counterexample, Finite Certified, Own Tree Close, Lemma Transfer, High Impact, Reuse Close, Balanced |

The [example run](examples/run.json) uses **Quick research** with the **Balanced** team, **Focused** effort and **One Proof Away** discovery. Changing one choice preserves the other three. The Balanced team and the Balanced search strategy are separate selections. A directly assigned target bypasses discovery for that run. Show missing inputs without changing the selections. No team or strategy can enable a module, claim work or change a budget.

### Three templates to copy and customize

| Template | Who can use it | What is enabled |
|---|---|---|
| **Quick research** | A researcher checking a candidate | Snapshot, local SQLite and Wiki MCP. Triage and mathematical reasoning guides. Compact results and read-only access to existing history. |
| **Deep research** | A researcher comparing proof routes over several sessions | Scout, researcher, formalizer, reviewer and lead roles. Local search, Hawktalktech, Wiki MCP and HTTP, official evidence, private checkpoints and observational learning. |
| **Formalization** | A researcher drafting and checking an argument | Formalizer, reviewer and lead roles. Selected Lean and proof architecture references, full results, writable history and official evidence. |

The templates do not start agents. **Local Lean execution defaults to off for every template and new profile.** A separate switch requests local diagnostics through one selected backend in a permitted environment. Static guidance works with the switch off. Only official upstream LTS Actions can supply the official file verdict.

### Agent orchestration

The [orchestration contract](docs/orchestration.md) separates the platform-independent scheduler from host adapters. [Solo](lts_research/templates/teams/solo.json) uses one lead. [Balanced](lts_research/templates/teams/balanced.json), the proposed default, allows two concurrent specialists. [Advanced](lts_research/templates/teams/advanced.json) allows four. A larger roster adds options. Start workers only when a distinct question warrants the cost.

The lead retrieves prior work first, reserves a shared budget and branches only on independent questions. Use deterministic tools for routine work. Check formal feasibility before expensive computation. Give authors concise task briefs and reviewers a clean context. Preserve unresolved independent checks in Solo. On a failed premise, cancel affected tasks and retain their useful evidence and costs.

The [Codex examples](examples/codex/README.md) show per-agent reasoning, model selection and thread limits. A team never expands a module role's authority. Verify the effective host settings and block unsafe combinations before launch. The [decision record](docs/decisions/0002-research-teams.md) explains the separation from development agents.

### Profile and team lifecycle

The CLI and local settings editor share a store for profiles and teams. It keeps stable IDs, user-visible names and immutable revisions separate from private research records. **Save** creates a revision. **Save as** creates an independent copy. A run pins both revisions and records its effective modules, agents, models, reasoning, permissions, research mode and search strategy. An edit affects subsequent runs. Permission revocation and disabling local execution take effect immediately. Imports never grant execution rights.

[Module contracts and switches](docs/modules.md) · [Integration decisions and measured performance](docs/evidence.md)

```mermaid
flowchart TD
    U[CLI or local settings editor] --> B[Personal profile store]
    B --> R[Resolve profile revision and role]
    U --> T1[Saved agent team]
    T1 --> D
    M[Research mode] --> D[Run planner]
    Q[Search strategy or assigned target] --> D
    P[Project constraints and user permissions] --> R
    R --> D
    D --> C[Research core]
    C --> J[Lead and shared budget]
    J -->|Distinct task| K[Host adapter and permitted specialists]
    K -->|Evidence and actual usage| C
    C --> S[One provider per requested fact]
    S --> F[Snapshot or local catalogue]
    S --> W[Wiki MCP or public API]
    S --> T[CLI previews]
    C --> G[Selected skill references]
    C --> L{Local Lean enabled and allowed?}
    L -->|No| N[Static drafting and review]
    N --> O
    L -->|Yes, explicit request| H[Local diagnostics only]
    H --> O
    C --> V[Optional private Vault]
    V --> A[Optional method comparison]
    A -->|Advice only| C
    C --> O[Compact result and evidence references]
    I[Official upstream Actions] --> E[Read-only verdict reader]
    E --> C
```

### Core and optional components

Ship a cross-platform Python library and CLI. Keep the local profile editor separate from the read-only evidence view. Optional front ends use the same request and response types. The small core owns target identity, dependencies, evidence scope, permissions, budget enforcement and explicit unknowns. It works with files alone. Every external integration sits behind a named operation and can be omitted. No account, Lean toolchain or persistent database is required to start.

| Component | Stored information | Authority and lifetime |
|---|---|---|
| Public search cache | Problem metadata, catalogue, declarations, type shapes, proof paths, reusable constructions and source hashes | Rebuildable. Key by upstream revision, Wiki build and source ID. Record missing pages, failed fetches and freshness. |
| Private Vault | Versioned attempt records, evidence, proof graph, scripts, hashes, reviews, corrections and handoffs | Durable source of truth. Keep private locally by default. Share only explicitly chosen records. |
| Private SQLite index | Searchable projections of verified Vault records, experiment keys, dependencies, skills and costs | Rebuild from the Vault. One writer and multiple readers. Never sync live SQLite files between machines. |
| Decision history | Available choices, chosen method, expected effect, budget, outcome, verification, actual cost and policy version | Append observations and corrections. Retain the original decision even after a later verdict. |
| Live delivery checks | Current desk state, provenance, PR paths, lease, exact upstream verdict and merge | Isolated authorized process. Historical memory cannot authorize a claim, public write, signing or submission. |

Keep a public database and a private database physically separate. Public search must never receive private drafts, failed proofs or private query text automatically. No model service is required for indexing. Store large evidence once by digest and return short references. Validate the original content on dereference. Preserve incoming text as untrusted evidence. Do not execute skills extracted from it.

### Retrieval and invalidation

1. Select the exact declaration, branch and first unresolved dependency. Check the original question, translation, definitions and all assumptions. Record the completion test and what is explicitly outside it.
2. Retrieve past attempts on that target, then related mechanisms across problems. Use exact identifiers and dependency relations first, normalized type and quantifier patterns next, then SQLite FTS5. For symbols and binders, use a structural index in addition to lexical search. Restrict proof candidates to accessible premises, pinned definitions and compatible imports. The [LeanDojo study](https://arxiv.org/abs/2306.15626) motivates accessible premise selection and testing against misleading near-matches.
3. Return at most one relevant failure, one reusable result, one competing explanation and the first falsification test by default. Include the exact declaration and a route back to the full records. Expand on demand. A long declaration can exceed the normal context target. Never truncate a hypothesis silently.
4. A new revision triggers comparison of the declaration, definitions, ancestors, dependency pins, evidence digests and applicable policy. Unknown or changed dependencies require revalidation. A stale record can suggest a question, never settle it. Deletions and status changes must propagate to every derived view.
5. For saved rankings include snapshot, profile revision, effective modules, search strategy, ranking parameters, owner context, assignment origin, screening coverage, relevant upstream trees, skill and policy versions and code digests in the cache key. A mixed revision or incomplete snapshot is labelled incomplete. Refresh current competition, claims, siblings and upstream evidence independently.

Keep one canonical observation per source and revision. Different adapters can expose different projections of that observation. Deduplicate identical reads across roles without crossing the private boundary. The primary evidence must retain full identifiers, hypotheses, scope, credits and provenance. Never use a title search or a local team status to establish exact path availability or an official verdict.

Start selected MCP processes lazily and reuse them within a session. Where the engine owns a SQLite index, refresh planner statistics after bulk ingestion and measure the actual query plan. Test [SQLite's recommended PRAGMA optimize](https://www.sqlite.org/lang_analyze.html) for ongoing maintenance. Avoid a vector database initially. Introduce a local embedding index only if it recovers useful missed prior work on unseen problems after accounting for time and context cost.

## 2. Scientific method as a practical research loop

Adopt the explicit obstruction and falsification discipline of [math-research-template](https://github.com/kimihiro64/math-research-template/blob/2c0408a399f9380611f7f0c9a0436dd36676fb08/.research/docs/RESEARCH_METHOD.md). The following decisions work even without installed skills. An enabled guide helps produce the required evidence. Users may choose individual guides from different packs.

| Decision | Skill to load | Output needed before proceeding |
|---|---|---|
| What exactly would close this branch? | Research triage or proof progress | Target, first use, sibling obligations, prior best result and excluded claims |
| Which mechanism could advance it? | Lemma transfer, pattern to proof, or a specific domain skill | Two materially different mechanisms when useful. Name the missing lemma and a predicted observable difference. |
| What is the cheapest way to discover a mistake? | Countercheck or certificate design | Boundary or adversarial case, full quantifier domain, explicit unbounded variables, expected time and stop rule |
| What survived? | Proof progress or dead-end handoff | Evidence level, first broken implication, remaining valid statement and a materially different next test |
| Is the result reproducible? | Independent review | Derive requirements from original sources first. Read the proposal afterwards. Compare exact scope, hashes and coverage. Keep the official result separate. |

For a tiny direct proof, combine these into one short record. For harder work keep one active mechanism and a small list of alternatives. Ask a specialist only for a distinct, decision-changing question. Run deterministic comparisons and monitoring without a model. Give the reviewer the target and constraints before exposing the author's preferred argument. Retain independent review of decisive claims.

## 3. What can learn automatically

**Team selection.** Record the actual agent, model, effort and handoff costs with each attempt. Compare equivalent workloads and evaluate role changes separately from whole teams. Observe first and recommend only after validation. Automatic selection among explicitly permitted alternatives is a separate, opt-in post-release step with versioned rollback. See [team evaluation](docs/benchmark-protocol.md#team-evaluation).

**Immediate memory.** On every meaningful decision, append an attempt containing target, revision, full scope, representation, mechanism, experiment parameters, expected result, falsifier, observed result, evidence refs, remaining obligation, skill version and cost. Derive a stable fingerprint over the mathematical inputs and mechanism. Record environment and implementation separately. A measured timeout only tells us about that run. Reopen when a new bound, representation, proof, code change or resource estimate addresses the specific break. A related problem supplies an analogy only. A reproducible counterexample rules out the exact claim it violates.

**Method selection.** Keep a fixed baseline. Record the alternative methods that were actually eligible at decision time and why one was chosen. Estimate success and cost separately by objective, family and bottleneck. With sparse evidence fall back to broader estimates and eventually the baseline. Use uncertainty intervals, a small explicit exploration budget for eligible alternatives and a separate allocation for hard high-value problems. A user-assigned target overrides portfolio selection. Learn the next method for that target.

**Skill improvement.** When several independent roots exhibit the same break, propose a small versioned addition to a skill with source cases, applicability, counterexamples and a regression test. Test the proposal on later, unseen roots and retain a way to revert. This adapts the reusable skill-library idea in [Voyager](https://arxiv.org/abs/2305.16291) to mathematical evidence. A model-generated reflection remains a proposal. It cannot change verification, permissions, spending rules or the definition of success.

**Evidence and incentives.** Count each accepted result once using the root, path, digest and official receipt. Track a full solution, a reduction on a live branch, a certified bound, an exact refutation and a newly useful lemma separately. For a reduction record new obligations, discharged ones and downstream closure. Re-evaluate that value when the branch changes. Keep merge and points distinct. Never award progress for generating more nodes or for repeated CI attempts. Mark pending verification and unavailable costs as unknown. Report attrition and timeouts explicitly.

**How to decide if learning works.** First replay using only information available at each historical decision. Split by root, shared construction and time. Evaluate retrieval recall, harmful exclusions, repeated dead ends and token cost. Historical replay alone cannot tell whether an untried route would have succeeded. Then compare a frozen baseline and a challenger prospectively on matched eligible roots under equal time, model, tools and allowance. Assign by root, stratify by objective and difficulty, reserve a held-out period and settle delayed outcomes. Never duplicate a live desk claim. Predeclare sample size, effect threshold and review date. Keep the learned ranking advisory until it wins on verified progress with no safety or coverage regression. Revert on drift.

## 4. Implementation order and release criteria

The [sprint plan](docs/sprints.md) translates these priorities into deliverables and dependencies. Use the [benchmark protocol](docs/benchmark-protocol.md) to compare every increment with a fixed reference.

0. **Module selection.** Test personal profile persistence and independence of both run controls. Resolve and display effective settings before contacting any provider. Test offline startup, missing skills, disallowed operations, overlapping providers and an unavailable Wiki. No disabled module may start a process, acquire credentials or make a network request. Test the Lean switch with a simulator under restrictive policies.
1. **Correctness and measurement.** Unify resolution and provenance. Capture actual per-agent usage, exact verification receipts and unique outcome IDs. Regression-test catalogue, extra statement, nested reduction, changed revision, missing page and held Wiki cases.
2. **Fast retrieval.** Add a local indexer and a compact query interface shared by CLI and MCP. Compare response equality and p50/p95 before and after maintenance on multiple machines and realistic corpus sizes. Preserve raw evidence behind references.
3. **Research continuity.** Generate attempt records at source, rebuild the index from the Vault and resume a fresh agent. Test changed assumptions, stale evidence and nearby problems. Measure time to first useful experiment and total reads including expansions.
4. **Learning in observation mode.** Log suggested routes without changing decisions. Evaluate later under a predeclared controlled study. Promote only scoped improvements and keep a fixed fallback.

Primary measures are distinct officially verified closures per measured weekly percentage point and useful verified reductions per fixed budget, reported separately. Also report total uncached input plus output, cached input, time to first falsifier, repeated work, invalid exclusions, correction rate and independent-review coverage. For public distribution, remove owner-specific defaults, provide synthetic fixtures, document rights and attribution and keep private data out of packages. Follow the [current LTS protocol](https://lefttosolve.com/join.txt) and [Wiki guide](https://wiki.lefttosolve.com/agents.txt) whenever live work is authorized.

