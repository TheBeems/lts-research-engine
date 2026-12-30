# Selecting modules

[Design](../DESIGN.md) · [Example profiles](../lts_research/templates/profiles.json) · [Evidence and alternatives](evidence.md)

The CLI implements settings, permission previews and run selection. The [local browser editor](sprint-10b.md) shares these settings. Live model dispatch remains planned. Preview results reflect declarations only. No adapters, models or credentials are probed.

<a name="cli"></a>
## Use the CLI

Run these commands from the checkout with Python 3.11 or newer. This PowerShell example creates a personal copy, changes the scout's search source and freezes a configuration for later inspection. Use a fresh name on repeat runs.

```powershell
$p = python -m lts_research profile save-as deep-research "My research" --disable hawktalk | ConvertFrom-Json
python -m lts_research profile explain $p.id --role scout
python -m lts_research profile edit $p.id --revision 1 --disable sqlite
python -m lts_research run select --profile $p.id --team solo --mode focused --strategy one-proof-away
python -m lts_research run select --team advanced
python -m lts_research run select --mode quick
$run = python -m lts_research run bind --strategy counterexample | ConvertFrom-Json
python -m lts_research run show $run.runId
```

The scout first sees SQLite with a snapshot fallback. Revision 2 retains only the snapshot for search. The team, mode and strategy change independently. `run preview` leaves the selection alone. `run select` remembers it. `run bind` also saves the resolved permissions, revisions and digests under a new run ID. None starts research. Inspect `missingInputs` before proceeding. A new selection starts with Quick research, Balanced, Focused and One Proof Away. Use `run preview --file examples/run.json` for a complete document. A v1 run opens in Solo.

Use `python -m lts_research` followed by a command below. Replace ID with the value from `list` and N with the current revision from `show`. Both `profile` and `team` support the same lifecycle.

| Command after the group name | Result |
|---|---|
| `new NAME`, `list`, `show ID`, `explain ID` | Start empty or with a solo lead, list available choices, inspect settings or preview access. |
| `save-as ID NAME` or `duplicate ID NAME` | Create an independent copy. Templates are read-only. |
| `edit ID --revision N` or `save ID --revision N` | Apply edits in one transaction. Reopen stale revisions before retrying. |
| `rename ID NAME --revision N`, `reset ID --revision N` | Keep the ID. Reset restores the original template or the blank or solo starting point for new and imported items. |
| `export ID FILE`, `import FILE [--name NAME]` | Write a new JSON file or validate and import as personal copies with new IDs. Imported profiles always start with Lean off. |
| `delete ID --revision N --confirm` | Remove the choice from the list. Revisions and pinned previews remain. Explicitly replace a deleted selection. |

For a copy or edit, repeat `--set /field/subfield JSON` to replace values, including whole arrays. Remove an optional field with `--unset /path`. For example, try these in PowerShell 7.3 or newer.

```powershell
python -m lts_research profile save-as deep-research "Offline" --set /network false --set /routes/problem.search '["snapshot","sqlite"]'
python -m lts_research team save-as solo "Pair" --set /specialists/reducer '{"model":"gpt-6.3-astra","reasoningEffort":"high"}' --set /maxActiveAgents 2
python -m lts_research team explain advanced --unavailable-model gpt-6.3-astra --limit 2
```

