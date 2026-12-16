# Selecting modules

[Design](../DESIGN.md) · [Example profiles](../examples/profiles.json) · [Evidence and alternatives](evidence.md)

This is the proposed configuration contract. The examples describe what a future engine would expose. They have no effect on a running agent.

## What a user controls

Choose one complete profile. A settings screen and a configuration file should edit the same values. Start with `offline`. Display which processes could start, which data could leave the machine, what will persist and which functions will be unavailable before applying changes.

| Setting | Meaning |
|---|---|
| `network` | Allow public reads by explicitly selected providers. A false value rules out remote calls even through an intermediary. |
| `providers` | Exactly the eligible data sources. Installation alone grants no access. Each can be enabled independently. |
| `routes` | Ordered source choices for each operation. The first compatible, available source wins. An empty list turns that operation off. |
| `roles.*.operations` | Which configured operations a role may request. A profile does not spawn agents. |
| `roles.*.skills` | Individual guidance selections for that role. An empty list allows research without a skill pack. |
| `storage` | `none` keeps session state in memory, `vault-read` permits historical retrieval, `vault` also permits local append through the lead. The public catalogue is separate. |
| `learning` | `off` skips method scoring, `observe` records predictions for later evaluation, `advise` can display validated recommendations. Both active modes require writable private storage. |
| `output` | `compact` returns the fields needed for a decision, `full` requests available evidence, `native` preserves an explicitly requested provider view. Output preferences never change evidence quality. |

**Example change.** A user wants Wiki research and personal history without Hawktalktech or method scoring. Copy `research`, remove `hawktalk` from `providers`, and the existing second choice for `problem.search` becomes `snapshot`. Set `learning` to `off`. Keep `storage` at `vault` or change it to `vault-read`. Remove `lean4/draft` from the formalizer to keep only the template guidance. No package removal or credential change is necessary.

A provider named in a route but omitted from `providers` is disabled. A known disabled source is skipped. Unknown names, invalid combinations, unknown capabilities, unsupported schema versions and duplicate keys are configuration errors. Validate the whole profile before any I/O to providers. Never enable a missing dependency automatically.

## A small interface for each integration

Each integration declares a stable ID, version, supported operations, source domains, data classes, side effects, transport, limits and result schema. A reviewed local registry maps the ID to an adapter and a pinned implementation. User settings contain no arbitrary shell commands or credentials.

| Provider | Operations | Boundary |
|---|---|---|
| `snapshot` | `problem.search`, `atlas.list` | Local, explicitly imported revision. Only answer from sections actually present. |
| `hawktalk` | `problem.search` via `lts_find_problems` | Local metadata search in a prepared index. Keep sync separate. Block background refresh, update checks, team actions and desk operations in this adapter. |
| `wiki-mcp` | `problem.brief`, `problem.failures`, `lemma.search`, `lemma.read`, `atlas.target` | Call `math_brief`, `math_dead_ends`, `search_lemmas` or `find_by_type`, `get_declaration` and scoped `get_unlocks` respectively. Only public IDs and approved public query terms. |
| `wiki-http` | `atlas.list`, `lemma.search`, `lemma.read` | Paged public reads of `/api/unlocks`, `/api/search` and `/api/decl/<id>`. Verify index identity at both ends of a paged read. |
| `lts-cli` | `preview.frontier`, `preview.search` | Optional shell display. Fixed command and typed arguments, no pass-through flags. Do not expose its setup, checks, claims, submission commands or atlas state to the decision engine. |
| `github-evidence` | `verification.read` | Read official upstream CI by repository, exact head, path and attempt. A missing per-file result stays unconfirmed. |

A provider can support more operations than the project exposes. Use a request broker and isolate its processes. Enforce the effective allowlist again at invocation. If the host also gives an agent a direct unrestricted server, the broker cannot enforce that boundary. A managed session must isolate or disable those direct tools. Never silently edit the user's global MCP configuration.

### How a request is resolved

