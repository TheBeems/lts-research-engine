# Configure a private research project

Open the private folder. Ask the agent to **show the current settings, explain
the consequences and preview changes before saving**. Use the environment's
launcher. In the tables prepend `lts-research --project .` to each command.
Run `doctor` for file integrity and `run preview` for effective settings.

## Codex

| Decision | Starting point | Example request or command |
|---|---|---|
| Team | Research Five includes the lead | “Show available teams and preview Solo or Balanced.” Use `run preview --team solo` before `run select --team solo`. |
| Models | [Configured roles](lts_research/templates/codex/roster.toml) | `chat models` shows planned settings. Confirm observed support in the active account. Omit an unavailable role or obtain approval for a replacement. |
| Duration and reserve | 3,600 seconds and 30% weekly reserve in a new project | `configure --seconds 900 --reserve 40` saves a 15-minute limit and 40% reserve. Periodic checks can overshoot during an active turn. |
| Token ceiling | Unset | “Preview a hard token budget and check if this host can enforce it.” Keep any existing cap. Hard controls need an enforceable limit. |
| Problem | Official desk for automatic work | “Explain the available routes without taking a lease.” Use `chat status`. Specify an exact ID if needed. [Route mix](docs/research-workflow.md#choose-the-assignment). |
| Learning | Inspect `observer status` | “Use Observe for this round.” Off omits learning samples, Observe records findings, Evolve can compare reversible changes. |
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
