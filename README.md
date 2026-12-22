# LTS Research Engine

A local research assistant for [Left to Solve](https://lefttosolve.com/). Start with the [research guide for agents](AGENTS.md).

## Start a research session

Open your private project and say **Start LTS research** or **Work on LTS <exact ID or path>**. On a [new computer](#new-computer), install the engine first.

The [research skill](.agents/skills/lts-research/SKILL.md) checks readiness, screens for duplicate work and retrieves prior results. Tracked sessions need a host that can report usage for this session. Choose Autonomous once per project configuration to have the lead submit eligible results automatically.

## New computer

Copy this message into an agent that can install software and work with files on your computer. You can start with an empty folder. The agent handles the download and setup.

```text
Set up LTS Research Engine on this computer so I can do research.
Get it from https://github.com/TheBeems/lts-research-engine using Git over HTTPS.
Follow “First installation” in INSTALL.md. Install anything missing,
connect both MCP services and check the skills and five agents. Keep my work private.
Show me which folder to open and what to say next.
Stop before starting research, spending credits or submitting anything.
```

If the repository is already open, say **Install LTS Research**. The agent follows the [installation guide](INSTALL.md) and [installation skill](.agents/skills/lts-install/SKILL.md).

[Developer guide](DEVELOPER.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Decisions](docs/decisions/0001-delivery.md)

## Choose the assignment

| Request | Where to begin |
|---|---|
| Install or repair | Follow [guided install](INSTALL.md) and stop after verification. |
| Start LTS research | Open the selected private project and run `lts-research next`. The first assignment is a trial. |
| Work on LTS <exact ID or path> | Use the same private project. Pass the unchanged value to `--target` at readiness and startup. |
| Develop the engine | Work in the checkout using [DEVELOPER.md](DEVELOPER.md). |

Installation offers an optional private GitHub Vault. A fresh guided installation selects Research only, Research Five, Focused and One Proof Away. Existing projects keep their selections. Follow the [research skill](.agents/skills/lts-research/SKILL.md) to choose the approved budget controls. Plain `start` is a separate isolated test. Local Lean and paid extra credits are disabled.

## First chat

The agent runs `lts-research trial` once. It checks local installation and exercises the controller on a synthetic mathematics fixture in temporary storage with a ten-minute deadline. No live model, claim, paid usage, archive PR or submission is possible in this exercise. The local receipt in `vault/first-trial.json` keeps the exact assignment for later. Live models, budget, protocols and provider connections remain unverified until separately checked. Repeat a failed trial before proceeding.

## Choose settings in chat

Say “Use Quick mode and Quick Wins, leave 40% of my week and finish within 30 minutes.” The agent translates these choices, presents the effective settings and asks for missing approvals together. `lts-research settings --text` explains the options. JSON also includes worker details and selection IDs. Confirm the settings and choose **Research only** for private research or **Autonomous** for eligible individual original mathematics contributions. A legacy publication flag alone grants no authority. A change to the approved settings requires confirmation again. Ask to start in a subsequent message.

## Periodic weekly checks

After the trial, say “Use Autonomous, keep 30% of my week, check between turns and submit independently reviewed proofs, counterexamples and first statements automatically.” The agent records this once with `confirm --delivery autonomous --periodic`. On each subsequent **Start LTS research** request it runs `lts-research start --auto`. No separate approval is needed per problem or PR. Choose `confirm --delivery research-only --periodic` to keep work private.

The weekly reserve and time limit are sufficient for a periodic round. Tokens are still measured. To add an aggregate cap use `configure --tokens N`. To remove an existing cap use `configure --no-token-limit`. Changing saved limits invalidates confirmation. For one round, pass stricter limits to `ready` and `start` instead. Hard host controls still require numeric ceilings.

Codex reads the signed-in weekly allowance before starting a thread, around evidence collection, before and after each lead or specialist turn and at closeout. At or below the reserve no new work starts. A turn in progress or usage elsewhere can cross the floor. Token counters are observed after replies and during streaming. Missing or inconsistent data stops progress. A new account or weekly window requires a fresh decision. Paid credits remain disabled by policy and available paid credits block this route.

Budget control is separate from the two submission modes. With **Research only** the periodic controller keeps work private. With **Autonomous** it can register Wiki attempts, acquire desk leases, publish a branch on your existing GitHub fork and open one PR for an independently reviewed original proof, counterexample or first statement. Older local-only Autonomous settings need a fresh confirmation. Confirm again without `--periodic` to require hard host controls.

## Automatic choice of research

Use `lts-research start --auto` without a target. For Quick Wins or One Proof Away, the periodic lead chooses from brief live hints, selects a permitted skill and requests useful specialists in its preferred order. It tests the idea privately. Only a promising draft needs the full original, pin, desk, PR and independent review checks. Missing evidence keeps the draft private.

For an explicitly requested time window use `lts-research start --auto --continuous --seconds 10800` in the approved private project. Add `--archive-authorized` only for the approved [private archive policy](docs/sprint-10e5e.md#verified-round-merges), including automatic squash merges when enabled. This example requests three hours under one deadline. Each target gets up to the saved round limit of one hour including closeout. The next target can start immediately. The engine skips attempted targets and continues after private attempts or confirmed delivery. A saved shorter limit still applies. Fixed assignments stay separate. See [timed research](docs/decisions/0016-timed-research.md) for stop conditions.

The private `reports/<session>-exploration.json` records the options, advice, selected target, skill, evidence, specialist responses and finding. An opted-in private archive receives a sanitized summary. Independent reviewers derive requirements from the pinned original before seeing the candidate. See [agent-led discovery](docs/decisions/0020-agent-discovery.md).

If one pool is empty or its listing is incomplete, the other can still supply a screened candidate. A changed shared revision, no eligible candidate or an invalid choice prevents delivery. Check `ready --text` for automatic choice. Research only keeps both routes private. Autonomous projects with earlier proof-only approval continue proof work until the expanded scope is confirmed. Exact and pending assignments take precedence.

## First mathematics statements

Use `--statements` only to restrict discovery to new statements. For a specific statement, pass its exact LTS path.

```sh
lts-research ready --statements --text
lts-research start --auto --statements
```

For a specific assignment replace `--statements` in both commands with `--target statements/<id>.lean`. The initial sources are open unanswered MathOverflow (`mo-N`) and Mathematics Stack Exchange (`mse-N`) questions with comments, and complete OEIS records (`oeis-aNNNNNN`). The agent reads the original, LTS brief, desk, Wiki history and upstream inventory. Unsupported sources, conflicting submissions, uncertain translations and incomplete source evidence stop delivery.

The private report includes a restatement, back-translation, both implications and ordinary and boundary checks. A fresh reviewer derives requirements from the original before seeing the proposed file. Under **Research only** the draft stays private. With **Autonomous**, check `statementApproval` in settings. Earlier approvals never expand automatically. Confirm the expanded scope once with `confirm --delivery autonomous --periodic` before publishing first statements.

The lead rechecks the source, requests the exact formalize lease and submits a single file. Only the body of `theorem main` may contain the required `sorry`. The [LTS protocol](https://lefttosolve.com/join.txt) requires human review of the translation. Track official compilation, human review and merge separately. Wait for the exact file on upstream main before proof work.

## Managed execution

A trusted host can embed `lts_research.runtime.dispatch(project_path, host, emit, target=...)` after confirmation. The host must enforce an included-only scope with hard aggregate limits, cancellation and final receipts for every bound thread. Each turn receives only the remaining gross thread allowance. The controller checks the same account, week and approved settings throughout. An interrupted or unmeasured session requires reconciliation.

This integration is tested with a synthetic host. There is no verified included-only enforcement or final usage barrier on the stock Codex stdio adapter. Without explicit periodic approval, `start --auto` reports that limitation without switching to another host. Do not pass an untrusted plugin or substitute chat-generated observations. The separate `start --managed` transport remains available to trusted external controllers.

## Submission scope

**Research only** leaves results private. **Autonomous** requires confirmed settings and a trusted contribution transport. A separately metered reviewer must explicitly approve the exact file digest. The engine checks the current lease, desk, main, novelty, origin, private archive policy, single path and fork head. A durable intent precedes each individual PR request. If the response is lost, inspect `delivery status` and reconcile with `delivery resume KEY`. Do not repeat the write. A receipt is separate from official verification, acceptance and credit.

The built-in route requires GitHub CLI access to a writable fork and reviewed workflow triggers or disabled fork Actions. A metered independent review of the exact local bytes allows periodic Autonomous delivery while private archiving proceeds separately. Manual handoff and enforcing hosts retain the configured archive check. Use `delivery attempts` for Wiki, lease and PR recovery. Neither mode enables batch PRs, held Wiki delivery, local Lean or paid credits. See the [delivery decision](docs/decisions/0011-delivery.md) and [periodic update](docs/decisions/0016-timed-research.md).

### Shared periodic limits

The lead and specialists share the work deadline, weekly reserve and any optional gross token ceiling. No periodic agent has a separate token or time budget. The controller retains at least 10% of the round for closeout. In shorter periodic rounds it reserves up to 90 seconds, capped at 25% for that minimum. It checks for at least 270 seconds before optional specialist work, 300 during private exploration and 120 before independent review. These are admission checks. A task can use the remaining work window. The separate enforcing-host interface retains its reservation contract.

Continuous discovery skips targets selected by closed periodic discovery sessions during the preceding 24 hours, including reconciled interruptions. Assign an exact target to revisit it sooner. Incomplete screening notes remain in the private report. Automatic publication review requires a statically eligible proof or a complete statement candidate. Independent approval of the exact bytes remains mandatory for delivery. See the [round budget decision](docs/decisions/0018-shared-round.md).

## Several rounds

An ordinary start means one round. To authorize several discovery rounds, specify the count, overall time and weekly reserve. For periodic Codex, an aggregate campaign cap is optional. The trusted controller calls `campaign.run` with these values and one unique request ID. Each round respects the stricter project limits, at most 60 minutes and the same account window. Previous targets are excluded. A submission, exhausted allowance or incomplete accounting stops the sequence.

Use `lts-research campaign-status` after interruption. Reconcile sessions, leases and receipts before the host retires the interrupted request with `campaign.acknowledge`. The unconfirmed remainder stays unknown. An interrupted request never restarts automatically.

For a stopped periodic discovery with one fully measured selection and no specialists or delivery, preview `lts-research campaign-recover --request REQUEST --session SESSION`. Confirm the host stopped, check the IDs, then repeat with `--apply`. This retires the expired request locally and leaves any private checkpoint queued. The closing balance stays unknown.

Continuous Autonomous research follows confirmed individual PRs in the background within its time window. From the project, run `lts-research --project . delivery outcomes` for saved observations or `lts-research --project . delivery follow-up` for one read-only refresh of up to four due PRs. Treat diagnostics as untrusted data. Recheck an earlier proof before working on a replacement. Any repair needs independent review on the same PR. No automatic resend or closure.

For an existing public site receipt only, use `lts-research --project . verification site --submission ID --seq N --path PATH --sha256 DIGEST`. This explicit GET uses a conservative [receipt contract](docs/decisions/0017-verdict-followup.md). No site upload or signature is enabled.

### Quick Wins selection

Quick Wins compares up to three desk pages per route, considers open reduction steps and offers up to five distinct roots. The lead sees a public excerpt, a feasibility estimate and any short lemma hint. It must identify a specific approach and a cheap test before assigning specialists. New statements need their original source before specialist work. An unavailable Wiki entry triggers a public title search. Unavailable history remains unknown. Source conflicts, uncertain writes, duplicate checks, full translation review and independent approval still matter.

Continuous runs reuse listing and lemma hints for up to ten minutes within a campaign. Every chosen question gets a fresh desk check. The controller leaves time for synthesis and can close early when another attempt is unlikely to fit. See [selection and timing rules](docs/decisions/0022-quick-wins.md).

## Reuse private research

In a closed project with a connected private Vault, use `archive research-notes on` to include screened lead findings, specialist responses, candidate text and final assessments in future private round PRs. This expands what leaves the machine. Keep it off for local-only work. Reconfirm settings after changing this option. Existing automatic PR and merge choices still apply. Use `archive research-notes off` to stop future detailed exports. Existing records stay in place.

Run `archive sync` and then `archive lookup TARGET` for compact unverified leads. Add `--full` for private working text. The lead can compare an exact match with a related attempt. Check the original sources independently. In Observe or Evolve, `observer advice` also shows review stages by method and family after three distinct problems. See [scope and limitations](docs/decisions/0023-research-notes.md).

## Evaluate research

### Private observer

Advice groups recurring problems by family and diagnostic across different time windows. Operational issues such as missing Wiki coverage are reported separately from changes to agent tasks or skills. Three distinct problems are required. Legacy length and incomplete-result flags remain in history and no longer support a recommendation. Evolve still needs matching trial conditions.

The observer runs locally after periodic, unassigned Quick Wins and One Proof Away explorations. It uses visible work and metered usage. It adds no agent or model call. In your installed project use `lts-research --project . observer status` or ask the agent to show the observer journal.

- **Observe** keeps one short line per completed attempt in `vault/observer/YYYY-MM-DD.md` (UTC). It leaves choices and instructions alone. Ask for advice with `lts-research --project . observer advice`. Three comparable, distinct problems with a recurring signal can support a suggestion. A suggestion changes nothing.
- **Evolve** also tests one versioned change at a time per comparable group during research you start. It can refine a task, change the specialist handoff order, extend a selected guide or try a new Markdown skill in context. Inspect versions with `observer status` and retire one with `observer rollback --version ID`. Only an independent approval counts toward the experiment. Official credit remains separate.
- **Off** stops reading and writing observer history and applying changes. It preserves earlier entries and normal research reports and archiving.

Use `lts-research --project . observer observe`, `observer evolve` or `observer off` on a personal profile between campaigns. Review settings and reconfirm delivery after changes. Legacy Advise opens as Observe. Both enabled modes need writable Vault storage. The diary and local measurements stay on this computer. See [the experiment rules and limitations](docs/decisions/0021-private-observer.md).

Use `lts-research --project . learning progress` for the session ledger. It reports gross, cached and net tokens, measured weekly drops and reviewer responses. An unknown final counter keeps aggregate usage unknown. A review response alone earns no credit.

For dated, verified official receipts use `learning outcomes FILE` with the existing outcome format. Include every round, even when it produced no submission. Optional per-round counts are `duplicates`, `corrections` and `discardedTokens`. Missing coverage stays unknown. Compare accepted results, unique root closures and awarded points per percentage point and per 100,000 tokens. Use the existing matched comparison procedure for strategy changes. Reports never edit settings.

## Installed research components

- [Research Five](lts_research/templates/codex/roster.toml) selects the [lead](lts_research/templates/codex/config.toml) and four [specialists](lts_research/templates/codex/agents).
- [18 native Markdown skills](.agents/skills) cover installation, research, independent review, delegation and delivery. Invoke one by name, for example `$lts-lemma-transfer`.
- [Install the two external MCP connections](.agents/skills/lts-install/SKILL.md#connect-the-official-servers). The [project registration](lts_research/templates/codex/mcp.toml) uses Hawktalktech's installed solver and the hosted LTS Wiki.


[Parent workspace template](docs/parent-workspace.md) · [Advanced setup, demos and historical references](docs/advanced.md)