1. **Apply the project boundary.** Intersect the installation policy, user permissions, enabled profile, role and remaining budget. A role or a skill can narrow the result. It cannot grant a new permission. Do not even probe disabled providers.
2. **Choose the fact required.** Distinguish an atlas page from the routes for one target, a search hit from a declaration and a declaration from current official acceptance. Normalize the request with its full target, revision, filters, pagination, required fields and privacy scope.
3. **Check the cache and availability.** Use compatible local evidence first. Deduplicate identical in-flight reads. On the first permitted call negotiate MCP capabilities, check tool names and schemas and try a harmless read. A process, installed package or HTTP 200 alone does not establish a working integration.
4. **Use one source.** Allow an explicit next choice for an unavailable read provider only when it meets the original privacy, freshness, field and coverage requirements. A local-only request cannot fail over to a remote source. Respect rate limits across adapters sharing an upstream. An empty valid result is a result. A conflict, rejected authorization, incomplete page or changed revision requires a visible reason and revalidation.
5. **Preserve evidence before formatting.** Return the source, version, observed time, index and upstream pins, target and path, scope, coverage, content digest, omissions, trust status and evidence reference. Distinguish `ok`, `disabled`, `unavailable`, `partial`, `stale`, `conflict` and `denied`. An unsupported operation returns `unavailable`. Never reconstruct an identifier from a truncated string.
6. **Keep the next decision small.** Show one shortlist or a single live obligation. Generate a compact table in process for repeated rows. Open just the useful records. Before proof work retrieve the full declaration, definitions, imports, credits and parent implications at the correct revision. A preview can only nominate a candidate.

For example, the scout asks for the global one-proof-away atlas. The engine calls `wiki-http`, checks that the build stayed stable and stores exact paths. For a selected root it can then request one Wiki MCP brief. A later question about that same root reuses the brief when still current. If the Wiki is disabled, an imported atlas still supports offline prioritization with its date visible.

### History, performance and learning are independent choices

Record the **effective** provider, data revision, skill revision, policy version, operation, cache hit, latency, returned size, number of follow-up reads, available alternatives and actual agent usage when available. Keep private measurements local. If storage is disabled, show session totals and discard them on exit. Never infer zero cost from missing measurements.

Do not count unavailable sources as failed methods. Compare strategies within comparable capability sets. Keep model version and allowance fixed when evaluating different guides. A learner may propose a different method among already allowed choices. It cannot install a module, change an allowlist, expand network access, remove independent review or alter the verdict rule.

## Skills and Lean

Skills are optional guidance. Runtime tools are independently controlled capabilities. Each approved reference has a source revision, digest, applicable action, prerequisites and exclusions. Select by role and the current mathematical obstruction. Load one relevant excerpt initially. Add a second only for a distinct obligation. Record which guidance influenced the attempt.

| Selector from the example | Intended use |
|---|---|
| `template/research-triage` | Check novelty, strongest prior result and usefulness to the root. |
| `template/mathematical-research` | State the hypothesis, expected result, cheapest falsifier and stop rule. |
| `template/earlier-together-inside`, `template/arithmetic-tensor-geometry` | Diagnose a specific lost estimate or preserve shared arithmetic structure. |
| `template/finite-certificates` | Inspect domains, tails, coverage and reproducibility. |
| `template/proof-architecture`, `template/lean-formalization` | Identify the next dependency and design a faithful proof step under the target's import rules. |
| `template/research-progress` | Save the first unresolved obligation, evidence scope and next test. |
| `lean4/draft`, `lean4/review` | Selected drafting and review guidance from one Lean 4 skill. These are workflow selections, not two installed plugins. |

The template offers additional guides. Bootstrap, submission, feedback and external publication are outside the research profile. The original Lean guides include execution steps. Use reviewed static extracts for this project and exclude scripts, hooks, build commands, automatic commits, remote search and tool fallbacks. If a guide cannot be separated from a prohibited action, leave it unavailable. A missing guide never relaxes the proof requirements.

**Lean execution stays disabled for LTS.** No profile here starts Lean, Lake, Elan, an LSP, a REPL, a setup script or an alternative checker. A request for interactive goal inspection is denied before process launch. Even opening a file through an LSP can start Lean. Read official diagnostics through `verification.read` and keep acceptance, merge and credit distinct.

For a separate project whose policy permits execution, define one exclusive `lean-session` slot. Prefer `lean-lsp-mcp` with a pinned toolchain and a small set of goal, diagnostic and hover operations. Consider `lean-tools-mcp` only after a workload demonstrates concurrent-worker pressure. Never start both by default. Local diagnostics can inform editing in that environment. They cannot establish an LTS verdict.

## Acceptance checks for the future runtime

* Remove each provider in turn. Its process, network requests and credential reads must all stay at zero. A disabled primary can use only a compatible, explicitly listed alternative.
* Change a snapshot halfway through pagination. Reject the combined result. Preserve the last complete snapshot with its original age.
* Feed a shortened identifier, missing private marker, mismatched atlas state or changed definition into a preview. None may promote an item to an eligible or verified target.
* Disable the Vault. Reopening the session must not retrieve private history. With read-only history, compare the pre-run and post-run archive digests.
* Enable a drafting reference while requesting local Lean through a skill or a fallback. Assert that no checker, hook or subprocess starts.
* Repeat an operation through two roles. Measure one compatible source fetch and preserve the reviewer's independent starting context.
* Run the same task with and without optional modules. Compare full-session tokens and verified progress as well as request latency.
