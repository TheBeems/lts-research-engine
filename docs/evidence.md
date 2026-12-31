# Integration decisions and performance evidence

During a focused or persistent round the controller can reserve a reducer for the first unresolved dependency identified from the pinned tree. This requires an eligible role, time before the review window, a free slot, the larger of measured or minimum startup cost, 1,000 work tokens and room for independent review. The lead receives the response as unverified evidence. The reviewer derives requirements separately. With no dependency the extra worker costs zero starts.

16 December 2026 · [Architecture](../DESIGN.md) · [Configuration](modules.md)

## Decisions

| Integration | Recommended role | Reason and limit |
|---|---|---|
| [LTS Wiki MCP](https://wiki.lefttosolve.com/agents.txt) | Preferred live source for a selected problem | Briefs, prior attempts, type search and full declarations with source context. Scoped unlocks require an ID. |
| [Hawktalktech 0.1.4](https://github.com/hawktalktech/lts-mcp/tree/906cdd9a03a5182e46dbd4b3db6ad148f9dde196) | Optional local catalogue | SQLite FTS5 problem search complements the live Wiki. Its [Wiki handlers](https://github.com/hawktalktech/lts-mcp/blob/906cdd9a03a5182e46dbd4b3db6ad148f9dde196/src/lts_mcp/server.py#L1688-L1844) already shorten some fields. Avoid querying both providers for the same fact. |
| [math-research-template](https://github.com/kimihiro64/math-research-template/tree/ebf75751f9dc3562083b158df4a71a843e814144) | Select individual method guides | The [research method](https://github.com/kimihiro64/math-research-template/blob/ebf75751f9dc3562083b158df4a71a843e814144/.research/docs/RESEARCH_METHOD.md) checks full-domain coverage before specialization. The [tensor design guide](https://github.com/kimihiro64/math-research-template/blob/ebf75751f9dc3562083b158df4a71a843e814144/.agents/skills/arithmetic-tensor-geometry/references/design.md) informs our compact recovery and feasibility checks. Its [Lean guide](https://github.com/kimihiro64/math-research-template/blob/ebf75751f9dc3562083b158df4a71a843e814144/.agents/skills/lean-formalization/SKILL.md) includes local build steps, so select only approved static guidance. |
| [lean4-skills](https://github.com/cameronfreer/lean4-skills/tree/3f913c66251b8712bb58e6ce83a453fa96e3f94f) | Complement the template with selected drafting and review references | The [workflow](https://github.com/cameronfreer/lean4-skills/blob/3f913c66251b8712bb58e6ce83a453fa96e3f94f/plugins/lean4/skills/lean4/SKILL.md#L147-L218) can fall back to local Lean even without an MCP. Loading the entire plugin would be inappropriate here. |
| [lean-lsp-mcp 0.33.0](https://github.com/oOo0oOo/lean-lsp-mcp/tree/7932203d79db213852db215835bd79c943bb99b0) | Preferred interactive option for a separately permitted environment | [Goal, hover and diagnostic inspection](https://github.com/oOo0oOo/lean-lsp-mcp/blob/7932203d79db213852db215835bd79c943bb99b0/docs/tools.md), tool filtering and output limits suit focused proof repair. It uses a Lean project and starts a language server. Excluded from this workspace. |
| [lean-tools-mcp](https://github.com/optsuite/lean-tools-mcp/tree/f18fc1b1b0b5164409d245ade0b525d5421af949) | Alternative for a measured concurrency problem elsewhere | The [pool](https://github.com/optsuite/lean-tools-mcp/blob/f18fc1b1b0b5164409d245ade0b525d5421af949/lean_tools_mcp/server.py#L743-L782) and additional tools serve a broader workload. Its special [memory optimization](https://github.com/optsuite/lean-tools-mcp/blob/f18fc1b1b0b5164409d245ade0b525d5421af949/README.md#L171-L192) requires patched Lean. This requirement applies to that optimization specifically. |
| [lefttosolve-cli 0.1.0](https://github.com/aiandcivilization/lefttosolve-cli/tree/c939109a22094c596218fce6395ff809c2f57112) | Optional interactive previews | Useful compact output. Keep structured source evidence in the engine and omit the extra process on repeated lookups. |

The choice between the two Lean servers is based on source and workflow fit. Neither was installed, launched or timed. The proposed [Local Lean execution switch](modules.md#local-lean-execution) defaults to off in every profile, including Formalization. Static drafting and review remain available. A separately authorized environment can opt in to diagnostics. This workspace permits only official upstream verification. Local feedback never supplies an official verdict.

## Wiki MCP live check

The configured Streamable HTTP endpoint was `https://wiki.lefttosolve.com/mcp`. The client exposed 33 tools across domains. Successful read calls included `index_info`, `math_brief` for `ABC.abc`, `frontier`, `search_lemmas`, `get_declaration` and targeted `get_unlocks`. A search for proved lemmas returned declaration 1005890. Opening it identified [the source lemma](https://github.com/lefttosolve2/open-math-agents/blob/2d7e08e8f496e94fa5c41b790fac2a1101818efc/reductions/oeis-a002893.R3.lean#L24-L43). This establishes read access in this session. No write operation or proof check was attempted.

A global request for `get_unlocks` with just a state and limit returned `Provide node, problem_id, or both.` The same tool with `problem_id=ABC.abc`, state `next` and limit 2 returned two of six paths and a continuation offset. For the entire atlas use paged public [Wiki HTTP reads](https://wiki.lefttosolve.com/api/unlocks?state=next&limit=10). Recheck this distinction when negotiating a new server version.

The index changed during an initial capture. We discarded that set and repeated the HTTP capture between two identical `/api/info` responses. The retained build was `2026-12-16T18:59:16.187Z`, LTS revision `2d7e08e8f496e94fa5c41b790fac2a1101818efc`, with 2,494,839 declarations and 52,711 problems. Matching boundary checks guard against obvious drift. Individual public endpoints need not be transactional.

## Does the CLI improve performance?

**It reduces the text an agent reads during broad discovery.** On this sample most savings come from selecting fields. When the same fields are represented in compact tabular JSON the difference is small. A persistent engine can do this locally before any model sees the results.

| Public query | Raw API JSON | Hawktalktech | CLI TOON | Same CLI fields as JSON objects | Same CLI fields as JSON tables |
|---|---:|---:|---:|---:|---:|
| Frontier, max open 1, limit 10 | 8,166 | 2,594 | 724 | 1,066 | 744 |
| Unlocks, next, limit 10 | 1,983 | 1,903 | 446 | 610 | 481 |
| Search Nat.Prime, limit 5 | 1,277 | 871 | 546 | 598 | 552 |
| Declaration 1005890 | 1,926 | 192 | 445 | 437 | 443 |
| **Tokens across four queries** | **13,352** | **5,560** | **2,161** | **2,711** | **2,220** |

TOON saved 83.8% against the original JSON and 2.7% against the same fields in tabular JSON. The first three columns expose different amounts of information. For example, Hawktalktech's declaration response was shorter because it omitted much of the context. The Wiki MCP separately returned 2,569, 962 and 878 text tokens for frontier, search and declaration respectively. That live comparison includes different fields, including source material. It excludes tool schemas and structured side channels.

| Local replay, median by query | Frontier | Unlocks | Search | Declaration |
|---|---:|---:|---:|---:|
| Fresh CLI process, ms | 1,344 | 1,448 | 1,717 | 1,434 |
| CLI dispatch with Python already loaded, ms | 52.4 | 64.6 | 70.8 | 81.2 |
| TOON encoding of selected fields only, ms | 0.262 | 0.219 | 0.220 | 0.276 |
| Tabular JSON encoding of selected fields only, ms | 0.033 | 0.027 | 0.023 | 0.021 |

Windows timings vary. A first pass gave fresh-process medians of 1,277–1,380 ms. These are local replay costs with test instrumentation. Network latency, model time, MCP transport and the cost of follow-up reads are excluded. They cannot establish faster end-to-end solving or lower weekly spend. A prior local catalogue benchmark used Hawktalktech 0.1.3 and SQLite. It measured a different operation and is excluded here.

### What gets lost

* The [CLI projection](https://github.com/aiandcivilization/lefttosolve-cli/blob/c939109a22094c596218fce6395ff809c2f57112/src/lefttosolve_cli/core/wiki.py#L142-L174) kept only the first leaf per frontier row. The ten sampled problems contained eleven leaves. Some identifiers were shortened. The output cannot identify the complete tree.
* [Search formatting](https://github.com/aiandcivilization/lefttosolve-cli/blob/c939109a22094c596218fce6395ff809c2f57112/src/lefttosolve_cli/core/wiki.py#L45-L55) shortened all five sampled signatures and omitted the private flag. One result was private. Retrieve the definition, scope and required attribution before attempting a transfer.
* A separate [ready-page check](https://wiki.lefttosolve.com/api/unlocks?state=ready&limit=2) returned two rows with proof records and no row-level state. The CLI header said `ready` while both rows said `next`. The [schema default](https://github.com/aiandcivilization/lefttosolve-cli/blob/c939109a22094c596218fce6395ff809c2f57112/src/lefttosolve_cli/schemas.py#L319-L328) explains this. One example was `arxiv-2406.01778.R1.H1`. Never classify an item from this preview. A missing state must remain absent or be explicitly qualified by the source page. A conflict requires another source check.

### Repeating the comparison

Use the pinned revisions above. The Windows run used CPython 3.14.3, Typer 0.29.3, Pydantic 2.14.4, requests 2.34.2, rapidfuzz 3.14.7, python-toon 0.2.0 and tiktoken 0.14.0 with `o200k_base`.

1. Save public responses for `/api/frontier?maxOpen=1&limit=10`, `/api/unlocks?state=next&limit=10`, `/api/search?q=Nat.Prime&limit=5` and `/api/decl/1005890` between matching index snapshots. Verify the declaration name and revision. IDs can change on rebuild.
2. Feed the same saved bytes to the CLI's HTTP boundary and the corresponding Hawktalktech Wiki handlers. Disable external traffic during replay. The frontier handler normally omits the max-open filter, so inject the same page explicitly. Compare result IDs and field coverage separately.
3. Count stripped CLI stdout and compact Unicode JSON. Capture the CLI object immediately before encoding, then replace lists of uniform objects with field names and value rows. Reconstruct the objects to check equality. Count that representation independently.
4. Time five fresh process invocations, twenty in-process CLI dispatches and two hundred encodes per query. Check outputs against the original in every trial. Compare medians. Use a separate fixture for the ready-page regression.

Only aggregate measurements and public references belong in the repository. The captured responses and experiment environment remain outside it.

## Collect current public evidence

From the selected private Research project, use `lts-research prepare --target EXACT_ID_OR_PATH` for an assignment. The command can resolve a catalogue declaration, a registered problem ID, a dotted reduction step or its graph path. Use `lts-research prepare` for discovery with One Proof Away or Quick Wins. The command ranks the complete source pool for these strategies before screening up to five paths. For strategies requiring evidence outside these sources, supply an exact assignment or use the existing managed evidence route with verified strategy inputs.

When the Wiki revision is unavailable or behind, an explicitly assigned canonical catalogue leaf (for example `catalogue/ROOT/R1/H1/R2/H2`) may be prepared for **private research only**. The complete pinned Git tree and catalogue are checked, the exact live desk declaration and ancestors are matched, and only the relevant reduction lineage and registered imports are materialized (at most 24 lineage reductions and 48 registered dependency files). Omitted branches are recorded, not inferred solved. Wiki history and lemma coverage are unknown. Exact main, open-PR and desk checks are still required. Automatic discovery, public claiming and delivery cannot use this fallback; refresh full publication evidence before submission. A protocol outage or unverified current main still blocks preparation.

For an assignment from Wiki Frontier or Wiki Reuse, also pass `--origin wiki-frontier` or `--origin wiki-reuse`. The command reports the held assignment without staging a packet.

The collector reads the current public protocol and Wiki guide, pins GitHub main and checks that the Wiki build matches. It compares pinned declarations and definitions, including parents and siblings, against the Wiki dossier, checks desk state and compares actual PR paths across open, closed and merged submissions including batches. It reads the local Vault only for exact-target history. Public searches use the public declaration or problem ID. Prior-attempt replies without structured pagination are marked unconfirmed. Reusable lemma hits are leads until their stated assumptions and applicability have been independently reviewed.

A successful result identifies the exact revision and target, rejected candidates, remaining obligations and the first question. The validated packet is staged atomically at `workspace/current.json` and supporting public evidence stays in the private project. A revision mismatch, incomplete screening or expired capture blocks preparation. Active desk notes can require review. Read the resulting evidence before starting. Use the already-authorized managed or isolated start flow when ready.

The collector uses read-only public requests. It opens no lease and starts no session. Use `--subject physics` or `--subject biology` for the official verifier handoff. Subject-specific research and biology's exact prior-submission review continue through their existing routes. Managed controllers can call `lts_research.lts.collector.prepare(..., stage=False)` for the same packet in memory.

### Cold inventory and recovery

The collector saves public PR pages in `workspace/public-pr-v1.sqlite` under the private project. Pages are ordered by creation time. Each checkpoint binds file names and counts to the exact PR number, base and head. A later preparation reloads completed pages, reads the tail again and rechecks every identity, state, cursor boundary and total. Changes to the head, base or state trigger new path checks for those individual PRs in groups of up to 50. Renames and long lists require a second identity and count check after reading REST pages. An incomplete response, expired refresh or upstream drift leaves novelty unknown. Repeat preparation within the approved budget. Never hand-edit the cache to make screening pass.

A read-only metadata sample returned 291,383 PRs. The initial historical file scan can span many invocations. A 100-row request with file data failed on the oldest page. A 25-row request and two compact identity pages succeeded. These are schema and transport samples. Completion of a full live refresh within the five-minute freshness window is unverified. No research session was started.
