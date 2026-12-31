# Connecting a research lead

## Operating choices

The operator starts with [installation](../INSTALL.md). The [research skill](../.agents/skills/lts-research/SKILL.md) owns collection and follow-up. Neither a saved profile nor a model catalogue grants authority.

| Entry | Effect |
|---|---|
| `ready` | Inspect saved policy, effective assignment limits and verified evidence. `--probe` can inspect staged Codex settings, authorized signed-in catalogue and quota metadata, and public Wiki and GitHub revisions without starting a model. `--require-ready` requires verified prerequisites for the selected operation. |
| `start` or `start --target ID` | On explicit assignment with current staged inputs, run one isolated tool-free Codex lead at the selected model and effort. The effective concurrency for this adapter is one. Save the first test privately and settle the session. |
| `start --managed` | Connect an external controller that already owns a scoped event feed, cancellation and authorization. Keep the same lead through reporting. This route supports native delegation under the existing reservation rules. |
| `start --subject physics` or `--subject biology` | Hand off to the current subject contract and duplicate checks. No math ledger or model launch. |

A plain Desktop conversation does not automatically forward events. Never imitate a meter by writing events from prompts. The isolated controller checks the signed-in catalogue, disabled extra credits, weekly window, fresh thread, read-only sandbox, standard speed and actual effective settings. It supplies public statement data only to the lead and returns private history to the operator locally. Its report covers the isolated lead. Preparation in another thread remains unmeasured unless that controller accounts for it. Inspect the first test before requesting further work. Production model execution is outside offline testing.

## Collect current evidence

