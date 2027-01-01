# Configure a private research project

Open the private folder. Ask the agent to **show the current settings, explain
the consequences and preview changes before saving**. Use the same conversation for either host.
“Keep 40% in reserve for this round” is temporary. “Save 40% as my weekly
reserve” changes future rounds. Neither grants permission to publish.

Agent reference — use the verified environment launcher with the private
project. Read `settings` for the effective selection, limits, methods, desk
weights and origins. Preview tighter limits with `settings --seconds 900`.
Use `configure` to persist requested changes. The engine resolves all choices
in [config.py](lts_research/config.py). All saved project choices live in **`.lts/config.toml`**.
The saved duration caps each round, including a round within a longer campaign.
A shorter temporary request expires with the assignment. The settings view includes
network mode, both Vault bindings, delivery route and the source of each choice.
It cannot establish live ownership or authorize delivery.

Use `configure --methods MODE` for method selection and `configure --advice fixed`
or `configure --advice adaptive` for desk routing. These are independent of learning.
Count empty requests even with learning off. `chat route ROUND --adaptive` applies
to one recommendation only.

The top level sets the subject, desk advice, local storage choice and MCP options.
The selection points to a team and a profile. Named teams include the lead and
specialist models and effort. Named profiles hold learning, storage and provider
grants. Policy, methods and routes have their own tables. Omitting `policy.tokens`
leaves the aggregate limit unset. Optional archive, Dot Vault, network, delivery
and local Lean tables appear on setup. Use the guided connection commands for
verified bindings. Keep the file private.

Save via the agent in a closed project. A single save can change the selection,
limits and methods together. For manual edits run `configure` without arguments
to apply the file. Generated Codex files are updated on save. Conflicts with
personal edits block the change. Reopen Codex to pick up changed host settings.
Choose `configure --subject all` for all eligible subjects or name one subject.
An explicit assignment takes priority. A readiness check can inspect one subject
independently of the saved default.

The state database holds pinned run history and generated-file hashes only.
The installation marker, interpreter location, STOP, credentials and consent
receipts remain separate. To upgrade an earlier project, preview the offline
conversion in [INSTALL.md](INSTALL.md) and use a new private directory.
The converter imports the active revisions and run history. Keep the source for
rollback. Older projects retain math scope unless a different scope is explicitly
chosen. No live fallback to earlier files exists.

For a standalone editor, close the editor and preview with
`python -I -B RELEASE/tools/migrate.py OLD NEW --standalone`. Add `--apply`
to copy saved profiles, teams, the selection and pinned runs. Reopen the
editor with `--config-dir NEW`. Keep OLD for rollback.

The examples below omit the prefix
`lts-research --project .`.

### Resume in either host

Use the handoff included in project settings. Stop and reconcile after a stop
request or an expired clock. Resolve conflicting local sessions before picking
one. For an unresolved reservation, locate the existing worker and verify
its state before considering another assignment. Keep the original deadline.
Without pending workers verify the original assignment and latest receipt.
An empty local ledger gives no information about external workers or leases.

## Codex

