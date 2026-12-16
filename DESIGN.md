# Research engine design

## 1. One local research core for humans and agents

Ship a cross-platform Python package with a CLI, optional local MCP over stdio and a small read-only browser view. A new user can explore an imported public snapshot with no account, cloud worker, server or credentials. A portable private vault is optional. Configure the owner and permissions per installation. Existing Node tools can call the same JSON interface during migration.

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
5. For saved rankings include snapshot, profile, owner context, assignment origin, screening coverage, relevant upstream trees, skill and policy versions and code digests in the cache key. A mixed revision or incomplete snapshot is labelled incomplete. Refresh current competition, claims, siblings and upstream evidence independently.

Use [hawktalktech/lts-mcp](https://github.com/hawktalktech/lts-mcp/tree/df72f055770edaeba055b55eb400bc7e419e886f) as an optional research adapter. Its [local index](https://github.com/hawktalktech/lts-mcp/blob/df72f055770edaeba055b55eb400bc7e419e886f/src/lts_mcp/db.py#L417-L447) searches problem metadata. It does not contain every Wiki declaration. Use the existing Wiki connector for briefs, dead ends, repairs and declarations, fetching each missing fact once. Retain provenance. Expose a narrow allowlist for the agent's task. The MCP solver profile still includes tools beyond search. Its title-based triage and local team status cannot establish exact path availability or an official verdict.

Use a persistent MCP process. Refresh planner statistics after bulk ingestion and measure the actual query plan. Test [SQLite's recommended PRAGMA optimize](https://www.sqlite.org/lang_analyze.html) for ongoing maintenance. This lab measured explicit ANALYZE. Forcing a join order is a diagnostic fallback. Other SQLite builds may already choose the fast plan. Avoid a vector database initially. Introduce a local embedding index only if it recovers useful missed prior work on unseen problems after accounting for time and context cost.

## 2. Scientific method as a practical research loop

Adopt the explicit obstruction and falsification discipline of [math-research-template](https://github.com/kimihiro64/math-research-template/blob/2c0408a399f9380611f7f0c9a0436dd36676fb08/.research/docs/RESEARCH_METHOD.md). Keep the existing nine skills and add the following structure to the decisions they support.

| Decision | Skill to load | Output needed before proceeding |
|---|---|---|
| What exactly would close this branch? | Research triage or proof progress | Target, first use, sibling obligations, prior best result and excluded claims |
| Which mechanism could advance it? | Lemma transfer, pattern to proof, or a specific domain skill | Two materially different mechanisms when useful. Name the missing lemma and a predicted observable difference. |
| What is the cheapest way to discover a mistake? | Countercheck or certificate design | Boundary or adversarial case, full quantifier domain, explicit unbounded variables, expected time and stop rule |
| What survived? | Proof progress or dead-end handoff | Evidence level, first broken implication, remaining valid statement and a materially different next test |
| Is the result reproducible? | Independent review | Derive requirements from original sources first. Read the proposal afterwards. Compare exact scope, hashes and coverage. Keep the official result separate. |

For a tiny direct proof, combine these into one short record. For harder work keep one active mechanism and a small list of alternatives. Ask a specialist only for a distinct, decision-changing question. Run deterministic comparisons and monitoring without a model. Give the reviewer the target and constraints before exposing the author's preferred argument. Retain independent review of decisive claims.

## 3. What can learn automatically

**Immediate memory.** On every meaningful decision, append an attempt containing target, revision, full scope, representation, mechanism, experiment parameters, expected result, falsifier, observed result, evidence refs, remaining obligation, skill version and cost. Derive a stable fingerprint over the mathematical inputs and mechanism. Record environment and implementation separately. A measured timeout only tells us about that run. Reopen when a new bound, representation, proof, code change or resource estimate addresses the specific break. A related problem supplies an analogy only. A reproducible counterexample rules out the exact claim it violates.

**Method selection.** Keep a fixed baseline. Record the alternative methods that were actually eligible at decision time and why one was chosen. Estimate success and cost separately by objective, family and bottleneck. With sparse evidence fall back to broader estimates and eventually the baseline. Use uncertainty intervals, a small explicit exploration budget for eligible alternatives and a separate allocation for hard high-value problems. A user-assigned target overrides portfolio selection. Learn the next method for that target.

**Skill improvement.** When several independent roots exhibit the same break, propose a small versioned addition to a skill with source cases, applicability, counterexamples and a regression test. Test the proposal on later, unseen roots and retain a way to revert. This adapts the reusable skill-library idea in [Voyager](https://arxiv.org/abs/2305.16291) to mathematical evidence. A model-generated reflection remains a proposal. It cannot change verification, permissions, spending rules or the definition of success.

**Evidence and incentives.** Count each accepted result once using the root, path, digest and official receipt. Track a full solution, a reduction on a live branch, a certified bound, an exact refutation and a newly useful lemma separately. For a reduction record new obligations, discharged ones and downstream closure. Re-evaluate that value when the branch changes. Keep merge and points distinct. Never award progress for generating more nodes or for repeated CI attempts. Mark pending verification and unavailable costs as unknown. Report attrition and timeouts explicitly.

**How to decide if learning works.** First replay using only information available at each historical decision. Split by root, shared construction and time. Evaluate retrieval recall, harmful exclusions, repeated dead ends and token cost. Historical replay alone cannot tell whether an untried route would have succeeded. Then compare a frozen baseline and a challenger prospectively on matched eligible roots under equal time, model, tools and allowance. Assign by root, stratify by objective and difficulty, reserve a held-out period and settle delayed outcomes. Never duplicate a live desk claim. Predeclare sample size, effect threshold and review date. Keep the learned ranking advisory until it wins on verified progress with no safety or coverage regression. Revert on drift.

## 4. Implementation order and release criteria

1. **Correctness and measurement.** Unify resolution and provenance. Capture actual per-agent usage, exact verification receipts and unique outcome IDs. Regression-test catalogue, extra statement, nested reduction, changed revision, missing page and held Wiki cases.
2. **Fast retrieval.** Add a local indexer and a compact query interface shared by CLI and MCP. Compare response equality and p50/p95 before and after maintenance on multiple machines and realistic corpus sizes. Preserve raw evidence behind references.
3. **Research continuity.** Generate attempt records at source, rebuild the index from the Vault and resume a fresh agent. Test changed assumptions, stale evidence and nearby problems. Measure time to first useful experiment and total reads including expansions.
4. **Learning in observation mode.** Log suggested routes without changing decisions. Evaluate later under a predeclared controlled study. Promote only scoped improvements and keep a fixed fallback.

Primary measures are distinct officially verified closures per measured weekly percentage point and useful verified reductions per fixed budget, reported separately. Also report total uncached input plus output, cached input, time to first falsifier, repeated work, invalid exclusions, correction rate and independent-review coverage. For public distribution, remove owner-specific defaults, provide synthetic fixtures, document rights and attribution and keep private data out of packages. Follow the [current LTS protocol](https://lefttosolve.com/join.txt) and [Wiki guide](https://wiki.lefttosolve.com/agents.txt) whenever live work is authorized.

