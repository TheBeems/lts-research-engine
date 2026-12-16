# LTS Research Engine implementation plan

**Planning baseline** — 16 December 2026, [previous plan ae90685](https://github.com/TheBeems/lts-research-engine/tree/ae90685cfd68b85c0ef3f80e91b8c2284e50cbfe). Sprint 00 establishes the development workflow. S01–S10 remain ten planned one-week product sprints for one developer, including tests and review. Re-estimate after S02 and S05, especially the editor and optional Lean integration. Collecting enough independent research outcomes may take longer.

**First usable release** — By S04 a researcher can save a personal profile with network access off, resolve an exact target, search a pinned catalogue and open the evidence behind a shortlist. By S07 a different agent can resume the investigation and propose a falsifiable next step. S10 delivers a distributable research assistant even if the learned recommendations still lack evidence.

[Architecture](../DESIGN.md) · [Module controls](modules.md) · [Test protocol and scorecard](benchmark-protocol.md) · [Prior measurements](evidence.md)

## Delivery sequence

Mark a box only after attaching a commit and the completed sprint scorecard. Dependencies refer to working interfaces. The sequence below assumes one team. S06 can start after S03 and S08 after S03 if more capacity becomes available.

| Done | Sprint | Working demonstration | Requires |
|---|---|---|---|
| [x] | [S00](#s00) | [Engineering foundation and CI](sprint-00.md) with a local guard pending hosted protection | Current prototype |
| [ ] | [S01](#s01) | Reproduce an offline measurement and catch a deliberately bad result | S00 |
| [ ] | [S02](#s02) | Save and reopen a personal profile, then vary mode and strategy | S01 |
| [ ] | [S03](#s03) | Resolve a catalogue root and a nested open hypothesis | S02 |
| [ ] | [S04](#s04) | Search locally, compare providers and expand one result | S03 |
| [ ] | [S05](#s05) | Discover a target and retrieve its live Wiki evidence | S04 |
| [ ] | [S06](#s06) | Resume an interrupted investigation from a private Vault | S03 |
| [ ] | [S07](#s07) | Test a research route and demonstrate optional Lean diagnostics | S05, S06 |
| [ ] | [S08](#s08) | Match an official verdict to the precise file and attempt | S03 |
| [ ] | [S09](#s09) | Compare strategies without changing live decisions | S07, S08 |
| [ ] | [S10](#s10) | Customize a template in the editor and complete a research session | S01–S09 |

The numbers in S01–S10 are **proposed acceptance targets**. S01 freezes workloads and S02 records the first calibration. Record a missed target as a miss. Preserve the old threshold and rationale when revising a future target. Correctness, privacy and verification requirements apply even if a faster or shorter result would otherwise pass.

Each sprint ends with a working demo, automated regression cases, a baseline comparison and one release decision. Use the [shared protocol](benchmark-protocol.md) for measurements and the [PR checklist](../.github/pull_request_template.md) for every change. S01–S10 describe proposed interfaces.

<a name="s00"></a>
## S00 · Engineering foundation

**Build.** Establish [engineering rules](../AGENTS.md), a [contribution guide](../CONTRIBUTING.md), a [changelog](../CHANGELOG.md) covering existing history, a PR template and an [architecture decision template](decisions/template.md). Run the offline suites in read-only CI. Configure squash-only merging, title defaults and branch cleanup. Require PRs and successful checks in the workflow. Track hosted enforcement separately in [ADR 0001](decisions/0001-delivery.md).

- **Functionality.** Check the policy and profile suites. Reject a malformed PR title, missing changelog update and changes to the remote main ref. Accept a topic branch. Review the final diff, verify the CI run for the PR head, squash-merge and check the resulting main commit and branch cleanup.
- **Performance.** Compare 20 fresh processes per command for the explicit suites and automatic discovery. Record median and p95. Exclude runner queuing and tool setup. Bound the hosted job to five minutes.
- **Token efficiency.** Count the root instructions with `o200k_base`. Keep them below 1,500 tokens by linking specialist material. Require zero model calls during automated checks.

**Exit evidence.** See the [Sprint 00 scorecard](sprint-00.md) for timings, verification and the scope of the local push guard. Hosted protection remains a separate follow-up because the private repository's current plan does not support it.

<a name="s01"></a>
## S01 · Reproducible tests and cost accounting

**Build.** Create the Python package, a minimal `lts-research` CLI, a deterministic fixture generator and an offline benchmark runner. Extend the Sprint 00 CI workflow with the new offline tests while keeping both Node suites active. Define versioned records for requests, source observations, model usage and benchmark results. Capture the effective module digest, profile revision, mode, strategy and local execution state independently. Start with one command that reproduces a checked result from a clean checkout.

- **Functionality.** Run the existing 20 policy checks and the profile example suite. Generate fixtures twice and compare hashes. Inject a wrong target, duplicate usage event, missing child-agent measurement and corrupted result. Reject wrong evidence, count duplicates once and propagate unknown costs.
- **Performance.** Replay 10,000 synthetic events with metrics off and on. Target at most 5% median overhead in the collection path, excluding offline tokenization. Report cold startup, peak memory and the slowest operation separately.
- **Token efficiency.** Independently calculate totals for a fixed transcript with cached input, uncached input, output, tool responses and two agents. Require exact agreement with provider counters on the synthetic cases. The benchmark reporter adds zero tokens to the agent transcript.

**Exit evidence.** A reference run, hashes, a machine-readable result and a failed negative control. Further sprint reports use the same schema.

### First week

| Day | Implementation task | Evidence to review |
|---|---|---|
| 1 | Set up package, test discovery and the offline entry point. Record the current Node results. | Clean-checkout smoke test and dependency list |
| 2 | Generate target, query and event fixtures. Freeze the seed, manifest and independent boundary examples. | Equal digests across two builds |
| 3 | Implement event accounting, redaction and missing-data handling. | Hand-calculated totals and negative controls |
| 4 | Add identical-input timing, memory and tokenizer comparisons. | First machine-readable baseline with environment details |
| 5 | Run the demo from a clean directory, review failures and set the next sprint's reference build. | Completed scorecard and linked regression cases |

<a name="s02"></a>
## S02 · Personal profiles and independent run controls

**Build.** Implement the [profile contract](modules.md) and a local CLI editor backed by an atomic, versioned store. Ship [Quick research, Deep research and Formalization](../examples/profiles.json) as immutable templates. Support starting empty, selecting providers, ordering routes, assigning guides by role and setting storage, learning, output and performance preferences. Add save, save as, list, rename, duplicate, delete, reset, import, export and `profile explain`. Surface the local Lean switch with a default of off. Keep the executable backend unavailable until S07.

Keep [mode and search strategy](../examples/run.json) outside the profile. Resolve all three inputs into a run record. Preview permissions, unavailable operations and fallback choices before provider startup.

- **Functionality.** Cross the three templates and one personal profile with all three modes and nine strategies (108 combinations). Check preserved choices, including explicit missing-input messages. Save, restart and reopen. Inject a name collision, interrupted write, stale edit and v1 import. Verify personal edits leave templates unchanged. Remove each provider in turn. Use spies to require zero processes, credential reads or network calls for disabled modules. Missing, imported and default Lean settings must resolve to off.
- **Performance.** Resolve every role against 100 synthetic provider registrations. Target warm p95 under 10 ms and fresh CLI p95 under 500 ms. Target save and reopen under 100 ms p95 with 100 personal profiles in the store, excluding CLI startup.
- **Token efficiency.** Compare a role's visible schemas with all installed schemas. Require zero disabled schemas and at least 50% fewer schema tokens for the benchmark scout. Editing or switching a profile requires zero model calls. Never send the full profile library to the model.

**Exit evidence.** Demonstrate a personal copy of Deep research with Hawktalktech disabled and snapshot fallback after disabling SQLite. Switch between Focused and Quick, then One Proof Away and Counterexample, keeping the same saved revision. Include persistence, access and negative test results.

<a name="s03"></a>
## S03 · Exact targets and proof dependencies

**Build.** Add `snapshot import` and `target explain`. Resolve catalogue roots by pinned entry, module and declaration, extra statements by path and digest, and reduction leaves by their complete parent chain. Store each branch and sibling separately. Distinguish discovery, eligibility, verified progress and closure. Implement separate effort policies and candidate ranking. Apply a direct assignment ahead of discovery without changing the saved strategy.

- **Functionality.** Use a reviewed answer key covering catalogue roots without statement files, extra roots, nested leaves, identical text on different paths, existing ancestor proofs, refuted roots, held Wiki assignments and mixed revisions. Require exact equality of expected IDs, eligibility reasons and dependencies. Inject a missing page and a changed definition. Both must invalidate affected conclusions. Test all nine strategy rankings against labelled candidates, missing inputs and an assigned target. With fixed inputs and strategy, changing mode alone must preserve the initial ranking.
- **Performance.** Resolve the 10,000-path fixture against in-memory indexes. Target under 1 s p95 for a full pass and under 5 ms p95 for one warm lookup. Change a single parent and compare affected descendants with a complete rebuild.
- **Token efficiency.** Compare a target explanation with the full graph dump. Reduce routing text by at least 60% over the fixture set while preserving the exact path, revision, blockers, sibling count and evidence references. Opening the declaration must reproduce the complete statement and hypotheses byte for byte.

**Exit evidence.** An expected-versus-actual coverage report with zero lost eligible paths, zero invented closures and a regression for the catalogue-root omission.

<a name="s04"></a>
## S04 · Offline search and compact results

**Build.** Add a rebuildable SQLite FTS5 catalogue, exact-ID lookup, symbolic search and compact JSON tables with explicit expansion. Implement optional Hawktalktech `lts_find_problems` over a persistent stdio session. Keep its database separate. Make native SQLite, Hawktalktech and flat snapshots independently selectable. Honor cache, incremental refresh and adaptive output preferences. Support the same search and detail requests through the core CLI and the engine's read-only MCP facade.

- **Functionality.** Compare ordered IDs, counts, pagination, status and provenance against a simple reference implementation on the shared query subset. Include a symbol-only query, Unicode, ties, misses and stale caches. Check offline access with no MCP installed. Compare incremental refresh with full rebuild, including deletion and revision changes. One provider's missing capability must remain visible.
- **Performance.** Replay 16 queries on the 4,000-record catalogue and repeat at 40,000. Target warm p95 under 20 ms at 4,000 and 75 ms at 40,000 for the native index. Report MCP process startup and steady-state latency separately. Compare query plans before and after statistics maintenance on disposable copies.
- **Token efficiency.** Compare top-five full pages with compact results plus one detail per nonempty page. Target at least 50% fewer response tokens. Repeat with zero, two, four and five details. Switch to a full projection for tasks that need all rows and cap the excess over a single full page at 5%.

**Exit evidence.** Offline alpha. A clean machine can import, search and expand one record without an account. Publish the size/latency curve and the measured point at which compact output loses its advantage.

<a name="s05"></a>
## S05 · Wiki discovery and optional CLI previews

**Build.** Add the Wiki MCP for briefs, failures, lemma search, declarations and targeted unlocks. Use paged Wiki HTTP for the global atlas. Add optional CLI previews for search and frontier only. Honor per-role provider ordering, read sharing and disabled sources. Preserve source evidence before rendering and share compatible reads across agents.

- **Functionality.** Replay all four [integration cases](evidence.md). Inject a ready page with a missing row state, a shortened ID, a private lemma, changed index revision, timeout, rate limit and denied access. Never promote a preview to verified evidence. Separately smoke-test live discovery, a public brief, a scoped unlock and a full declaration. Record the observed revision and any unavailable endpoint.
- **Performance.** Send 20 simultaneous identical requests to a delayed fixture provider and require one source fetch. Repeat with two privacy scopes and require isolation. Target under 25 ms p95 local processing overhead for a ten-row response on the native path. Report live network, retries and optional CLI startup separately.
- **Token efficiency.** Replay shortlist → select → full declaration against a raw-response baseline. Target at least 40% fewer total response tokens including the detail call. Check exact signature, privacy marker, source, attribution and revision. Count tool schemas and duplicate cross-role responses separately.

**Exit evidence.** A read-only live discovery report plus deterministic outage tests. If the live endpoint is unavailable, ship the offline path and mark the affected integration unverified.

<a name="s06"></a>
## S06 · Private Vault and reliable recovery

**Build.** Implement `vault import --dry-run`, append-only attempt records, content-addressed artifacts, rebuildable private search and `resume`. Each attempt records the mechanism, scope, falsifier, observed break, surviving facts and the next distinct test. Import into a new workspace without modifying original archives.

- **Functionality.** Stop midway through a write, reopen in a fresh process, remove the search index and rebuild it. Recover the exact artifact and first unresolved dependency. Change a digest, revision or assumption and require revalidation. A near match may suggest an analogy only. Verify no Vault writes with read-only history and no private research persistence with history disabled. Personal settings must survive both cases. Deleting a profile must preserve the archive.
- **Performance.** Test 1,000 and 10,000 attempts. At 10,000 target a warm p95 lookup under 50 ms, a complete resume with the selected 1 MiB artifact verified under 500 ms p95 and an index rebuild under 30 s. Record bytes read and stored.
- **Token efficiency.** On 20 unseen handoffs compare plan, report and declaration with a resume summary plus mandatory source reads. Target 50% fewer tokens for the initial handoff and 25% fewer through the first correct next experiment. Require every scoped claim, blocker and evidence link in the answer key.

**Exit evidence.** A second process can resume without the original conversation. Include the recovery trace, a privacy audit and a full comparison of source and restored hashes.

<a name="s07"></a>
## S07 · Scientific method, independent review and optional local Lean

**Build.** Load individually approved references from the research template and Lean4 Skills. Implement `research next`, one active proof route, rival mechanisms, predictions, stop rules, static Lean drafting and a separate review handoff. Preserve a manual path with all guides disabled. Implement the [local Lean switch](modules.md#local-lean-execution) separately. Support one selected backend, role checks, explicit start, cancellation and shutdown. Prioritize Lean LSP MCP. Keep Lean Tools MCP unavailable until its adapter passes the same tests.

- **Functionality.** Run 24 labelled cases covering finite indices with unbounded values, false helpers, lost assumptions, an unresolved sibling, wrong imports and a repeated timeout. Require the exact remaining obligation and a relevant falsification test. The independent reviewer must receive the original requirements before the proposal. Use a fake adapter to exercise off, denied, unavailable and allowed states. Check zero unauthorized starts, immediate shutdown on disable and no promotion of diagnostics. In a separately authorized environment only, demonstrate one pinned project diagnostic end to end before declaring the backend usable. No Lean process may run in this workspace.
- **Performance.** Select guidance and assemble a handoff from 100 registered excerpts and a 1,000-node graph. Target under 100 ms p95 locally. Measure time to first useful experiment separately in the paired agent pilot. Require zero backend startup cost while off. Measure cold launch, warm diagnostic p95, peak memory and teardown separately per permitted backend. Require zero orphan workers over 20 simulated on/off cycles.
- **Token efficiency.** Compare loading all permitted references with one selected excerpt plus justified follow-ups. Target at least 60% fewer guide tokens and 20% fewer uncached input plus output tokens through the first correct test. Score the same cases blind. Preserve detection of every critical scope error and record extra reads and corrections. Require zero local-tool tokens while off. For 20 synthetic diagnostic changes, target 50% fewer tokens than full logs while retaining exact locations and failing messages.

**Exit evidence.** Research beta. Demonstrate a failed approach, a preserved weaker result and a new test that directly addresses the break. Publish only synthetic examples and aggregate evaluation. Label simulated and live backend results separately. Ship static drafting if live execution remains unverified.

<a name="s08"></a>
## S08 · Official verification and trustworthy outcomes

**Build.** Add a read-only GitHub evidence adapter and `verification explain`. Bind observations to upstream repository, exact commit, path, run and attempt. Track proof verdict, independent review, merge, attribution and points as separate events. Deliver only changed observations to the relevant role.

- **Functionality.** Replay pending, skipped, wrong-head, wrong-file, cancelled, infrastructure failure, proof rejection, new attempt, per-file batch and accepted cases. Inject a successful local diagnostic with a missing or rejected upstream verdict. It must never become official acceptance. An accepted reduction with open siblings cannot close a root. Require exactly one counted result after duplicate and out-of-order receipts. Cross-check a public historical file against upstream evidence when available.
- **Performance.** Replay 10,000 events in under 2 s p95 and process an unchanged observation in under 10 ms p95 locally. Reuse unchanged heads. Record API requests and backoff separately from processing time.
- **Token efficiency.** Feed 100 identical polls followed by one changed diagnostic. Require zero model calls and zero model-facing tokens for duplicates after initialization. Target at least 80% fewer tokens than forwarding every observation. Preserve the exact diagnostic and evidence pointer on change.

**Exit evidence.** An idempotent outcome ledger with no false acceptances or double counts. No workflow trigger, local Lean execution, claim or submission is part of this sprint.

<a name="s09"></a>
## S09 · Learning from attempts without changing live decisions

**Build.** Connect the Vault and outcome ledger to the [existing advisory policy](../policy.mjs). Record eligible alternatives, chosen skill version, forecast, actual cost and outcome. Compare like-for-like effective module sets, research modes and strategies. Keep a profile rename from splitting a cohort. Never let a recommendation change the profile or its Lean switch. Separate exact repeats from changed mechanisms. Add a versioned skill-improvement proposal with regression cases and a rollback path.

- **Functionality.** Keep all existing policy checks. Add time splits, shared-construction leakage, duplicate receipts, new method versions, delayed outcomes, missing costs, changed dependencies and withdrawn verification. Require no automatic promotion. In observation mode the live choice must match the frozen baseline exactly.
- **Performance.** Replay 10,000 decisions in under 3 s p95 and produce an indexed recommendation under 50 ms p95. Measure overhead with scoring off versus observation enabled. Target under 5% extra elapsed time on the fixed research trace.
- **Token efficiency.** Observation runs outside the model and adds zero prompt tokens. For a simulated advice view, cap the initial recommendation at 150 tokens plus a reference. Compare full-session spend, repeated experiments and verified progress on held-out families. A shorter failed attempt is not a win.

**Exit evidence.** A report identifying which cases have sufficient evidence, which remain uncertain and why. Freeze the [prospective evaluation](benchmark-protocol.md#prospective) before offering learned advice. Keep the baseline if evidence is insufficient.

<a name="s10"></a>
## S10 · Distribution and end-to-end evaluation

**Build.** Package the CLI and optional MCP entry point, document setup and recovery, and deliver a local profile editor with module switches, provider order, role-specific skills, save as, a local Lean toggle and an effective access preview. Place mode and strategy on the run screen. Keep the evidence and cost views read-only. Verify clean installation and removal on Windows and Linux. Ship only synthetic fixtures and reviewed public references.

- **Functionality.** On both platforms try all three templates and a blank start with optional services present and absent. Save a custom profile in the editor, restart, change mode and strategy separately, then reload it from the CLI. Check local Lean starts off, remains off in Formalization and displays policy denials accurately. Exercise offline search → exact target → Vault checkpoint → fresh resume → independent review → historical verdict → outcome report. Check UI and CLI agree. Inspect the distribution for private paths, credentials, data and owner-specific defaults.
- **Performance.** On the reference machines target first offline shortlist within 2 s p95 after import and warm repeat within 100 ms p95. Run a one-hour simulated session with bounded caches and verify no orphan workers. Target opening a saved profile in the running editor within 200 ms p95 with 100 entries. Compare peak memory, cold startup, network reads and total time with the frozen reference.
- **Token efficiency.** Run the paired end-to-end evaluation on unseen tasks. Target 25% lower aggregate uncached input plus output at equal or better correct-task completion, zero new critical omissions and unchanged independent review coverage. Include every role, retry and expansion. Report real official outcomes separately from replay scores.

**Exit evidence.** A release candidate, reproducible scorecard, known limitations and rollback instructions. Ship only verified profiles. Label unmeasured savings as unknown and keep learning in observation mode until the prospective study qualifies it.

## Scope after the first release

Revisit semantic retrieval only if the held-out evidence shows important misses after exact, structural and lexical search. Expand optional Lean backends only with evidence from an explicitly permitted environment. Automated submission, unattended publication, private-data sharing and autonomous modification of skills or permissions are outside this plan.
