"""One project-scoped entry. No ambient profile, passive monitoring or automatic dispatch."""
from pathlib import Path
import json
import shutil
import sqlite3
import sys

from . import native, onboarding as setup, project, sessions, shared
from .config import ConfigError, check
from .ledger import canonical
from .reuse import STARTUP, startup_observations
from .store import Store

from .subjects import SUBJECTS, contract
from .config import effective_policy, HOST_LIMIT


def commands(groups):
    from .preferences import MODES_SUBMISSION
    from .config import LEARNING
    monitor = groups.add_parser("observer", help="inspect local findings or change the active profile")
    monitor.add_argument("action", choices=("status", "advice", "strategy", "skill-gaps", "rollback", *LEARNING), nargs="?", default="status")
    monitor.add_argument("--version", help="proposal ID to retire")
    view = groups.add_parser("settings", help="show effective configuration and preview tighter limits")
    view.add_argument("--text", action="store_true")
    view.add_argument("--seconds", type=int)
    view.add_argument("--tokens", type=int)
    view.add_argument("--reserve", type=float)
    confirmation = groups.add_parser("confirm", help="record explicit post-trial preferences")
    confirmation.add_argument("--delivery", choices=MODES_SUBMISSION, required=True)
    confirmation.add_argument("--periodic", action="store_true",
                              help="approve observed Codex limits instead of requiring a hard host cap")
    trial = groups.add_parser("trial", help="rehearse a first assignment without external calls")
    trial.add_argument("--target")
    groups.add_parser("campaign-status", help="inspect the last multi-round request")
    recovery = groups.add_parser("campaign-recover", help="retire expired discovery locally, preview by default")
    recovery.add_argument("--request", required=True)
    recovery.add_argument("--session", required=True)
    recovery.add_argument("--apply", action="store_true")
    entry = groups.add_parser("next", help="resolve the first action in this chat without starting a model")
    entry.add_argument("--target")
    groups.add_parser("local-only", help="record a declined GitHub Vault offer")
    for name in ("install", "upgrade", "configure"):
        cmd = groups.add_parser(name, help={"install": "prepare an isolated research project",
                                          "upgrade": "preview a side-by-side upgrade",
                                          "configure": "save a closed project's limits"}[name])
        if name != "configure":
            cmd.add_argument("directory", type=Path)
        if name == "install":
            cmd.add_argument("--preview", action="store_true")
            cmd.add_argument("--pages", type=Path, help="complete local public discovery capture")
        if name == "upgrade":
            cmd.add_argument("--apply", action="store_true", help="create the new copy")
        budget = cmd.add_mutually_exclusive_group()
        budget.add_argument("--tokens", type=int, help="optional aggregate token ceiling for periodic Codex")
        if name == "configure":
            from .config import METHOD_MODES, METHOD_EFFORT, MODES, STRATEGIES
            cmd.add_argument("--profile", dest="profileId")
            cmd.add_argument("--team", dest="teamId")
            cmd.add_argument("--mode", dest="researchMode", choices=MODES)
            cmd.add_argument("--strategy", dest="searchStrategy", choices=STRATEGIES)
            cmd.add_argument("--methods", dest="methodMode", choices=METHOD_MODES)
            cmd.add_argument("--weights", nargs=3, type=int, metavar=("STEP", "OPEN", "FORMALIZE"))
            cmd.add_argument("--effort", choices=METHOD_EFFORT)
            for key in ("extras", "exploration", "retries"):
                cmd.add_argument("--"+key, type=int)
            budget.add_argument("--no-token-limit", action="store_true", help="clear the saved aggregate ceiling")
        cmd.add_argument("--reserve", type=float)
        cmd.add_argument("--seconds", type=int)
        cmd.add_argument("--public-submission", choices=("enabled", "disabled"))
    for name in ("ready", "start"):
        cmd = groups.add_parser(name, help="check the effective project" if name == "ready"
                                else "start or resume one authorized round on a metered host")
        cmd.add_argument("--subject", choices=SUBJECTS)
        assignment = cmd.add_mutually_exclusive_group()
        assignment.add_argument("--target")
        assignment.add_argument("--statements", action="store_const", const="statements/", dest="target",
                                help="restrict periodic discovery to new mathematics statements")
        cmd.add_argument("--text", action="store_true", help="readable checklist")
        cmd.add_argument("--tokens", type=int, help="lower this round's aggregate ceiling")
        cmd.add_argument("--seconds", type=int, help="round limit or total continuous duration")
        cmd.add_argument("--continuous", action="store_true",
                         help="keep selecting fresh problems under one shared periodic budget")
        cmd.add_argument("--reserve", type=float, help="raise this round's weekly floor")
        cmd.add_argument("--archive-authorized", action="store_true", help="authorize the configured private round PR and merge policy")
        if name == "ready":
            cmd.add_argument("--probe", action="store_true", help="inspect the trusted host and account metadata without model starts")
            cmd.add_argument("--operation", choices=("research", "inspection"), default="research")
            cmd.add_argument("--require-ready", action="store_true", help="exit 2 unless the selected operation is verified")
        if name == "start":
            host = cmd.add_mutually_exclusive_group()
            host.add_argument("--auto", action="store_true", help="check the engine-owned controller before dispatch")
            host.add_argument("--managed", action="store_true", help="trusted controller JSONL on stdin")
            host.add_argument("--codex", action="store_true", help="use the isolated Codex lead (default for prepared projects)")