| Decision | Starting point | Example request or command |
|---|---|---|
| Team | Research Five includes the lead | “Show available teams and preview Solo or Balanced.” Use `run preview --team solo` before `run select --team solo`. |
| Models | [Configured roles](lts_research/templates/codex/roster.toml) | `chat models` shows planned settings. Confirm observed support in the active account. Omit an unavailable role or obtain approval for a replacement. |
| Duration and reserve | 3,600 seconds and 30% weekly reserve in a new project | `configure --seconds 900 --reserve 40` saves a 15-minute limit and 40% reserve. Periodic checks can overshoot during an active turn. |
| Token ceiling | Unset | “Preview a hard token budget and check if this host can enforce it.” Keep any existing cap. Hard controls need an enforceable limit. |
| Problem | Official desk for automatic work | “Explain the available routes without taking a lease.” Use `chat status`. Specify an exact ID if needed. [Route mix](docs/research-workflow.md#choose-the-assignment). |
| Learning | Inspect `observer status` | “Use Observe for this round.” Off omits learning samples, Observe records findings, Evolve preserves evidence for offline comparisons. |
| Research history | Local plaintext | “Keep my Vault local.” A private GitHub archive requires separate permission. [Detailed export](docs/research-workflow.md#reuse-private-research) expands what leaves the machine. |
| Verification | Local Lean off | “Explain the review requirements.” [Isolated Lean](INSTALL.md#optional-local-lean) is optional. Only upstream evidence establishes official acceptance. |
| Publication | Disabled at installation | “Keep this round private.” Review the actual grants before confirming any automated mode. A public branch or PR can disclose work. |

Use `ready --text` to identify outstanding work. `awaiting-host` means live
capabilities still need checking. For `resume-required` reconcile the open
round before starting another. If a service is unavailable, distinguish
registration from connectivity and coverage. See [setup and recovery](INSTALL.md#start-and-recover).

## Dot

For **regular research**, keep the existing project and follow the
[installed guide](.agents/skills/lts-install/references/dot.md). Dot manages workers,
time, official assignment and authorized delivery. Check actual account and
connector capabilities. Preserve saved limits, Vault choices and review requirements.

For the **optional private trial** use `dot status` to recover a trial. The coordinator
screens exact public targets, selects Quick Wins and supplies current evidence.
The trial supports no saved token cap, active shared archive, local Lean or
public submission. Never remove existing safeguards to make it start.
If the coordinator cannot reliably cancel workers, stop after planning.
Separate [observer](docs/dot-observer.md) and [checkpoint](docs/dot-vault-connector.md)
operations require their own authorization.

## Optional local request measurement and coordination

This first rollout implements observation and admission only. Existing projects
start off; enabling either mode changes no research/profile/provider or
publication permission. Close active research before changing the setting.

```sh
lts-research --project /private/Faber network configure observe
lts-research --project /private/Collatz network configure observe
lts-research --project /private/Faber network status
# Only after evaluating observations, enable same-machine admission on both:
lts-research --project /private/Faber network configure coordinate
lts-research --project /private/Collatz network configure coordinate
# Optional actual local round association (use the existing observer ID):
lts-research --project /private/Faber --network-round <actual-round-id> prepare ...
lts-research --project /private/Faber network status --round <actual-round-id>
# Reversible: preserve previous local observations; no coordinator I/O when off.
lts-research --project /private/Faber network configure off
```

The project-local mode and opaque project ID are retained by side-by-side
upgrades. `observe` records actual supported transport attempts without admission
waits; `coordinate` additionally uses one private SQLite coordinator under the
current OS user's engine configuration home, shared across projects using that
same location and host. No new service, quota query, connection probe, fallback
route, credential read, or network request is introduced. Disabled projects do
not start the coordinator. This is not cross-machine or cross-account control.

Status contains bounded 30-day local aggregates and recent command/actual-round
scopes, observed HTTP code or explicit unknown-HTTP class, actual attempt
duration (excluding admission waits), existing numeric rate headers, retries
marked by the existing Wiki retry loop, actual validated cache-hit counts and
admission deferrals, not computed quota or estimated external traffic. No
endpoint, query, request/response bytes, credentials, lease IDs, private path,
GitHub account or mathematical target are persisted; round IDs are hashed.
`dot-observer status` exposes the optional separate aggregate when enabled, not
new scientific evidence events, learning comparisons or fabricated model costs.

Covered engine-controlled transports: native fixed GitHub REST/GraphQL `gh`
reads and individual/private archive writes, GitHub direct HTTPS and public
source Git fetch, fixed Wiki and desk HTTPS including claim/beat/release and
attempt reporting, Wiki MCP over the engine HTTP path, public Stack Exchange
reads, public subject-guide HTTPS and engine Activity `curl` profile read. Git
and `curl` status may be unknown where the tool did not return HTTP headers;
no extra fetch occurs to fill a metric. Existing exact registry tree and
selected validated GitHub cache hits are observed, not changed. External
Codex/standalone MCP, browser, direct shell/other CLI tools and external
connectors are not instrumented or coordinated; their counts and quota remain
unknown. For the existing approved Dot manual procedure, Python callers can
wrap already-authorized engine transport calls with
`lts_research.lts.network.project_scope(project, "delivery", actual_round_id)`.
This binds telemetry/admission only, never grants permission to claim or
publish and never executes a request itself. Preserve all original current
source, identity, duplicate, eligibility, STOP, lease, exact proof and
publication checks.

Admission serializes each provider independently, with desk admissions at
least 3.1 seconds apart, prioritizing authorized heartbeat/release, then
delivery, with aged background waiters eligible for fair progress. Transactions
do not span transport or sleep. A live in-flight request cannot be stolen;
a dead expired owner leaves a new conservative cooldown and an unknown result,
not an automatic replay. A 429/503 refusal applies a same-provider hold (first
5 minutes, repeat at least 15 minutes; GitHub retains the existing conservative
15/30/60-minute rate schedule). Existing Retry-After/reset headers or longer
prior waits take precedence. The next due provider admission is serialized;
normal claim recovery requires an actual valid named non-offline, non-degraded
claim without STOP, not a status GET 200. Necessary authorized pre-claim reads and cleanup after the hold are
allowed but cannot clear a claim incident. During a hold, cleanup may be
deferred; retain pending lease/expiry/reconciliation state and never infer
release. Waiting is bounded; deferred means no request sent. The engine
rechecks existing local saved permissions and applicable deadline/lease
guards after admission. A cancelled pre-dispatch admission does not count as a
provider attempt or extend a cooldown. There are no automatic retries or quota probes.
No immutable-cache redesign, durable submission transaction, status coalescing
or optimization phases are included in this rollout.
