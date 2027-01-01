"""Codex owns native tool calls. The engine supplies role files and an auditable handoff."""
import json
from pathlib import Path
import sys
from contextlib import closing, contextmanager
from . import document
from .ledger import digest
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


def files_for(team):
    files = generate(team)
    del files["AGENTS.md"]
    # Include the trigger in the lead context even if skill auto-selection is disabled.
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
    return document.load(root)["managedMcp"] and equivalent(local(root, CONFIG), files[CONFIG] + server_config())


def inspect(root, files, *, isolate_roles=False):
    if document.load(root)["managedMcp"]:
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
        remember(root, files)
        result["applied"] = True
    return result


def remember(root, files):
    """Track hashes only, so generated files can be updated without replacing local edits."""
    with closing(document.state(document.folder(root))) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM generated")
        db.executemany("INSERT INTO generated VALUES(?,?)",
                       [(name, digest(local(root, name).read_bytes())) for name in files if name != GUIDE])


@contextmanager
def sync(root, db, data):
    from .onboarding import require_closed
    from .config import WORKERS
    team = Store.lookup(data, "team", data["selection"]["teamId"])["settings"]
    files = files_for(team)
    del files[GUIDE]
    if data["managedMcp"]:
        files[CONFIG] += server_config()
    saved = dict(db.execute("SELECT path,hash FROM generated"))
    known = {".codex/agents/lts_" + k + ".toml" for k in WORKERS} | {CONFIG}
    check(saved.keys() <= known, "Unexpected managed path.")
    changes = {}
    for name in sorted(saved.keys() | files.keys(), key=lambda k: k == CONFIG):
        path = local(root, name)
        if name in files and equivalent(path, files[name]):
            continue
        before = path.read_bytes() if path.exists() else None
        check((before is None and name not in saved) or
              (before is not None and digest(before) == saved.get(name)),
              "Codex file changed locally. Reconcile " + name + " before applying settings.")
        changes[name] = before
    if changes:
        require_closed(root)
    written = []
    try:
        for name, before in changes.items():
            path = local(root, name)
            check((path.read_bytes() if path.exists() else None) == before, "Codex files changed.")
            if name in files:
                path.parent.mkdir(parents=True, exist_ok=True)
                document.replace(path, files[name].encode())
            else:
                path.unlink()
            written.append(name)
            db.execute("DELETE FROM generated WHERE path=?", (name,))
            if name in files:
                db.execute("INSERT INTO generated VALUES(?,?)", (name, digest(files[name].encode())))
        yield
    except BaseException:
        for name in reversed(written):
            path = local(root, name)
            if changes[name] is None:
                path.unlink(missing_ok=True)
            else:
                document.replace(path, changes[name])
        raise


def registration(root, store, official, enable, preview):
    from .onboarding import require_closed
    require_closed(root)
    field = "officialMcp" if official else "managedMcp"
    data = document.load(root)
    if enable:
        access = store.bound({}, data=data)["permissions"]
        check(access["network"] if official else compatible(access), "Profile does not allow these servers.")
        if not official:
            team = store.lookup(data, "team", data["selection"]["teamId"])
            inspect(root, files_for(team["settings"]))
    changed = data[field] != enable
    if changed and not preview:
        document.update(root, **{field: enable})
    result = dict(applied=changed and not preview, requested=("read" if enable else "off") if official else enable,
                  launch=False)
    if not official:
        result["mcpRegistered"] = data[field] if preview else enable
    return result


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
                return registration(args.project, db, True, args.official_mcp == "read", args.preview)
            if args.connect_mcp or args.disconnect_mcp:
                return registration(args.project, db, False, args.connect_mcp, args.preview)
            if not (args.preview or args.probe or args.signed_in) and local(args.project, CONFIG).is_file():
                with document.edit(db.directory, db.db):
                    pass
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