def subject_for(subject, target):
    prefix = (target or "").lower().split("/")[0].split(":")[0]
    inferred = next((s for s in SUBJECTS if prefix == s or prefix.startswith(s+"-")), None)
    check(not inferred or subject in (None, inferred), "Conflicting target and subject.")
    return subject or inferred or "math"


def describe(root, db, subject, target, *, readiness_options=None, auto=False, private_trial=False):
    run = db.bind({})
    access = run["permissions"]
    prefs = setup.policy(root)
    info = project.doctor(root)
    state = setup.last(root)
    active = state and not state["closed"]
    checks = []

    def add(code, status, why, action):
        checks.append(dict(code=code, status=status, reason=why, action=action))

    team_record = db.get("team", run["teamId"])
    profile_record = db.get("profile", run["profileId"])
    team = team_record["settings"]
    profile = profile_record["settings"]
    add("local", "ok", "Project guide and SQLite settings match.", "Use project-local commands.")
    if active:
        add("resume", "blocked", "A session is open.", "Reconcile the current thread and session before continuing.")
    if access["storage"] != "vault" or info["history"] != "ready":
        add("history", "blocked", "Tracked sessions require writable history.", "Use a guided private installation.")
    try:
        files = native.files_for(team)
        native.inspect(root, files)
        if native.connected(root, files):
            enabled = native.compatible(access)
            add("mcp", "ok" if enabled else "blocked", "Project MCP registrations found. Availability untested.",
                "Check host tools." if enabled else "Disconnect the servers before using this profile.")
        else:
            add("mcp", "required", "External MCP servers are managed separately.",
                "Use lts-install for a connected host or check the authorized engine clients.")
        check(all(project.local(root, k).read_bytes() == v for k,v in setup.skills().items()), "Skill mismatch.")
    except (OSError, ConfigError):
        add("setup", "blocked", "Codex files or project skills are missing or changed.",
            "Preview setup codex or a side-by-side upgrade. Preserve personal files.")
    if prefs["tokens"] is None and not private_trial:
        from .journey import receipt
        from .preferences import approval
        periodic = approval(root, run, receipt(root))[1]
        if not (periodic and (auto or readiness_options is not None)):
            add("budget", "blocked", "Only confirmed periodic checks allow an unset token ceiling.",
                "Use start --auto." if periodic else
                "Choose periodic checks after the trial or configure --tokens N for hard controls.")
    catalogue = None
    sqlite_allowed = any("sqlite" in [route.get("primary"), *route.get("fallbacks", [])]
                         for role in access["roles"].values()
                         for op, route in role["operations"].items() if op == "problem.search")
    if sqlite_allowed:
        catalogue = project.local(root, "workspace/discovery.sqlite")
    catalogue_state = "absent" if sqlite_allowed else "disabled"
    if catalogue and catalogue.is_file():
        try:
            proof = setup.smoke(catalogue)
            catalogue_state = "ready"
            add("catalogue", "ok", proof["revision"], "Listing only. Verify the current target separately.")
        except (sqlite3.Error, OSError, ValueError, ConfigError, TypeError):
            catalogue_state = "unavailable"
            add("catalogue", "warning", "Unusable local listing.", "Rebuild into a new file before use.")
    if subject == "math":
        from .planning import CONTEXT_INPUTS, missing_inputs
        from .targets import Graph
        missing = [] if target else run["missingInputs"]
        source = project.local(root, "workspace/current.json")
        if not source.is_file():
            add("evidence", "required", "No current evidence staged for the isolated lead.",
                "The agent collects the pinned sources, desk and PR inventory with intake.stage or uses the managed feed.")
        else:
            from .config import parse
            from time import time
            try:
                packet = parse(source.read_bytes())
                current = 0 <= time()-packet["observedAt"] <= 300
                if current and readiness_options is not None:
                    from .screen import sha
                    graph = Graph(packet["snapshot"])
                    current = bool(graph.complete and graph.rows and not any(graph.problems.values())
                                   and sha(packet["main"]) == graph.revision)
                if current and missing:
                    missing = missing_inputs(Graph(packet["snapshot"]), run, **packet.get("context", {}))
            except (OSError, ValueError, ConfigError, TypeError, KeyError):
                current = False
            add("evidence", "ok" if current else "required",
                "Recent capture. Screening pending." if current else "Stale or invalid capture.",
                "Recheck the exact assignment and current upstream evidence.")
        if missing:
            # A managed controller supplies contextual evidence at selection, after discovery.
            status = "blocked" if set(missing).difference(CONTEXT_INPUTS) else "required"
            add("inputs", status, ", ".join(missing), "Supply strategy inputs in the staged or managed packet.")
        from .target_cli import require_snapshot
        try:
            require_snapshot(access, "scout")
            check("researcher" in access["roles"], "Missing researcher.")
        except ConfigError:
            add("sources", "blocked", "Missing snapshot or research role.", "Select the Research profile.")
        if not target and run["searchStrategy"] == "one-proof-away":
            atlas = access["roles"].get("scout", {}).get("operations", {}).get("atlas.list", {})
            if atlas.get("primary") != "wiki-http":
                add("atlas", "required", "No live atlas route.", "Supply a complete pinned pool via the managed host.")
        add("target" if target else "discovery", "required", "Current evidence required.",
            "Resolve the exact assignment and screen it." if target else "Rank the full pool and screen up to five paths.")
    else:
        from .procedures import PROCEDURES
        spec = PROCEDURES[subject]
        add("contract", "required", "Use the subject verifier.", contract(subject))
        add("subject-procedure", "required", spec.skill, "Review " + ", ".join(spec.checks)
            + " via subjects handoff with the exact assignment.")
        add("duplicates", "required", "Check desk, past results and all PR states including batches before work.",
            "Compare the strongest result and identify a new contribution.")
    tools = ["git", "gh", "codex"] + (["docker", "curl"] if subject != "math" else [])
    missing = [name for name in tools if not shutil.which(name)]
    if missing:
        add("commands", "warning", "Not on PATH: "+", ".join(missing),
            "Check the selected host and required subject tools in INSTALL.md.")
    add("host", "required", "Effective settings, cancellation and scoped counters need host evidence.",
        "Use the managed host connection. A model catalogue alone is insufficient.")
    if not private_trial:
        add("balance", "required", "A fresh weekly measurement is required.", "Read the weekly window at the decision.")
    cfg = shared.config(root)
    if cfg and cfg["autoPR"]:
        message = ("Close verifies and squash-merges a private archive PR." if cfg.get("autoMerge")
                   else "Close attempts a private archive PR.")
        add("privatePR", "warning", message, "Verify authority before opening.")
    observed = {}
    reviewer = run["team"]["workers"].get("proof_reviewer")
    if state and (readiness_options is not None or reviewer):
        from contextlib import closing
        path = project.local(root, "vault/sessions.sqlite")
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as ledger:
            if ledger.execute("SELECT 1 FROM sqlite_master WHERE name='starts'").fetchone():
                observed = {role: startup_observations(ledger, role, worker)
                            for role, worker in run["team"]["workers"].items() if role != "lead"
                            and (readiness_options is not None or role == "proof_reviewer")}
    hold = max([STARTUP, *observed.get("proof_reviewer", [])])
    share = 1 if auto else HOST_LIMIT
    fits = bool(reviewer and reviewer["moduleRole"] and
                (prefs["tokens"] is None or prefs["tokens"]//share >= hold+500))
    result = dict(subject=subject, target=target, project=str(root), profile=profile["name"], team=team["name"],
                limit=run["team"]["effectiveLimit"], lead=team["lead"], mode=run["researchMode"],
                strategy=run["searchStrategy"], learning=access["learning"], history=info["history"],
                policy=prefs, localLean=access["localLean"]["enabled"], paidCredits=False, publicAuthorized=False,
                privateAutoPR=bool(cfg and cfg["autoPR"]), providerStatus="unprobed",
                delegation=dict(startupFloor=hold, review500Fits=fits, hostVerified=False, sharedBudget=auto),
                closeout=dict(held=0 if not active else sessions.report(state)["held"], session=state["id"] if active else None),
                status="blocked" if any(c["status"] == "blocked" for c in checks) else "awaiting-host",
                checks=checks)
    if readiness_options is not None:
        from .readiness import extend
        extend(result, root, run, profile_record, team_record, state if active else None,
               cfg, catalogue_state, observed, **readiness_options)
    return result


def apply_limits(data, changes, *, continuous=False):
    p = data["policy"] = effective_policy(data["policy"], changes, continuous=continuous)
    if p["tokens"] is not None:
        share = 1 if data["delegation"].get("sharedBudget") else HOST_LIMIT
        data["delegation"]["review500Fits"] &= p["tokens"]//share >= data["delegation"]["startupFloor"]+500
    return p


def emit(result):
    raw = canonical(result)
    try:
        print(raw.decode(), flush=True)
    except UnicodeEncodeError:
        # Embedded hosts may provide a legacy text stream. Preserve every JSON value.
        print(json.dumps(result, ensure_ascii=True, sort_keys=True), flush=True)


def execute(args):
    check(args.config_dir is None, "Use a private project instead of global settings.")
    group = args.group
    changes = {k: getattr(args,k) for k in ("tokens","reserve","seconds") if getattr(args,k,None) is not None}
    if getattr(args, "no_token_limit", False):
        changes["tokens"] = None
    if getattr(args,"public_submission",None):
        changes["publicSubmission"] = args.public_submission == "enabled"
    if group == "install":
        check(args.project is None, "Use install DIRECTORY.")
        from .journey import OFFER, vault
        result = setup.install(args.directory, changes, args.pages, args.preview)
        result["githubVault"] = (dict(choice="ask", question=OFFER) if args.preview and not args.directory.exists()
                                 else vault(Path(result["project"])))
        emit(result)
        return 0
    root = project.project_root(args.project or Path.cwd())
    check(project.local(root,".lts/project.json").is_file(), "Open the private project or use install DIRECTORY.")
    if group == "observer":
        from .observer import command
        emit(command(root, args.action, args.version))
        return 0
    if group in ("settings", "confirm"):
        from . import preferences
        with Store(project.settings(root)) as db:
            if group == "confirm":
                emit(preferences.confirm(root, db, args.delivery, periodic=args.periodic))
            else:
                view = preferences.overview(root, db, changes)
                if args.text:
                    print(preferences.render(view))
                else:
                    emit(view)
        return 0
    if group == "campaign-recover":
        from .campaign import recover_discovery
        emit(recover_discovery(root, args.request, args.session, apply=args.apply))
        return 0
    if group == "campaign-status":
        from .campaign import status
        emit(status(root))
        return 0
    if group == "trial":
        from .trial import run
        check(args.target is None or args.target.strip(), "Supply an exact target.")
        emit(run(root, args.target))
        return 0
    if group in ("next", "local-only"):
        from .journey import local_only, route
        emit(route(root, args.target) if group == "next" else local_only(root))
        return 0
    if group == "upgrade":
        result = setup.upgrade(root, args.directory, changes, args.apply)
        emit(result)
        return 2 if result["conflicts"] else 0
    folder = project.settings(root)
    if group == "configure":
        setup.require_closed(root)
        check(project.local(root, setup.POLICY).exists(), "Configure a guided project. Preview upgrade first.")
        from . import config, preferences, strategy_policy
        selection = {k: v for k, v in vars(args).items() if k in config.DEFAULTS and v is not None}
        methods = {k: v for k, v in vars(args).items() if k in config.METHOD_DEFAULT and v is not None}
        if args.methodMode is not None:
            methods["mode"] = args.methodMode
        weights = getattr(args, "weights", None)
        check(sum(map(bool, (selection, methods, changes, weights))) <= 1,
              "Save one group at a time: selection, methods, routes or project limits.")
        if methods:
            emit(strategy_policy.configure(root, methods))
        elif weights:
            routes = dict(zip(config.DESK_WEIGHTS, weights))
            config.save_policy(root, config.policy(root), routes=routes)
            emit(dict(weights=routes))
        elif selection:
            with Store(folder) as db:
                preview = db.bind(selection)
                db.bind(selection, action="select", expected=preview["digest"])
                project.local(root, preferences.CONFIRMATION).unlink(missing_ok=True)
                emit(preferences.overview(root, db))
        else:
            saved = config.policy(root)
            updated = config.validate_policy(saved | changes)
            if updated != saved:
                project.local(root, preferences.CONFIRMATION).unlink(missing_ok=True)
                config.save_policy(root, updated)
            emit(updated)
        return 0
    if group == "start":
        from .statements import requested
        check(not requested(args.target) or args.auto, "Use start --auto for statement assignments.")
        from .campaign import require_owner
        previous = setup.last(root)
        if not (args.managed and previous and not previous["closed"]):
            require_owner(root)
    subject = subject_for(args.subject, args.target)
    with Store(folder) as db:
        if group == "ready":
            from .readiness import render
            data = describe(root, db, subject, args.target, readiness_options=dict(
                effective=effective_policy(setup.policy(root), changes, continuous=args.continuous), assignment=changes,
                probe=args.probe, archive_authorized=args.archive_authorized, operation=args.operation))
            if args.text:
                print(render(data))
            else:
                emit(data)
            default_blocked = data["legacyBlocked"] if args.operation == "research" else data["status"] == "blocked"
            return 2 if default_blocked or (args.require_ready and data["status"] != "ready") else 0
        if args.auto:
            from .mcp_config import MARKER
            config = project.local(root, ".codex/config.toml")
            check(not config.exists() or MARKER not in config.read_text("utf8"),
                  "Use the lts-research skill in this Codex chat. The desk assigns work.")
        data = describe(root, db, subject, args.target, auto=args.auto)
        apply_limits(data, changes, continuous=args.continuous)
        if args.continuous:
            from uuid import uuid4
            from . import campaign
            check(args.auto and not args.target and not data["target"] and subject == "math"
                  and data["status"] != "blocked", "Continuous mode requires unassigned automatic mathematics.")
            check(not data["privateAutoPR"] or args.archive_authorized, "Authorize private archive PRs first.")
            policy = data["policy"]
            result = campaign.run(root, None, emit, request=uuid4().hex, rounds=None,
                                  seconds=policy["seconds"], tokens=policy["tokens"], reserve=policy["reserve"],
                                  archive_authorized=args.archive_authorized)
            emit(result)
            return 0 if result["status"] == "closed" else 2
        if args.text:
            check(not getattr(args, "managed", False), "Managed requests use JSONL.")
            if group == "start" and args.auto:
                from .controller import render, start
                return start(root, db, data, args.archive_authorized, render)
            print(f"{data['profile']} / {data['team']} / {data['mode']} / {data['strategy']} [{data['status']}]")
            print(json.dumps(data["policy"]))
            for item in data["checks"]:
                print(item["status"], item["code"], item["reason"], item["action"])
        elif group == "start" and args.auto:
            from .controller import start
            return start(root, db, data, args.archive_authorized, emit)
        else:
            emit(data)
        if subject != "math":
            return 2
        if not args.managed:
            if data["status"] == "blocked" or any(
                    c["code"] == "evidence" and c["status"] != "ok" for c in data["checks"]):
                return 2
            from .lead import conduct
            return conduct(root, db, data, args.archive_authorized, emit)
        if any(c["status"] == "blocked" and c["code"] != "resume" for c in data["checks"]):
            return 2
        from .managed import serve
        return serve(root, db, data, sys.stdin.buffer, emit)
