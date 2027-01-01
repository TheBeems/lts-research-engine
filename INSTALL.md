# Install LTS Research

**No checkout yet?** Copy the [setup message](README.md#new-computer) into a local
agent. Identify the active host. Codex follows First installation below.
Dot follows [Dot installation](#dot-installation) and skips Codex sign-in.
For other hosts stop after explaining prerequisites. Keep research private.

## Dot installation

1. Check persistent local storage and shell access. Follow steps 1 and 2 below
   for Git, Python and the three directories only. Use a dedicated private project.
   Skip Codex, GitHub CLI, MCP, Lean, token caps and remote archive setup.
2. Use [PowerShell](#windows-powershell) or [Linux](#linux) below. The common
   installer writes inactive Codex templates and prints a general readiness
   report. Do not try to resolve Codex account requirements on Dot.
3. In the private folder run the following with the installed launcher
   (or substitute the environment Python and `-I -B -m lts_research`).

   ```sh
   lts-research --project . doctor
   lts-research --project . run preview
   lts-research --project . dot status
   ```

4. Verify local integrity and the installed [Dot guide](.agents/skills/lts-install/references/dot.md).
   A fresh project should have no session. Report the project and interpreter
   paths, persistent storage, connector availability and cancellation support.
   If interrupted, reconcile first. Never reset a live ledger. Hand off the
   [Dot inspection prompt](README.md#quick-start-with-dot) and stop. No trial,
   external reads for research, account probes or worker launches during setup.

## First installation

These steps are for the agent. Complete the work yourself, including the checks. Explain each unavoidable sign-in or permission request in the user's language. Never ask the user to paste a token, password or one-time code into chat. Do not start research, spend extra credits, submit work or run GitHub Actions during setup.

### 1. Prepare this computer

Identify the operating system and check what is already installed. Use trusted existing tools first. Install missing components through the official installers or the operating system's package manager. Prefer user-level installation and preserve existing accounts, environments, credentials and security settings. Refresh PATH or use the verified absolute executable paths. Recheck each component.

| Component | Check | If missing |
|---|---|---|
| Git | `git --version` | Install [Git](https://git-scm.com/downloads). |
| GitHub CLI for live research | `gh --version` | Install [GitHub CLI](https://cli.github.com/) for the later research checks. Defer GitHub sign-in until an operation requires it. |
| Python | Check version 3.11 or newer, `-m pip --version` and `-m venv --help` using the same interpreter. | Install [Python](https://www.python.org/downloads/) with pip, venv and SQLite. On Debian or Ubuntu include python3-venv and python3-pip. The engine installer checks FTS5 trigram support. |
| Codex | `codex --version` and `codex app-server --help` | Follow the [official CLI installation](https://developers.openai.com/codex/cli/) for the platform. Use normal interactive sign-in with the user's account. Keep paid extra usage off. |

Start with mathematics unless the user requested another subject. Skip developer dependencies, local Lean and any additional subject tools until needed. See [subject prerequisites](#prerequisites-and-offline-use).

### 2. Get the engine

Clone over HTTPS. A private checkout requires existing GitHub access.
Public clones can use anonymous HTTPS. Verify the address and account if
access fails. Never substitute a different repository or put tokens in URLs.

Use three separate, user-owned locations. These examples are siblings under the home directory. Keep both the environment and the research project outside every Git working tree. On Linux, an empty directory named `.git` on a read-only mount is treated as a platform marker, not a working tree. Writable, nonempty, redirected or unreadable Git markers still block installation. Avoid shared or automatically synchronized folders. Research history is plaintext.

| Folder | Purpose |
|---|---|
| `lts-research-engine` | Source checkout. Run the installer here. |
| `LTS-Engine-Env` | Isolated Python environment for the engine and external lts-mcp. |
| `LTS-Research` | The private project the user opens for research. |

For a fresh checkout, run these commands from the chosen parent directory using [Git over HTTPS](https://docs.github.com/en/repositories/creating-and-managing-repositories/cloning-a-repository).

```sh
git clone --branch main https://github.com/TheBeems/lts-research-engine.git lts-research-engine
cd lts-research-engine
git remote get-url origin
git status --short --branch
git rev-parse HEAD
```

Verify the origin and record the revision locally. Keep credentials out of reports. If a folder already exists, inspect it first. Reuse an intact, matching installation. For a clean checkout of the correct main branch, update only by fast-forward. Preserve local changes and diverged branches. Use a separate checkout if needed. Never overwrite an existing project or environment. Follow [upgrade and recovery](#start-and-recover) for an older installation.

### 3. Install and connect

Read the checkout's [research guide](AGENTS.md) and [installation skill](.agents/skills/lts-install/SKILL.md). Use the [agent checklist](#agent-checklist) to track progress as you run the [Windows](#windows-powershell) or [Linux](#linux) commands below. On macOS use the POSIX commands with a verified Python 3.11+ and check compatibility locally. The supported test platforms are Windows and Linux.

Continue with [MCP connections](#external-mcp-connections). Keep TLS verification enabled and preserve the configured HTTPS proxy. Keep credentials and private data outside the source checkout.

### 4. Verify and hand over

From the private research folder, run the commands below with its installed engine. If the launcher is unavailable, substitute the absolute environment Python followed by `-I -B -m lts_research` for `lts-research`.

```sh
lts-research --project . doctor
lts-research --project . setup codex --preview
lts-research --project . setup codex --signed-in
lts-research --project . run preview
lts-research --project . ready --text
```

- Check for writable history, zero setup conflicts and [Research Five](docs/sprint-10e7.md#research-five) with one lead and four specialist files. Compare installed skill directories and SKILL.md files with the union of method values and support entries in the [skill manifest](lts_research/templates/methods.json). Check the actual account's model and effort support. Report unavailable models without silently changing the team.
- Check the official server and authorized supplements separately. Restart the trusted host after migration.
- For live research operations that require GitHub authentication, check `gh auth status --hostname github.com`. When needed, offer [browser sign-in](https://cli.github.com/manual/gh_auth_login) with `gh auth login --hostname github.com --web`. Keep this separate from source installation and Codex sign-in.
- Leave the optional aggregate token ceiling unset unless requested. Report a blocked readiness result with its exact cause. `awaiting-host` means the local checks passed and live host checks are still required. Never invent host data or launch a paid or live trial.
- Follow the [Vault choice](.agents/skills/lts-install/SKILL.md#private-vault-choice) before handoff. Ask whether to create a private GitHub research Vault or keep history local. Connecting does not authorize archive PRs.
- Give the user a clickable absolute path to the private research folder and a brief list of working components and unresolved items. Tell them to open that folder and say **Start LTS research** or **Work on LTS <exact ID or path>**. Explain that the first assignment is a trial and publication is disabled by default.

## Agent checklist

1. Confirm the trusted source revision and check for an existing project. Keep the environment and project in separate folders. Never run setup from a problem statement. Preview the paths first.
2. Use the commands below for your platform. Reuse an existing installation only if the interpreter and packaged files match. Periodic Codex rounds use the weekly reserve and time limit. Do not prompt for a token ceiling on this route. Hard host controls require one.
3. Inspect the printed checklist. A fresh installation reports Research, Research Five, Focused, One Proof Away, writable history and the skills from the manifest. `awaiting-host` is normal before a live connection. Check source grants, effective host support and budget before spending.
4. Give the user the project path and the one instruction to start. Open the private project as its own trusted workspace if needed. Keep the checkout for engineering. No global Codex settings or private records are copied.

## External MCP connections

Use an existing [official connection](https://lefttosolve.com/connect) named
`left-to-solve` at `https://lefttosolve.com/mcp`. Run `setup codex --official-mcp read --preview`
with the project interpreter, review, then omit `--preview`. This selects native reads only.
Use `setup codex --official-mcp off` to undo. The host controls effective access.
Follow the [installation skill](.agents/skills/lts-install/SKILL.md#connect-the-official-servers)
for optional local Hawktalktech and hosted Wiki tools. Leave offline profiles disconnected.

After restarting, compare `chat status` to actual tools. Pipe a sanitized JSON object
to `chat mcp-check` with one field per observed server. For example,
`{"lts-mcp":{"visible":["lts_status","lts_tools"],"succeeded":true}}`.
Use only effective tool names. Set succeeded only for an observed status call
(official lts_status with no arguments, local lts_status with live=false, Wiki index_info).
Missing observations stay unknown. An unexpected local tool can indicate a stale client.
Visible restricted methods are outside the read plan even if a global host exposes them.
No diagnostic grants action permissions. Revert to the prior installation and interpreter
after reconciling outstanding work. Retain any new private data and receipts.

For models, reasoning effort and skill selection see [Research Five](docs/sprint-10e7.md). Existing projects retain saved teams on upgrade.

Substitute verified paths and interpreter. If readiness returns exit code 2,
inspect the reported blocker. A missing optional cap alone is no reason to
set one. Hard host controls require a ceiling. Periodic Codex uses the time
limit and weekly reserve. Keep setup and permission to run separate.

## Windows PowerShell

From the checkout, using Python 3.11 or newer, run the preview and review the two paths. The installation builds a wheel, creates an isolated environment, verifies the installed files and sets up the private project.

```powershell
$project = Join-Path $HOME 'LTS-Research'
$envPath = Join-Path $HOME 'LTS-Engine-Env'
python -I tools/install.py $project --environment $envPath --preview
python -I tools/install.py $project --environment $envPath
Set-Location -LiteralPath $project
$engine = Join-Path $envPath 'Scripts/python.exe'
& $engine -I -B -m lts_research ready --text
```

Use the absolute interpreter path for launchers restricted by local policy. For a CLI on the current shell's PATH, use the installed environment's Scripts directory. No activation script is required.

## Linux

```sh
project="$HOME/LTS-Research"
env_path="$HOME/LTS-Engine-Env"
python3 -I tools/install.py "$project" --environment "$env_path" --preview
python3 -I tools/install.py "$project" --environment "$env_path"
cd "$project"
"$env_path/bin/python" -I -B -m lts_research ready --text
```

## Prerequisites and offline use

| Scope | Agent checks and installation |
|---|---|
| Local engine | Check `python -V` or `python3 -V`, pip and venv. The installer tests SQLite FTS5 with trigram support. Use a [Python distribution](https://www.python.org/downloads/) with these modules. On Ubuntu install the matching python3-venv and python3-pip packages if absent. The source build needs setuptools 77.0.3+ and may download build dependencies. The installed engine uses the standard library. |
| Offline wheel | Add `--wheel PATH --sha256 TRUSTED_DIGEST` to both installer commands. Use an independently verified digest from the approved build. This route uses pip with no index. Use `--pages PATH` for an existing complete public capture with files named by offset. Without a capture the installer tests SQLite privately and configures the Wiki atlas. No sample catalogue becomes live evidence. |
| Live mathematics | Verify [Git](https://git-scm.com/downloads), [GitHub CLI](https://cli.github.com/) with authentication where required, a trusted signed-in Codex runtime with app-server support, authorized Wiki HTTP and MCP routes, and access to current upstream and desk evidence. Use the normal sign-in flows. Never ask for a token in chat. No local Lean, Lake or Elan by default. See [optional local Lean](#optional-local-lean). |
| Physics and biology | Read the current [physics](https://lefttosolve.com/physics/verify) or [biology](https://lefttosolve.com/biology/verify) contract and [protocol](https://lefttosolve.com/join.txt). Check Python, Git, curl, gh and the subject client where required. Check Docker for sandbox replay. Keep the certificate files together. For biology compare the desk, all prior submissions and batches before investigation. |
| Optional | A shared private Vault needs separate approval and GitHub access. Leave it disconnected when unused. Node 24 is for engine development checks. |

## Choose a private Vault connection

- **Dot / Marvin with a connected GitHub account:** use the [Dot connector
  route](docs/dot-vault-connector.md). The coordinator verifies the exact
  private repository, its numeric ID, access, and existing archive branch,
  then binds the private project. This route does not use `gh auth login` or
  put a token in the engine's workspace. It saves only selected, reviewed
  checkpoints, read back by digest. Installation and binding do not upload.
- **Standalone CLI or Codex without that connector:** use the existing
  [GitHub CLI Vault workflow](.agents/skills/lts-install/SKILL.md#private-vault-choice)
  or keep the Vault local. Do not copy credentials from a browser, project,
  or another computer. A Dot binding does not authenticate a standalone CLI.

After separately authorizing a Dot checkpoint connector, read its binding status and test a local
byte-for-byte restore before the first real checkpoint. A live upload is
verified separately by reading back the exact committed file. Keep the
research project outside Git on a durable private volume; never treat a
local installation or an ephemeral CLI login as a backup.

## Configure once

For an optional aggregate ceiling, use `lts-research configure --tokens N` in the private project. Preserve saved caps unless the operator requests `configure --no-token-limit`. For a module invocation replace `lts-research` with the absolute environment Python followed by `-I -B -m lts_research`. The same arguments work with `--project PATH` before the command. The installer also accepts `--tokens N`.

- Defaults are a 30-point weekly reserve, a 3,600-second limit, Research Five with one lead and four specialist slots, Observe and **Research only**. Offer Autonomous once after the trial. The approved project configuration covers all eligible submissions without additional prompts. Nothing is submitted on installation or startup. Use `configure --public-submission disabled` to turn this off. Private archive PRs are independent.
- Use `configure --reserve P --seconds S` for durable limits. The lower host, team and assignment caps apply. Refresh the weekly balance and verify the saved approval at each start. A reviewer with 500 work tokens needs at least 13,000 tokens in the review pool. A 65,000-token ceiling just fits that minimum when recent starts add no further hold. This example grants no spending authority.
- Use `ready --text` for guidance and `ready` for the same checks in JSON. Both show saved and effective limits, configured model and effort by role, current local evidence and the next actions in priority order. Pass the assignment's stricter `--tokens`, `--seconds` or `--reserve` to preview them. Readiness reports an open journal as `resume-required` and exposes the tracked active roles. Check live activity with the bound host.
- On an authorized runtime, `ready --probe` asks an isolated app-server to read staged configuration and reads the signed-in Codex catalogue and weekly account window when the profile allows network access. The account must confirm ordinary usage before a weekly percentage counts as available. An explicit denial or reached spending limit blocks startup. The probe checks public Wiki and GitHub revision metadata for granted math routes and starts zero model threads or turns. At startup use the approved controls. For periodic checks the agent adds `--periodic` to the post-trial confirmation and uses the native chat skill on the next request. Explain that an in-flight turn can cross the reserve and that periodic Autonomous permits Wiki attempts, desk leases, public fork branches and eligible individual mathematics PRs. Verify the signed-in GitHub account and existing fork before confirming. Without this choice require hard host controls.
- `ready --require-ready` exits 2 until research prerequisites are verified. Use `ready --operation inspection --require-ready` to require verified local setup. Ordinary `ready` keeps its existing exit codes. Use `--project . doctor` for local file integrity.

## Start and recover

Record the verified interpreter and an isolated official open-math-agents checkout in INSTALLATION.md.
Use the [research skill](.agents/skills/lts-research/SKILL.md) in a new trusted project chat. Check
the registered servers separately. Never take an assignment during setup.
For connected supplemental upgrades install lts-mcp 0.3.0 alongside the engine.
The project-local adapter uses `-I -B -m lts_research.desk_mcp --packs core`,
filters duplicate calls and preserves upstream responses for permitted supplements.
Use a side-by-side upgrade for the older direct registration. Verify the initialization instructions
and available tools after opening a fresh chat. See [recovery](docs/decisions/0031-official-desk.md).
See [migration and rollback](docs/decisions/0027-mcp-core.md). Networking, local indexing, teamwork state and
submission permissions are separate. Existing projects must preview the configuration change.

Reconcile old sessions before an upgrade. The native round ID and numbered entries are under
vault/chat. If interrupted, verify the actual desk lease and receipts before continuing. Resume
at the next number. Repeat the same close to recover a private proposal. See
[migration and rollback](docs/decisions/0024-native-chat.md).

### Move a private project to the new layout

Ask the active coordinator to preview the move and show the differences.
Use the new environment's verified interpreter. Keep the source closed and
all writers stopped, including external Dot workers. Record the installed
revision, pending receipts and both Vault revisions if connected.

1. Preview with `python -I -B RELEASE/tools/migrate.py OLD NEW` using a fresh private destination.
   Compare the profile, team, limits, method choices, route weights, permissions,
   interpreter and managed files. Resolve personal edits separately.
2. When the move is authorized, repeat with `--apply`. Only the new copy
   receives updated templates and a single `.lts/config.toml`. The converter
   carries over current profile and team revisions, limits, methods, connections
   and pinned runs. Earlier files stay in OLD. For older projects review the
   subject scope separately. Review every excluded file in the preview.
   Only approved data paths transfer. Personal instructions, local environments,
   workspace scripts and project-bound consent stay outside NEW. Conflicting settings stop
   the move. No Vault branch is rewritten by this operation.
3. Open NEW in the chosen host. Compare settings, open work, receipts and
   exact source revisions before starting research. Verify host connections
   separately. Keep the original environment available.
4. Before any new work, return to OLD by closing NEW and reopening OLD.
   After new writes, stop both writers and reconcile newer records and
   official receipts first. Keep both copies until every difference is understood.
   Never replay a claim or submission to reconstruct missing history.

## Optional local Lean

The regular installation and every new/imported profile leave local Lean off. The
offline profile editor never installs, starts or probes Lean. The direct CLI backend
is separate from the unavailable MCP adapters and is currently supported on Linux
with Bubblewrap, libseccomp, prlimit, Git, Python, curl and zstd/tar. Keep the project,
public LTS source checkout and public dependency cache separate. Use the exact
upstream commit established by current LTS screening, never a private fork or a
checkout containing secrets. The engine rejects changed source, toolchain or
dependency pins and incomplete sparse import chains. No default Elan installation
is needed: the pinned official Lean release contains Lean and Lake.

Make a local profile copy, explicitly select the CLI backend and grant a role:

```sh
lts-research --project PROJECT profile save-as deep-research "Local Lean" --lean on --set /localLean/backend '"lean-cli"'
lts-research --project PROJECT run select --profile PROFILE_ID
```

For a new installation, obtain the SHA-256 for the exact platform asset on the
official Lean GitHub release matching the formal-conjectures toolchain in the
LTS catalogue. Then explicitly run:

```sh
lts-research --project PROJECT lean install --lts PUBLIC_LTS_CHECKOUT --revision EXACT_LTS_SHA --directory NEW_PUBLIC_CACHE --release-sha256 EXACT_RELEASE_SHA256 --authorize
```

This downloads the exact formal-conjectures commit, official Linux x86_64 release
and its pinned Mathlib cache. It never claims a LTS problem. The setup process needs
network access, but only public dependencies are mounted and credentials are not
forwarded. A failed installation leaves an unregistered cache directory; inspect it
and reuse a verified installation (or choose a fresh directory), not an unchecked
partial download. For an existing dedicated, verified installation, use:

```sh
lts-research --project PROJECT lean setup --lts PUBLIC_LTS_CHECKOUT --revision EXACT_LTS_SHA --fc PINNED_FC_CHECKOUT --toolchain EXTRACTED_LEAN_RELEASE --authorize
lts-research --project PROJECT lean status --probe
```

For large LTS repositories, a clean sparse checkout with all tracked `tools/`,
`data/`, and the complete relevant merged import chain (including any module-name
collisions) is supported. The full pinned Git tree is used for the lint base; an
incomplete chain fails closed. Refresh the exact public source and register the
new pin on change; the Lean/Mathlib installation is reusable if its pins match.

```sh
lts-research --project PROJECT lean compile experiments/draft.lean --revision EXACT_LTS_SHA --seconds 120
lts-research --project PROJECT lean check proofs/candidate.lean --revision EXACT_LTS_SHA --submission-path reductions/EXACT_ID.lean --seconds 1200
```

The first command returns compiler diagnostics; the second executes the exact
LTS checker with merged-source lint, theorem guard and axiom audit. Both return
the file digest, source/compiler pin, duration and local status. Keep the result
private with the candidate. A local pass is not an official Lean verdict, a
publication permission, scientific novelty, or LTS credit. Continue to use
official upstream GitHub Actions for the official verdict, and all independent
review, source and delivery checks. A failed local mandatory protocol check
blocks submission. Review actual compiler errors and check the corrected digest.

The checker runs in a fresh mount and PID namespace with only public read-only
dependencies (a private copy-on-write overlay absorbs Lake trace updates), a private scratch directory and the exact input bytes. A seccomp
filter denies sockets, including Unix sockets; an isolation probe must succeed.
One process group per project is admitted; wall-clock, per-process address-space,
Lean heap/thread and observed aggregate RSS limits bound the check. Shared
memory may be counted conservatively. Turning the profile off or using the
project STOP signal cancels a running check. A host `OMA_NO_LOCAL_CHECKS` ban
always wins. No unrestricted fallback is used. A source pin mismatch or missing
dependency is not a proof error. Clear the opt-in with `profile edit PROFILE_ID
--revision CURRENT_PROFILE_REVISION --lean off`; the reusable public cache may be
kept without starting Lean. Reauthorization is required for a different project.
