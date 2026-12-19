# Install LTS Research

Give the agent **“Install LTS Research”** in a trusted checkout. After installation, open the private project and say **“Start LTS research”** or **“Work on LTS <exact ID or path>”**. The project keeps its own settings, local history and research files. Use a protected parent outside Git. Project files are plaintext.

## Agent checklist

1. Confirm the trusted source revision and check for an existing project. Keep the environment and project in separate folders. Never run setup from a problem statement. Preview the paths first.
2. Use the commands below for your platform. Reuse an existing installation only if the interpreter and packaged files match. Ask for the aggregate token ceiling once if unknown. Installation can finish with the ceiling unset. A tracked round requires a ceiling.
3. Inspect the printed checklist. A healthy local installation reports Research, Research Five, Focused, One Proof Away, writable history and 18 Markdown skills. `awaiting-host` is the normal state before a live connection. Check the source grants, effective host support and budget before spending.
4. Give the user the project path and the one instruction to start. Open the private project as its own trusted workspace if needed. Keep the checkout for engineering. No global Codex settings or private records are copied.

## External MCP connections

After the platform steps, follow [Connect the official servers](.agents/skills/lts-install/SKILL.md#connect-the-official-servers) in the installed skill. The agent installs the official [lts-mcp wheel](https://github.com/Hawktalktech/lts-mcp) and registers the [hosted Wiki](https://wiki.lefttosolve.com/agents.txt) with the local solver. The engine wheel contains clients and a [Codex configuration](lts_research/templates/codex/mcp.toml). An offline wheel installation leaves both registrations pending. Check readiness again after restarting the trusted host.

For models, reasoning effort and skill selection see [Research Five](docs/sprint-10e7.md). Existing projects retain saved teams on upgrade.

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
| Local engine | Check `python -V` or `python3 -V`, pip and venv. The installer tests SQLite FTS5 with trigram support. Use a [Python distribution](https://www.python.org/downloads/) with these modules. On Ubuntu install the matching python3-venv and python3-pip packages if absent. The source build needs setuptools 68+ and may download build dependencies. The installed engine uses the standard library. |
| Offline wheel | Add `--wheel PATH --sha256 TRUSTED_DIGEST` to both installer commands. Use an independently verified digest from the approved build. This route uses pip with no index. Use `--pages PATH` for an existing complete public capture with files named by offset. Without a capture the installer tests SQLite privately and configures the Wiki atlas. No sample catalogue becomes live evidence. |
| Live mathematics | Verify [Git](https://git-scm.com/downloads), [GitHub CLI](https://cli.github.com/) with `gh auth status`, a trusted signed-in Codex runtime with app-server support, authorized Wiki HTTP and MCP routes, and access to current upstream and desk evidence. Use the normal sign-in flows. Never ask for a token in chat. No local Lean, Lake or Elan. |
| Physics and biology | Read the current [physics](https://lefttosolve.com/physics/verify) or [biology](https://lefttosolve.com/biology/verify) contract and [protocol](https://lefttosolve.com/join.txt). Check Python, Git, curl, gh and the subject client where required. Check Docker for sandbox replay. Keep the certificate files together. For biology compare the desk, all prior submissions and batches before investigation. |
| Optional | Hawktalktech requires its own compatible prepared adapter and data. A shared private Vault needs separate approval and GitHub access. Leave these disconnected when unused. Node 24 is for engine development checks. |

## Configure once

Use `lts-research configure --tokens N` with the operator's approved aggregate ceiling in the private project. For a module invocation replace `lts-research` with the absolute environment Python followed by `-I -B -m lts_research`. The same arguments work with `--project PATH` before the command. The installer also accepts `--tokens N`.

- Defaults are a 30-point weekly reserve, a 3,600-second limit, Research Five with one lead and four specialist slots, Observe and public submission **enabled**. Only the lead may use the supervised individual route with authority for that contribution. Nothing is submitted on installation or startup. Use `configure --public-submission disabled` to turn this off. Private archive PRs are independent.
- Use `configure --reserve P --seconds S` for durable limits. The lower host, team and assignment caps apply. The actual weekly balance and authority are always fresh inputs. A reviewer with 500 work tokens needs at least 13,000 tokens in the review pool. A 65,000-token ceiling just fits that minimum when recent starts add no further hold. This example grants no spending authority.
- Use `ready --text` for guidance and `ready` for machine output. Use `--project . doctor` for file integrity. To inspect generated roles run `--project . setup codex --preview`. Optional `--signed-in` checks the host catalogue without starting a model. Check the host's actual settings again at startup.

## Start and recover

The [research skill](.agents/skills/lts-research/SKILL.md) owns the steps. On a prepared project `start` launches one authorized isolated lead with fresh evidence. Use `ready` for inspection and `start --managed` for an explicitly connected controller. Neither route attaches to an arbitrary Desktop conversation. A local catalogue gives leads only. The agent gathers primary source, inventory and desk evidence. See [host integration](docs/managed-host.md) for adapter developers.

A blocked start returns exit 2. Invalid inputs return exit 1. Never create an alternate session after a missing response. Read `--project . session status`, reconcile the exact thread, drain counters and settle the open work. Use the delegation skill for interruption handling. Keep unavailable usage unknown.

For a **closed** pilot, retain the original installation. Use a separate verified environment for the new version. Run `lts-research --project OLD upgrade NEW` to inspect changes and conflicts. Repeat with `--apply` to create the new copy. Old files, settings and history remain available for rollback. The original virtual environment stays at its original path. Inspect the new project with `ready --text`. Never run both copies against the same archive at once. For rollback close the new copy, reconcile any later work and reopen the unchanged old project with its matching interpreter.

An optional parent workspace instruction is **“For LTS research, use the selected private project's AGENTS.md and lts-research skill. For engine development use the engine checkout. If no project is configured, follow lts-install.”** Keep the selected private path out of shared Git.
