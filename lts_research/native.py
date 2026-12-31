"""Codex owns native tool calls. The engine supplies role files and an auditable handoff."""
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import tomllib

from .codex_preview import CODEX, CONFIG, SKILLS, generate, probe
from .config import check, parse
from .mcp_config import MARKER, compatible
from .project import local
from .store import Store

GUIDE = ".agents/skills/lts-delegation/SKILL.md"


def research_team():
    """Import the guided project's native Codex defaults into the private team editor."""
    def read(name):
        return tomllib.loads((CODEX / name).read_text("utf8"))

    def settings(entry):
        return dict(model=entry["model"], reasoningEffort=entry["model_reasoning_effort"])

    config = read("config.toml")
    roster = read("roster.toml")
    workers = {key: settings(read(f"agents/lts_{key}.toml")) for key in roster["specialists"]}
    slots = config["agents"]["max_concurrent_threads_per_session"]
    check(len(workers) == slots == 4, "Expected four named research specialists.")
    return dict(name=roster["name"], maxActiveAgents=slots+1, lead=settings(config), specialists=workers)


def files_for(team, *, previous=False):
    files = generate(team)
    del files["AGENTS.md"]
    # Include the trigger in the lead context even if skill auto-selection is disabled.
    if previous:
        files[CONFIG] = ('developer_instructions = "For LTS delegation first read '
                         '.agents/skills/lts-delegation/SKILL.md. Only the lead may reserve work. '
                         'Never launch a specialist without an engine reservation."\n' + files[CONFIG])
    else:
        files[CONFIG] = ('developer_instructions = "Run LTS research in the current chat. Read '
                         '.agents/skills/lts-research/SKILL.md. Only the lead may spawn visible Codex '
                         'specialists or use the official desk."\n' + files[CONFIG])
    for key in list(files):
        if key != CONFIG:
            files[key] = 'sandbox_mode = "read-only"\n' + files[key]
        tomllib.loads(files[key])
    files[GUIDE] = (SKILLS/"lts-delegation/SKILL.md").read_bytes().decode("utf-8")
    return files


def server_config(interpreter=None):
    template = (CODEX / "mcp.toml").read_text("utf8")
    check(template.startswith("\n" + MARKER + "\n"), "Missing managed configuration marker.")
    return template.replace('command = "python"', "command = " + json.dumps(interpreter or sys.executable, ensure_ascii=False))


def equivalent(path, expected):
    """Runtime comparison only. Upgrades still protect every local edit."""
    if not path.is_file():
        return False
    raw = path.read_bytes()
    if raw == expected.encode():
        return True
    if path.suffix != ".toml":
        return raw.replace(b"\r\n", b"\n") == expected.encode()
    try:
        # JSON distinguishes the TOML values true, 1 and 1.0. Keep the disconnect guard.
        actual = raw.decode()
        return (actual.count(MARKER) == expected.count(MARKER)
                and json.dumps(tomllib.loads(actual), sort_keys=True)
                == json.dumps(tomllib.loads(expected), sort_keys=True))
    except (ValueError, TypeError):
        return False


def connected(root, files):
    return equivalent(local(root, CONFIG), files[CONFIG] + server_config())


def inspect(root, files, *, isolate_roles=False):
    if connected(root, files):
        files = {**files, CONFIG: files[CONFIG] + server_config()}
    unavailable = []
    for name, value in files.items():
        path = local(root, name)
        if not equivalent(path, value):
            if isolate_roles and name.startswith(".codex/agents/"):
                unavailable.append(path.stem.removeprefix("lts_"))
            else:
                check(False, "Missing or changed Codex setup.")
    folder = local(root, ".codex/agents")
    found = {p.name for p in folder.glob("*.toml")}
    expected = {Path(k).name for k in files if k.startswith(".codex/agents/")}
    check(found <= expected, "Unrecognized project agents.")
    return unavailable


