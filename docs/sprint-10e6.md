# Sprint 10E.6 · Start LTS research with one instruction

**Approved scope · Baseline [ee86393](https://github.com/TheBeems/lts-research-engine/tree/ee86393b8cba2f182c3195617a8548147fe0e535) · [Installation](../INSTALL.md) · [Verification record](#verification-record)**

## What the researcher should experience

Open the research project and say **“Start LTS research.”** The lead uses the saved project settings, checks the current budget, searches for an eligible problem, investigates prior work and begins the first useful test. With **“Work on LTS <exact ID or path>”** the same process goes straight to the assigned target. An assignment never silently changes to another problem.

The user supplies no filenames, provider names, JSON or sprint numbers. The lead needs no historical documentation. If something essential is missing, the lead names the blocker, attempts the permitted repair and asks only for the remaining decision or evidence. Opening a folder, installing the software or viewing status never starts a round.

**Acceptance example.** On a prepared project, a fresh agent receives only the first instruction. Its first research update identifies the exact target and revision, the duplicate check, the relevant prior result or gap, the hardest outstanding obligation and the next falsifiable test. The agent continues within the approved limits. A settings summary or a ranked list alone does not pass.

**Scope.** Use mathematics for an unspecified LTS assignment. Recognize explicit physics and biology assignments at entry, check their installation requirements and route them to their own current contracts. Verify biology desk notes and prior submissions before computation or delegation. Exercise the full discovery and assigned-target workflows for mathematics first. New subject-specific solvers and a release decision remain separate.

## What the pilot changes

| Observed at the baseline | Proposed change and test |
|---|---|
| The parent workspace starts a Node workflow. The engine checkout starts with engineering instructions. The pilot has separate startup notes. | Put a short research entry in the repository and generated project instructions. Test each entry independently. Supply an optional parent routing snippet for existing multi-project workspaces. |
| A fresh project passed `doctor` with empty inputs and `missingInputs: []`. Its default atlas route needed a snapshot and tracked sessions required writable storage. | Check the actual inputs, capability grants and storage required for the selected action. Test the original false-positive case. |
| A fresh `init --pilot` still lacked the Codex setup. The configured pilot passed the setup preview and local catalogue search. | Install the selected skills, role files and project settings together. Verify the installed files and exercise a real local query. |
| The pilot's reserve and private archive behavior lived in separate notes. The CLI showed opaque selection IDs. | Store policy in the private project. Show names, effective limits, evidence freshness and external effects before work. |
| Two pilot screening stops had incomplete cost coverage. A running Desktop conversation cannot be assumed to provide a scoped usage feed. | Test host support first. Meter discovery, rejection and reporting. Preserve missing usage as unknown. |
| Recent role trials had timeouts and no verified award. Older instructions quoted a smaller specialist reservation. | Keep model advice observational. Read the current reservation from the engine and test insufficient review capacity. |

Evidence comes from the [pilot record](sprints.md#s10), [session and screening contract](sprint-10e5.md), [role trials](sprint-10e5h.md) and local cold-start checks. Only generic settings, rules and synthetic regression cases enter the repository.

## Guided defaults

| Choice | New guided installation | Existing private pilot |
|---|---|---|
| Profile | Research, derived from Deep research with SQLite first | Preserve Pilot Research |
| Team | Balanced, at most three including the lead | Preserve Pilot Specialists, at most five including the lead |
| Effort and discovery | Focused and One Proof Away | Preserve current selection |
| Sources | Local SQLite and pinned snapshots, authorized Wiki HTTP for the atlas, Wiki MCP for details, GitHub evidence for screening | Preserve enabled routes and ordering |
| History and learning | Writable private local Vault, Observe, adaptive output | Preserve local history and shared archive settings |
| Limits | At most 60 minutes, weekly floor of 30 percentage points, aggregate token cap agreed once during setup | Import the existing 30-point floor and retain approved limits |
| Public submission | Enabled for supervised contributions | Enabled on guided migration unless explicitly disabled |
| Private archive writes | Linking and automatic PRs require separate opt-in | Show existing automatic private PR behavior before a round. Preserve explicit authorization boundaries |

Start with the lead alone at standard speed. Apply the lowest host, team, user and session limits. Protect 20% for review and 10% for closeout. A new specialist currently requires at least 12,500 startup tokens plus work. Show whether independent review fits before starting. Never infer a spending allowance from a template. A shorter user limit wins. Keep local Lean and paid extra credits disabled. Only an authorized lead can deliver after a fresh preflight.

Retain the existing low-level `init`, `init --pilot` and saved selections for compatibility. Label their purposes in help. The guided installer is the recommended entry for new research projects. Store reusable preferences separately from per-round authorization, current balance and live host evidence.

## Implementation sequence

Each increment is independently reviewable. See the [host contract](managed-host.md) for the implemented interfaces and limits.

### 1 · Prove the host can support the promised start

- Map what the active host can actually supply for model and effort, isolation, cancellation, extra-credit status, weekly balance, thread identity, event delivery and counter baseline. Distinguish model availability from effective runtime settings.
- Test the supported host adapter with a synthetic event stream before building the user interface. Bind the lead before discovery, drain through reporting and account separately for any startup work outside the measured window.
- If an existing Desktop thread lacks a usable feed, specify the supported managed host entry during setup. Never invent counters, silently switch runtimes or mark an unmetered path ready. If a live balance cannot be read, request that measurement only. Recheck it at decisions. Report any remaining one-command limitation before expanding the implementation.

### 2 · Make skills and instructions discoverable

```text
AGENTS.md                               route installation, research and development
INSTALL.md                              agent installation and recovery
.agents/skills/lts-install/SKILL.md      install or repair a private project
.agents/skills/lts-research/SKILL.md     start, resume, investigate and close
.agents/skills/lts-delegation/SKILL.md   reserve, brief, meter and settle specialists
lts_research/templates/
  research/AGENTS.md                    short generated project instructions
  codex/agents/*.toml                   seven reviewed specialist templates
  profiles.json                         supported module profiles
  teams/*.json                          supported team definitions
examples/                               optional demonstrations and synthetic inputs
```

Keep one maintained source per skill. Package those exact bytes in the wheel and source distribution. Remove runtime lookups under `examples/`. Install project skills under `.agents/skills/<name>/SKILL.md` and generate the selected team's `.codex/agents/` and `.codex/config.toml` only in the private workspace. Check source, installed and generated hashes. Update links, packaging, discovery tests and CI path checks together.

The checkout can install or locate a project. Research artifacts stay outside it. A private local association can point to a verified project, with explicit selection when ambiguous. Never fall through to global settings. A parent directory cannot rely on discovery of instructions in a child checkout. Provide a short optional routing rule for the parent without replacing its existing workflow.

Follow the documented [skill locations](https://learn.chatgpt.com/docs/build-skills), [instruction discovery order](https://learn.chatgpt.com/docs/agent-configuration/agents-md) and [subagent configuration](https://learn.chatgpt.com/docs/agent-configuration/subagents).

### 3 · Deliver an agent-run installation guide and installer

The first README screen offers **“Install LTS Research”** and **“Start LTS research.”** The installation skill and `INSTALL.md` will include tested PowerShell and Linux commands, expected output, recovery steps and a local Python module fallback when launchers are unavailable.

1. Inspect the trusted revision, existing project, OS and available commands. Show the planned changes. Reuse compatible installations. Explain any missing prerequisite and its supported installation method.
2. Verify Python 3.11+, virtual environments, SQLite FTS5 with trigram support and build tooling. Install a verified wheel into an isolated environment. Include an offline wheel path. Avoid global package or policy changes.
3. Check Git, the selected Codex host, GitHub CLI authentication for live evidence and authorized Wiki routes. Include a dependency table for each subject and distinguish optional Hawktalktech, shared history and developer-only dependencies. Never copy credentials or install a local Lean toolchain.
4. Create or reopen the private workspace. Save the chosen limits, generate Codex files, initialize history and prepare a verified catalogue or authorized discovery source. Check pagination, revision and freshness. A catalogue excerpt cannot serve as a proof statement.
5. Run readiness and a harmless local smoke test. Return the exact project path and next instruction. Explain any required host trust or reopen step once. Running installation again must preserve personal edits, settings and history.

### 4 · Replace ambiguous readiness with actionable results

Add a shared readiness check behind `lts-research ready` and `start`. Keep `doctor` as a local integrity check. Report readiness separately for local work, discovery, an assigned target, delegation and closeout. Each check returns a stable code, status, short reason and next permitted action in JSON and readable text.

Check guide and skill versions, role grants, storage, active sessions, host evidence, remaining allowance, metering, provider routes, target inputs and archive side effects. Run local checks first. Probe only authorized dependencies needed for the action. A missing optional provider must not block an unrelated path. A synthetic demo must never count as live input.

### 5 · Turn one instruction into the first research test

Use one agent-facing entry, `lts-research start`, with optional `--target ID_OR_PATH`. The skill invokes the project-local executable and continues the returned work. Preserve the existing session ledger and validation functions. Build request objects internally from verified inputs.

1. Resolve the project and any open session. Reconcile interrupted work before creating another session. Capture the effective settings, current protocol and approved budget.
2. For discovery, open the metered discovery phase, rank the available pool and narrow to at most five candidates. For an assignment, resolve the exact declaration and path directly. Account for preparation under the same time and cost ceiling.
3. Build the pinned target and evidence inventory from permitted sources. Check main, desk, open, closed and merged PRs, batches, changed heads, renames, dependencies and siblings. Existing refresh only rechecks listed PRs. Add verified enumeration or require a complete, current inventory. Missing pages remain unknown.
4. Screen before selection. Record rejections and their cost. Continue to the next eligible discovery candidate within budget. Stop on a blocked assignment. Reuse the current `session select` or preselected `session start` path as appropriate.
5. Inspect authorized Vault matches, exact assumptions, earlier failures and applicable lemmas. Prepare a hypothesis, rival, falsifier and cheapest useful test. Execute the permitted test, then continue with the existing review and closeout rules. The host owns any authorized delegation.
6. On interruption, resume from the verified checkpoint. On close, preserve costs and unresolved obligations, report pending archive work and reconcile receipts before retrying. Never duplicate a session, worker or archive PR.

### 6 · Upgrade safely and demonstrate the result

The current engine checks the exact generated guide digest. Provide an upgrade preview, a closed-project backup and a staged migration that updates the guide and marker together. Compare generated files against the matching old version. Preserve custom files and stop on conflicts. Verify rollback with the previous wheel and matching project backup. Rehearse on synthetic copies before any separately authorized pilot upgrade.

## Acceptance and approval

| Test | Required result |
|---|---|
| Fresh Windows and Linux installation from source and wheel | All three skills are discoverable in their intended locations. Role generation works without an examples directory. Repeated setup changes no user data. |
| Explicit physics or biology assignment | Correct subject contract, dependencies and duplicate checks. No implicit switch to mathematics. |
| New agent, discovery and assigned target | One instruction per case, zero manual JSON files, zero historical sprint documents, correct target and first test when prerequisites are met. |
| Missing balance, exhausted reserve, unavailable meter, stale inventory or missing setup | Accurate blocker and recovery action. No false readiness, unapproved spend or unauthorized calls. |
| Interrupted run, duplicate request and archive retry | One session, reconciled costs, preserved evidence and no duplicate external action. |
| Migration and rollback | Settings, history, private links and custom files survive. No personal data in Git, fixtures or logs. |
| Independent onboarding | A fresh agent uses only the packaged entry instructions. Record every extra lookup, manual intervention and time to first useful test. Distinguish simulated checks from separately authorized live evidence. |

Compare against the pinned baseline on equivalent fixtures. Record cold and warm timings, memory, instruction and response tokens, retries and all available host usage. Leave missing measurements unknown. Run the existing Node.js 24 and Python suites, packaging checks and offline integration tests. Publish the scorecard locally for review.

## Verification record

The approved change enables supervised public submission. A screened handoff has no external effect until the operator-authorized lead delivers it. The preflight tests use simulated GitHub reads.

The isolated adapter uses one lead for the first test. The external managed adapter supports ongoing work and native delegation. Both require a trusted source of complete upstream and desk evidence. The agent intake API assembles and pins those observations. It does not enumerate GitHub PRs or authenticate coverage. Setup and research performed in other threads remain outside isolated usage counters. No live model trial, independent human or agent onboarding trial, public contribution or release was authorized for this development pass.

### Offline scorecard

The [clean installation check](../tools/check_onboarding.py) ran the same wheel outside the checkout on Windows and Ubuntu under WSL. It verified all three installed skills, repeat installation, refusal to spend without evidence, side-by-side upgrade and preservation of a custom file. A separate Windows source installation succeeded. A disposable pilot made from the pinned baseline upgraded and its old doctor response remained byte-identical.

| Platform and operation | Fresh process, ms | Warm p95, ms | Peak Python bytes | JSON bytes |
|---|---:|---:|---:|---:|
| Windows baseline pilot doctor | 302.30 | 5.90 | 158,587 | 347 |
| Windows guided doctor | 290.66 | 8.47 | 157,610 | 401 |
| Windows guided ready | 272.55 | 30.13 | 166,179 | 1,483 |
| Ubuntu guided doctor | 93.73 | 1.80 | 30,596 | 400 |
| Ubuntu guided ready | 92.24 | 5.77 | 52,462 | 1,446 |

Wheel installation including environment creation took 6.83 seconds on Windows and 3.57 seconds on Ubuntu. Each fresh measurement is a single process. Warm results use 50 in-process checks following five warmups. Allocation measurements use a separate tracemalloc run. The old pilot used Deep research and the guided project used Research. Readiness performs additional checks. Differences in settings, paths, cache state and concurrency limit timing comparisons. No token savings are inferred.

The Windows suite ran 254 tests with one POSIX-only skip. All 23 targeted Ubuntu checks passed including the skipped test. Node.js 24 passed 15 tests. S01 through S10 passed offline. [Guided tests](../tests/test_guided.py) use simulated host events and GitHub responses to exercise both target routes, reserve protection, rejected candidates, interrupted sessions, migration conflicts and delivery gates. Model calls during checks were zero. Total agent token costs and time to a first live finding are unknown.