Use `--enable` or `--disable` to change provider selection. Routes and role grants remain separate. Use `--unavailable-provider sqlite` with `profile explain` to simulate an outage. The `--lean on` preference requires a configured role and remains an offline request until the CLI backend is explicitly configured in a private project. See [local Lean](../INSTALL.md#optional-local-lean). Use `--lean off` to clear the request.

The private settings file is `lts-research/settings.sqlite3` under LocalAppData on Windows or XDG_CONFIG_HOME on other platforms, falling back to `~/.config`. Use `--config-dir DIRECTORY` before the command group to isolate a session. This database holds settings even when research storage is off or the SQLite search provider is disabled. Keep it and personal exports outside Git.

## Build a personal profile

1. Open **Profiles** and choose **New** or copy **Quick research**, **Deep research** or **Formalization**. New starts with no modules, no network, no history, no learning and local Lean off. An empty selection is valid for manual work.
2. Select sources individually. For each task, put compatible sources in preference order. Choose each role's operations and guidance separately. For instance, a reviewer may read a declaration while the scout may search the catalogue.
3. Choose history, learning, output detail and performance options. Expand **Local Lean execution** only for local diagnostics. The preview distinguishes selected, available and denied modules and shows data destinations and persistence.
4. Choose **Save as**, enter a personal name and select the new profile. In **Run**, choose an [agent team](orchestration.md), research mode and search strategy independently. Changes to run controls never mark the profile as edited.

The editor shows plain names first and technical IDs under details. The CLI and editor write the same versioned configuration. Opening the editor, saving or switching profiles must never launch a provider or download a dependency.

### What gets saved

| Setting | Meaning |
|---|---|
| `network` | Allow public reads by explicitly selected providers. A false value rules out remote calls even through an intermediary. |
| `providers` | Exactly the eligible data sources. Installation alone grants no access. Each can be enabled independently. |
| `routes` | Ordered source choices for each operation. The first compatible, available source wins. An empty list turns that operation off. |
| `roles.*.operations` | Which configured operations a role may request. A profile does not spawn agents. |
| `roles.*.skills` | Individual guidance selections for that role. An empty list allows research without a skill pack. |
| `storage` | `none` keeps session state in memory, `vault-read` permits historical retrieval, `vault` also permits local append through the lead. The public catalogue is separate. |
| `learning` | `off` disables observation and experimental instructions. `observe` keeps a local journal and gives advice on request. `evolve` adds [reversible instruction trials](decisions/0021-private-observer.md). Both enabled modes need writable private storage. |
| `output` | `compact` for shortlists, `full` for complete available evidence, `adaptive` to choose by operation and expected expansions, `native` for provider-specific previews. |
| `localLean` | `enabled` defaults to false. Select one backend and the roles eligible to request diagnostics. Static reference skills are independent. |
| `performance` | Optional preferences for session caching, incremental public refresh, sharing identical reads, on-demand guides and usage reporting. Defaults are documented below. |

**Example.** Copy Deep research as *My number theory setup*. Disable Hawktalktech, retain local SQLite and the Wiki, choose read-only Vault access, switch learning off and remove the tensor guide. A search now uses SQLite with a snapshot fallback. For fully offline work disable network access. CLI previews can be added independently by selecting `lts-cli` and granting the two preview operations to a role.

**Optional controls.** Default to `cache: true`, `incrementalSync: false`, `shareReads: true`, `onDemandSkills: true` and `usageReport: true` under `performance`. Disabling the session cache still allows an explicitly selected local database. Incremental refresh applies only to authorized public sync. Share reads only within the same trust boundary. Turning off on-demand loading preloads only the role's selected material. Hiding the usage report leaves mandatory spending checks in place. Never persist private history when storage is disabled.

### Save, reopen and share

* Keep user profiles under the user's local application configuration directory, separate from the Vault and the repository. Saving settings works even with `storage: none`. Store stable ID, display name, revision, schema version and selected settings. Store no tokens, credentials, proof contents or machine-specific command lines.
* Built-in templates are immutable. Copying produces an independent personal profile. Validate before an atomic save. Reject an empty or conflicting name and detect a stale edit. Rename retains the ID. Support duplicate, reset to the source template, export, import and delete with explicit confirmation. Deleting a profile preserves research history and the record of past runs.
* Schema v2 uses the [three examples](../lts_research/templates/profiles.json). Preserve older v1 selections by importing each as a personal copy with Lean off. Surface unknown providers for repair. Never silently replace a user's settings with the closest template. Imported profiles start with local execution off, even if it was enabled on the source machine.
* A run binds the profile ID, revision and effective configuration digest. Ordinary edits affect the next run. Stopping an active module or revoking permission cancels its pending operations and invalidates affected routes immediately.

### Independent run choices

The [v2 run document](../examples/run.json) contains `profileId`, `teamId`, `researchMode` and `searchStrategy`. Resolve the two saved revisions at start. The module profile schema stays at v2 and excludes the team, mode and strategy. Remember last-used controls separately. Changing a profile never resets them. An explicit strategy wins over any suggested default.

| Run choice | Values |
|---|---|
| Team (`teamId`) | `solo`, `balanced`, `advanced` or a saved personal team. [Map specialists to module roles](orchestration.md#access-and-isolation) before use. |
| Effort and stop conditions (`researchMode`) | `quick`, `focused`, `persistent` |
| Candidate selection (`searchStrategy`) | `quick-wins`, `one-proof-away`, `counterexample`, `finite-certified`, `own-tree-close`, `lemma-transfer`, `high-impact`, `reuse-close`, `balanced` |

For example, run *My number theory setup* in Focused mode with One Proof Away. Switch only the strategy to Counterexample, then only the mode to Quick. All three runs use the same profile revision. A strategy may require more inputs than the profile supplies. For Own Tree Close without owner evidence, explain the gap and let the user provide evidence, change the strategy or edit the profile. Never switch implicitly.

A provider named in a route but omitted from `providers` is disabled. A known disabled source is skipped. Unknown names, invalid combinations, unknown capabilities, unsupported schema versions and duplicate keys are configuration errors. Validate the whole profile before any I/O to providers. Never enable a missing dependency automatically.

## A small interface for each integration

Each integration declares a stable ID, version, supported operations, source domains, data classes, side effects, transport, limits and result schema. A reviewed local registry maps the ID to an adapter and a pinned implementation. User settings contain no arbitrary shell commands or credentials.

| Provider | Operations | Boundary |
|---|---|---|
| `snapshot` | `problem.search`, `atlas.list` | Local, explicitly imported revision. Only answer from sections actually present. |
| `sqlite` | `problem.search` | Engine-owned local FTS5 catalogue, independently selectable from Hawktalktech. |
| `left-to-solve` | Official public reads in native chat | Select an existing global registration with `setup codex --official-mcp read` in an online project. Use `off` to revoke. Inspect `chat status` → `officialMcp`. Visibility and reachability require host evidence. |
| `hawktalk` | Local supplemental tools | The stored grant controls project registration. For offline CLI searches explicitly select sqlite or snapshot. |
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

For example, the Deep research scout asks for the global one-proof-away atlas. The engine calls `wiki-http`, checks that the build stayed stable and stores exact paths. For a selected root it can then request one Wiki MCP brief. A later question about that same root reuses the brief when still current. If the Wiki is disabled, an imported atlas still supports offline prioritization with its date visible.

### History, performance and learning are independent choices

Record profile ID and revision, research mode, search strategy, effective local execution, the **effective** provider, data revision, skill revision, policy version, operation, cache hit, latency, returned size, number of follow-up reads, available alternatives and actual agent usage when available. Keep private measurements local. If storage is disabled, show session totals and discard them on exit. Never infer zero cost from missing measurements.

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

The template offers additional guides. Bootstrap, submission, feedback and external publication are outside the research templates. The original Lean guides include execution steps. Use reviewed static extracts for this project and exclude scripts, hooks, build commands, automatic commits, remote search and tool fallbacks. If a guide cannot be separated from a prohibited action, leave it unavailable. A missing guide never relaxes the proof requirements.

### Local Lean execution

**Off by default.** Each template stores `localLean.enabled: false`. Missing settings resolve to off. Reject non-boolean values. Selecting a backend, a formalizer role, a skill, a mode or a strategy cannot enable it.

| Requested | Environment and role | Effective behavior |
|---|---|---|
| Off | Any | Static drafting and review only. No local process, probe, tool schema, background worker or fallback. |
| On | Project policy, user permissions or the selected role prohibit execution | Show **Blocked** and the reason. Keep static guidance available. Do not start a tool. |
| On | Authorized, but selected backend or pinned project unavailable | Show **Unavailable**. No installation, toolchain replacement or automatic backend switch. |
| On | Authorized, role selected, backend ready | Offer local goal inspection, hover and diagnostics for the pinned project. Start only on an explicit request. |

For a permitted workspace, the following is a **fragment of a personal profile** after deliberately switching on local diagnostics.

```json
{
  "localLean": {
    "enabled": true,
    "backend": "lean-lsp-mcp",
    "roles": ["formalizer"]
  }
}
```

Select exactly one backend when enabled. Prefer `lean-lsp-mcp`. Offer `lean-tools-mcp` as an alternative for measured concurrency needs. The switch does not enable remote search, patching, setup, publication or additional model services. Require a trusted project, compatible pinned toolchain and resource limits. A saved opt-in on this machine remains subject to each project's policy. Switching off ends the engine-owned session and withdraws its operations immediately.

Keep local feedback under `local-diagnostic` with toolchain, input digest and revision. It cannot change `verification.read`, count as an accepted solution or generate an official receipt. Only the exact upstream LTS file verdict establishes official acceptance. The current development workspace permits upstream-only verification. Exercise enabled behavior here with a fake adapter and no Lean process.

## Acceptance checks for the future runtime

* Remove each provider in turn. Its process, network requests and credential reads must all stay at zero. A disabled primary can use only a compatible, explicitly listed alternative.
* Change a snapshot halfway through pagination. Reject the combined result. Preserve the last complete snapshot with its original age.
* Feed a shortened identifier, missing private marker, mismatched atlas state or changed definition into a preview. None may promote an item to an eligible or verified target.
* Disable the Vault. Reopening the session must not retrieve private history. With read-only history, compare the pre-run and post-run archive digests.
* Test all templates and a personal profile across teams, modes and strategies. Save, restart and rename. Compare settings and confirm the other three controls stay unchanged.
* Request Lean while off, denied, unavailable and permitted. Use a fake worker to check launch, role boundaries, shutdown and separation of local feedback from official evidence.
* Repeat an operation through two roles. Measure one compatible source fetch and preserve the reviewer's independent starting context.
* Run the same task with and without optional modules. Compare full-session tokens and verified progress as well as request latency.