def install(root, team, *, preview=False, check_host=False):
    files = files_for(team)
    paths = {name: local(root, name) for name in files}
    registered = connected(root, files)
    existing = local(root, ".codex").exists() or local(root, GUIDE).parent.exists()
    result = dict(files=sorted(files), applied=False, existing=existing, launch=False, mcpRegistered=registered)
    if check_host:  # Probe the tool-free roster only.
        result["host"] = probe({**{k: v for k, v in files.items() if k != GUIDE},
                                "AGENTS.md": local(root, "AGENTS.md").read_text("utf-8")}, team)
    if preview or check_host:
        if registered:
            files[CONFIG] += server_config()
        result["conflicts"] = [k for k, p in paths.items() if p.exists() and
                               (not p.is_file() or p.read_bytes() != files[k].encode())]
        return result
    if existing:
        inspect(root, files)
    else:
        # Never replace personal settings. Publish the activation file last.
        (root/".codex").mkdir(mode=0o700)
        for name in sorted(files, key=lambda n: n == CONFIG):
            path = paths[name]
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(files[name].encode())
        inspect(root, files)
        result["applied"] = True
    return result


def select_official(root, db, mode, preview):
    """Set a project preference without touching the user's Codex configuration."""
    from .onboarding import require_closed
    from .mcp_config import OPT_IN, catalog
    require_closed(root)
    if mode == "read":
        check(db.bound({})["permissions"]["network"], "Offline project.")
    path = local(root, OPT_IN)
    old = path.read_bytes() if path.exists() else None
    desired = catalog.URL.encode() if mode == "read" else None
    check(old in (None, catalog.URL.encode()), "Custom official registration preference.")
    if not preview and old != desired:
        if desired is None:
            path.unlink()
        else:
            with path.open("xb") as handle:
                handle.write(desired)
    return dict(applied=not preview and old != desired, requested=mode, launch=False)


def register(root, db, enable, preview):
    """Serialize host registration with profile edits. Disconnect independently of the roster."""
    from .onboarding import require_closed

    require_closed(root)
    path = local(root, CONFIG)
    block = server_config().encode()
    original = path.read_bytes()
    if block not in original and block.replace(b"\n", b"\r\n") in original:
        block = block.replace(b"\n", b"\r\n")
    was_enabled = block in original
    if not enable and was_enabled:
        check(original.count(block) == 1, "Ambiguous managed registration.")
        updated = original.replace(block, b"", 1)
        before = tomllib.loads(original.decode()).get("mcp_servers", {})
        for key, value in tomllib.loads(block.decode())["mcp_servers"].items():
            check(before.get(key) == value, "Managed MCP configuration changed.")
        tomllib.loads(updated.decode())
    else:
        run = db.bound({})
        files = files_for(db.get("team", run["teamId"])["settings"])
        inspect(root, files)
        if MARKER.encode() in original and not was_enabled:
            check(enable, "Reconcile the edited managed MCP block before disconnecting.")
            was_enabled = True
        if enable:
            check(compatible(run["permissions"]), "Profile must allow both external MCP tool lists.")
        updated = original if was_enabled or not enable else original + block
        tomllib.loads(updated.decode())
    changed = was_enabled != enable
    if changed and not preview:
        check(path.read_bytes() == original, "Configuration changed during registration.")
        with NamedTemporaryFile(dir=path.parent, delete=False) as out:
            out.write(updated)
        Path(out.name).replace(path)
    return dict(applied=changed and not preview, mcpRegistered=was_enabled if preview else enable,
                requested=enable, launch=False)