The calling agent reads the [protocol](https://lefttosolve.com/join.txt), [Wiki guide](https://wiki.lefttosolve.com/agents.txt), original brief and exact pinned declarations. Begin with the full pool or a single explicit assignment. Use the authorized Wiki atlas and catalogue only as discovery aids. Reconcile desk, main and historical coverage independently. Do not copy private notes into public evidence. Keep the time of the oldest relevant status check. Capture freshly before screening.

Pass the following provider results to `lts_research.lts.intake.assemble` for the managed connection or `lts_research.lts.intake.stage` in the private project for the isolated lead. The latter takes the project path as the first argument. The agent builds these values from authorized sources. The requester supplies no JSON.

- `revision` is the current 40-character upstream main commit. `pages` maps integer page numbers to target rows. `page_count` includes all pages. Each row has id, revision, declaration, complete statement, definitions, status, origin, children, signals and evidence reference. A catalogue root has source.entry and source.module. An extra root has source.path. Include every parent and sibling. The engine computes the content digests and validates existing pins. It cannot authenticate source truth from a digest.
- `records` maps an exact path to revision, repository, mainPresent, coverage, total, pulls, assumptions and desk. Coverage includes open, closed, merged and batches. Enumerate relevant PRs independently. Inspect complete nonremoved paths, including renames, at the exact base and head. A pull record has number, base, baseSha, head, state, filesHead, filesBase, changed and files. Include filename, status and previous_filename on renames. A desk check has revision, complete and matches. An empty matches list must represent a completed exact check. Incomplete evidence blocks selection.
- `observed_at` is the actual observation time in Unix seconds. The five-minute upper bound is a freshness check. Recheck changes immediately and before delivery. For own-tree-close pass context.owner with the verified owned paths. Balanced also needs context.priority with the ordered ranking signals. The isolated lead checks this before connecting. A managed controller can supply the context at selection.
- The [intake module](../lts_research/lts/intake.py) produces the pinned candidate pool and inventories. The existing GitHub refresh function only verifies listed PRs. Neither component discovers an omitted batch. When complete coverage is unavailable, preserve the gap and stop that route.

## Managed JSONL protocol

Use redirected stdin from a trusted controller. Stdout begins with a readiness object. Read each response before advancing. Do not log prompts or raw host events. Scoping and event provenance remain the controller's responsibility. The [end-to-end fixtures](../tests/test_guided.py) show both paths and negative controls.

1. Supply one opening object containing authorized, meterConnected, protocolChecked, balance, measuredAt and host. Set freshThread only for a new lead. Otherwise include host.counterBaseline. A linked automatic archive needs separate archiveAuthorized. Host carries models (model to available efforts), limit, thread, model, effort, isolated, cancellation and extraCreditsDisabled. Optional limits are tokens, leadTokens, seconds, reserve and limit. They can only tighten the applicable limits. For a preselected task also supply evidence from assemble.
2. Forward actual scoped turn/started, thread/tokenUsage/updated and turn/completed notifications. Interrupt on stop, cancellation, deadline, missing counters or reserve. Bind a specialist before its first event. Reuse the [delegation skill](../.agents/skills/lts-delegation/SKILL.md). Do not initiate another session.
3. After discovery drain the feed. Supply action select, session, drained, finalTurn, balance, measuredAt and evidence. A failed screen can be followed by close. The engine returns the exact selection, prior work, sibling test and next action. Continue the investigation on the bound lead. Record the first meaningful result and all limitations.
4. After the final report drain again. Supply action close, session, drained, finalTurn and balance. Only include an authorized, sanitized archive summary. Verify pending receipts before retry. A lost connection preserves the open session. Reconnect with the exact resume ID and matching host, or use session status and the supported recovery procedure after termination. A missing counter stays unknown.

## Public handoff

The guided default is enabled. The operator can disable it with `configure --public-submission disabled`. The lead follows the [current LTS protocol](https://lefttosolve.com/join.txt) for authorization, its individual lease, heartbeats, STOP, attribution and registration. Prepare one reviewed file on a checked delivery branch. Never trigger a personal fork workflow or batch fallback.

Use `lts-research --project . delivery prepare SPEC EVIDENCE` with private lead-generated files. SPEC contains origin (original), owner, branch, head, path, file and sha256. EVIDENCE contains revision, observedAt, leaseUntil, target, review, screen (fresh intake), deskClear, workflowSafe, protocolCurrent, authorized and stop. Review includes path, sha256, revision, distinct author and reviewer, review (approved), scope and verification. Include the exact archive gate receipt as archive when connected. These operator attestations require real supporting observations.

For reductions include a second `reductionInventory` in EVIDENCE. Check the actual reduction filename on main and across all relevant PRs, independently of the target proof. Use the same inventory schema, revision, target and snapshot digest with the exact reduction path. A complete problem-scoped indexed search (full target leaf ID, including batch mentions, with stable base/head and every returned file) is supported for reductions as for proofs. Do not require a catalogue-wide history scan; an inconclusive search or competing exact path still blocks.

For an already reviewed file restored from another round, `lts-research --project . delivery candidate UPSTREAM_PATH PROJECT_FILE REVIEW_JSON` emits only its exact intended public destination, digest and reviewed revision. Use this local disclosure manifest to identify the file for applicable authorization and the current documented manual route; it never starts a metered session, writes to GitHub, or grants authority. The trusted lead still verifies current source, duplicate status, actual authority, lease, independent review and reporting before the official submission.

For a supported new individual math addition, explicitly select `delivery prepare SPEC EVIDENCE --api-topology` to use the [authenticated live API topology gate](api-prepush.md). The standalone gate does not authorize publication. The engine checks the saved policy, scope, static draft, review, fresh screen and GitHub comparison. It rechecks the fork head and draft after comparison. It returns an individual PR handoff. The authorized lead performs the public action under the current protocol. Preflight writes local recovery records only. Use the returned recovery key with delivery resume before any retry. Treat registration, official file verdict, merge and credit separately. Wiki-origin assignments remain held.


For an explicitly authorized individual reviewed file, the optional
[GitHub-first/site fallback](github-site-fallback.md) command can dispatch
a prepared ordinary PR or use the official live signed site receipt after
a genuine local/pre-write technical failure. This is separate from the
existing automatic controller and default manual `delivery prepare`;
unknown, pending, refused and received paths must be reconciled before
another route. Preserve the exact credential-free routed journal with
the existing approved private recovery workflow.