CONTRACT = """Supply a JSON object in a private local file. start requires authorized=true,
snapshot (path), inventory (screen evidence path), target, seconds, tokens, leadTokens, balance and reserve in weekly percentage
points, total agent limit and host. host requires models (model to list of reasoning levels),
limit (including lead), thread, model, effort, isolated=true, cancellation=true,
extraCreditsDisabled=true. Use actual host evidence only. Subsequent requests include session.
reserve adds role, question, tokens, seconds, balance, snapshot and optionally after (completed
task IDs), blocker or exceptional. In quick mode defer proof_reviewer until a candidate survives
screening. Include candidate with file (project-relative .lean or .md), pin (target) and sha256
(exact bytes). Use research preflight for Lean. No draft reaches the first reviewer message. Reserve adds at least 12500 context tokens per new thread.
Use discover before the first lead turn (start without snapshot, inventory or target). Stream lead events
through coordination and reporting. select requires session, snapshot, inventory, target, finalTurn and balance.
revise requires session, task, thread, finalTurn, snapshot, balance and delta. The first reviewer
revision also requires independent requirements. For compact review supply proposal (candidate
format) and a delta of up to 400 characters. Corrections also need previous (same format).
Send the returned message to the same reviewer. started adds task, thread, model, effort, balance and
isolated=true. finish adds task, terminated=true, status (ok, cancelled or failed), result text
on success and usage. reconcile adds task and delayed complete usage once. close adds balance and lead-only usage. Usage is null if unknown or
an object with input (including cached reads), cached and output. For metered finish and close,
drain host events and include finalTurn with the last turn ID. status takes no file.
Only after confirmed termination and a drained stream missing the final notification, use recover
with session, thread, finalTurn, terminated=true and drained=true. Include task for a specialist.
Acknowledge no success. Reconcile recovered tasks with thread, finalTurn and complete usage
before close, or leave usage unknown. For a recovered lead close with finalTurn and usage=null.
Use unused before finish only with explicit host evidence that no turn was requested.
Supply session, task, thread (null before started), terminated=true, drained=true and
neverDispatched=true. Missing events alone cannot support this attestation."""


def commands(groups):
    setup = groups.add_parser("setup", help="install project-local host instructions only")
    setup.add_argument("runtime", choices=["codex"])
    setup.add_argument("--preview", action="store_true")
    probes = setup.add_mutually_exclusive_group()
    probes.add_argument("--probe", action="store_true", help="isolated configuration check, preview only")
    probes.add_argument("--signed-in", action="store_true",
                        help="read the trusted signed-in Codex catalogue only, without installing files")
    probes.add_argument("--official-mcp", choices=("read", "off"), help="use an existing official Codex server")
    probes.add_argument("--connect-mcp", action="store_true", help="register external LTS and Wiki servers")
    probes.add_argument("--disconnect-mcp", action="store_true", help="remove the managed project MCP block")
    session = groups.add_parser("session", help="manage the lead's native Codex handoffs",
                                epilog=CONTRACT)
    session.add_argument("action", choices=["discover", "select", "start", "reserve", "revise", "started", "finish", "unused", "recover", "reconcile", "status", "turns", "confirm", "close", "meter"])
    session.add_argument("--session", help="session ID for meter, reading trusted app-server JSONL on stdin")
    session.add_argument("request", type=Path, nargs="?", help="local JSON request, omitted for status")


def execute(args):
    check(args.project is not None, "Select a research project with --project.")
    with Store(args.config_dir) as db:
        if args.group == "setup":
            if args.official_mcp:
                with db.db:
                    db.db.execute("BEGIN IMMEDIATE")
                    return select_official(args.project, db, args.official_mcp, args.preview)
            if args.connect_mcp or args.disconnect_mcp:
                with db.db:
                    db.db.execute("BEGIN IMMEDIATE")
                    return register(args.project, db, args.connect_mcp, args.preview)
            team = db.get("team", db.bind({})["teamId"])["settings"]
            if args.signed_in:
                from .host import signed_in
                return signed_in(team)
            return install(args.project, team, preview=args.preview, check_host=args.probe)
        from lts_research.research.sessions import transition
        if args.action == "meter":
            import sys
            from lts_research.research.meter import pipe
            check(args.request is None and args.session, "Use session meter --session ID with stdin.")
            return pipe(db, args.project, args.session, sys.stdin.buffer)
        check(args.session is None, "--session is for the meter only.")
        check((args.action in ("status", "turns")) == (args.request is None), "Check the request file argument.")
        return transition(db, args.project, args.action, parse(args.request.read_bytes()) if args.request else {})
