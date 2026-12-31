"""Local bookkeeping for a Codex-led desk round. No desk client, model or scheduler."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import sys
from time import time

from lts_research.memory import archive_cli, shared
from lts_research.research import campaign, research_notes
from lts_research import journey, native, onboarding, preferences, project
from lts_research.research import agent_models, attestations
from lts_research.lts import desk_backoff, desk_checks
from lts_research.evaluation import desk_observer
from lts_research.skills import desk_skills
from lts_research.evaluation.desk_history import statistics
from lts_research.config import check, fields, fingerprint, parse
from lts_research.ledger import canonical
from lts_research.store import Store

DESK = {"next": [], "level-warmup": ["--level", "warmup"],
        **{k: ["--kind", k] for k in ("step", "formalize", "open", "warmup")}}
INCIDENT_LIMIT = desk_backoff.INCIDENT_LIMIT
NO_VERDICT = ("checker_fault", "infrastructure", "awaiting-run")
OUTCOMES = ("pending", "accepted", "rejected", "merged", *NO_VERDICT)
COLUMNS = ("route", "kind", "target", "source", "topic", "lemma", "seconds", "tokens", "stage", "reason")


def commands(groups):
    actions = groups.add_parser("chat", help="native Codex round records").add_subparsers(dest="action", required=True)
    actions.add_parser("status")
    actions.add_parser("mcp-replay", help="validate an offline named assignment trace on stdin")
    actions.add_parser("mcp-reads", help="group native reads from a JSON list on stdin")
    actions.add_parser("mcp-check", help="compare sanitized host inventories on stdin without probing")
    pause = actions.add_parser("assignment-pause", help="classify a directly observed steps_paused response on stdin")
    pause.add_argument("--status", type=int, required=True)
    pause.add_argument("--content-type", required=True)
    pause.add_argument("--observed-at", type=int, required=True, metavar="UNIX_SECONDS")
    pause.add_argument("--retry-after", help="actual HTTP Retry-After header, if captured")
    pause.add_argument("--direct-next", action="store_true",
                       help="confirm direct official next response, without redirect or challenge")
    models = actions.add_parser("models", help="native launch arguments or local host verification")
    models.add_argument("--check", nargs=3, action="append", metavar=("ROLE", "THREAD", "SINCE"))
    models.add_argument("--round")
    models.add_argument("--assignment", type=int)
    models.add_argument("--attest", action="store_true")
    actions.add_parser("summary").add_argument("round")
    recall = actions.add_parser("recall")
    recall.add_argument("target")
    recall.add_argument("--full", action="store_true", help="include historical text, even superseded candidates")
    actions.add_parser("overlap", help="compare exact paths in a public PR shortlist from stdin").add_argument("path")
    route = actions.add_parser("route", help="suggest a desk route for this round")
    route.add_argument("round")
    mix = route.add_mutually_exclusive_group()
    mix.add_argument("--adaptive", action="store_true", help="adjust the default mix for exact statement skips")
    mix.add_argument("--allow", nargs="+", choices=DESK, default=tuple(desk_checks.DEFAULT_WEIGHTS),
                       help="replace the default mix with only the permitted routes")
    screen = actions.add_parser("screen", help="prepare a pinned ancestor query or check its response on stdin")
    screen.add_argument("round")
    screen.add_argument("route", choices=DESK)
    screen.add_argument("target")
    screen.add_argument("--revision", required=True)
    screen.add_argument("--with-prs", action="store_true", help="also inspect indexed statement PRs")
    screen.add_argument("--pr", type=int, action="append", default=[], help="include a known relevant PR")
    mode = screen.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--live", action="store_true", help="read exact public paths via GitHub with bounded refresh")
    from lts_research.skills.methods import ROLES
    skills = actions.add_parser("skills", help="list local and bundled MCP skill choices without loading services")
    skills.add_argument("--details", action="store_true")
    skills.add_argument("--role", choices=ROLES)
    plan = actions.add_parser("plan")
    plan.add_argument("route", choices=DESK)
    plan.add_argument("kind")
    plan.add_argument("target")
    plan.add_argument("--skill", choices=desk_observer.METHODS)
    plan.add_argument("--fit", nargs="+", choices=desk_skills.OPTIONAL,
                      help="optional methods judged suitable by the lead for this specific problem")
    for name in ("incident", "empty", "reflect", "record", "close", "outcome", "mcp-outcome"):
        cmd = actions.add_parser(name)
        cmd.add_argument("round")
        if name == "reflect":
            cmd.add_argument("--observer", nargs=2, metavar=("THREAD", "SINCE"))
            continue
        if name == "incident":
            cmd.add_argument("route", choices=DESK)
            cmd.add_argument("request_id", help="random local request ID, 32 lowercase hex digits")
            cmd.add_argument("--consecutive", type=int, help="positive persisted incident count")
            cmd.add_argument("--only-1102", action="store_true", help="entire streak is confirmed Cloudflare 1102")
        elif name == "empty":
            cmd.add_argument("route", choices=DESK)
            cmd.add_argument("--seconds", type=int, required=True)
        elif name == "close":
            cmd.add_argument("--archive", action="store_true")
        else:
            cmd.add_argument("number", type=int)
            if name == "record":
                cmd.add_argument("--measure-from", type=int, metavar="MS")
            if name == "outcome":
                cmd.add_argument("verdict", choices=OUTCOMES)
                cmd.add_argument("evidence")
                cmd.add_argument("--lean", choices=("passed", "failed"))
                cmd.add_argument("--credit", choices=("awarded", "denied"))
                cmd.add_argument("--points", type=int)


def validate_wait(wait):
    if "afterItems" in wait:
        check(type(wait["afterItems"]) is int and wait["afterItems"] >= 0, "Invalid empty request position.")
        fields(wait, ("route", "seconds", "afterItems"))
    else:
        fields(wait, ("route", "seconds"))
    check(wait["route"] in DESK and type(wait["seconds"]) is int and
          0 <= wait["seconds"] <= 31536000, "Invalid empty request.")


def public_binding(key, number, item):
    return fingerprint([key, number, *(item[k] for k in ("route", "kind", "target", "revision", "receipt"))])


def validate(item, *, public_target=None, bundling=False):
    fields(item, COLUMNS, ("report", "revision", "receipt", "observation"))
    for key in ("route", "kind", "target", "source", "topic", "stage", "reason"):
        value = item[key]
        if key != "target" or value != public_target:
            research_notes.safe(value)
        check(len(value) <= 200 and value.isprintable(), "Use short printable fields.")
    check(item["route"] in DESK and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", item["target"]),
          "Use a desk route and bare problem ID.")
    desk_observer.validate_assignment(item)
    check(item["lemma"] is None or type(item["lemma"]) is bool, "Invalid lemma signal.")
    check(type(item["seconds"]) is int and 0 <= item["seconds"] <= 31536000, "Invalid duration.")
    obs = item.get("observation", {})
    check(sum(obs.get(key, 0) for key in desk_observer.TIMINGS) <= item["seconds"],
          "Screening and incident durations must fit inside the assignment.")
    tokens = item["tokens"]
    check(tokens is None or type(tokens) is int and tokens >= 0, "Unknown usage must be null.")
    if item["stage"] == "skip":
        check(set(item)-{"observation"} == set(COLUMNS) and "reviewedSha256" not in item.get("observation", {}),
              "A skip only needs a reason.")
        return
    check(item["stage"] in (*research_notes.STAGES, "submitted"), "Unknown stage.")
    check(re.fullmatch("[0-9a-f]{40}", item["revision"]), "Pin the upstream revision.")
    if item["stage"] == "submitted":
        check(len(research_notes.safe(item["receipt"])) <= 300, "Invalid receipt.")
    else:
        check("receipt" not in item, "Unexpected receipt.")
    fields(item["report"], ("summary", "work"), ("counterexample", "witnessContract"))
    if "counterexample" in item["report"]:
        check(item["report"]["counterexample"] is not None and item["route"] != "formalize",
              "Expected a reviewed counterexample.")
    if "witnessContract" in item["report"]:
        check(item["report"]["witnessContract"] is not None, "Missing witness contract.")
    # Bundles validate against the actual immutable checkpoint below.
    if not bundling:
        attachment({}, item)
    if "observation" in item:
        desk_observer.check_review(item)


def attachment(row, item):
    report = item["report"]
    stage = "pending" if item["stage"] == "submitted" else item["stage"]
    return research_notes.build(dict(row, target=row.get("target", item["target"])), report["work"],
                                report["summary"], stage, item["topic"], counterexample=report.get("counterexample"),
                                witness=report.get("witnessContract"))


def bundle(key, data, details):
    """One private proposal, with a separate searchable record for every substantive attempt."""
    rows, selection = [], []
    items = data["items"]
    for index, item in enumerate(items, 1):
        public = data.get("publicTargets", {}).get(str(index))
        if public:
            check(public == public_binding(key, index, item), "Changed public assignment.")
        validate({k: v for k, v in item.items() if k not in ("end", "observed")},
                 public_target=item["target"] if public else None, bundling=True)
        entry = {k: item[k] for k in COLUMNS}
        if "receipt" in item:
            entry["receipt"] = item["receipt"]
        if "snapshot" in data:
            entry["observed"] = bool(data["snapshot"]["diary"]) and item["observed"]
            if details and entry["observed"] and "observation" in item:
                entry["observation"] = item["observation"]
        selection.append(entry)
        if item["stage"] == "skip":
            continue
        target = ("statements/" if item["route"] == "formalize" else "") + item["target"]
        state = dict(id=f"chat/{key}/{index}", start=item["end"]-item["seconds"], end=item["end"],
                     mode="chat", strategy=item["route"], target=target, revision=item["revision"])
        summary = item["report"]["summary"]
        if details and "counterexample" in item["report"]:
            entry["counterexample"] = item["report"]["counterexample"]
        hints = dict(method=summary["approach"], outcome=summary["finding"], failure=summary["gap"],
                     next=summary["next"], lemmas=[summary["lemmas"]])
        row = shared.checkpoint(state, hints, item["tokens"])
        note = attachment(row, item)
        if details:
            row["research"] = note
        entry["record"] = row["id"]
        rows.append(row)
    total = sum(i["tokens"] for i in items) if all(i["tokens"] is not None for i in items) else None
    snapshot = data.get("snapshot", {})
    end = items[-1]["end"] if items else snapshot["end"]
    start = min((i["end"]-i["seconds"] for i in items), default=end)
    state = dict(id="chat/"+key, start=start, end=end,
                 mode="chat", strategy="desk", target="discovery", revision=None)
    result = shared.checkpoint(state, None, total)
    if details and snapshot.get("diary"):
        result.update(observerDiary=snapshot["diary"], empty=data.get("empty", []), outcomes=snapshot["outcomes"])
        if "observerModel" in data:
            agent_models.validate(data["observerModel"])
            result["observerModel"] = data["observerModel"]
    return dict(result, outcome=f"{len(items)} desk assignments, {len(rows)} attempts",
                selection=selection, attempts=rows)


def queue_archive(root, cfg, row):
    key = row["id"]
    with closing(sqlite3.connect(project.local(root, "vault/sessions.sqlite"))) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS research_sessions(id TEXT PRIMARY KEY, data BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS archive_queue(id TEXT PRIMARY KEY, repo INTEGER, "
                   "record BLOB, receipt BLOB)")
        raw = canonical(row)
        db.execute("INSERT OR IGNORE INTO archive_queue VALUES(?,?,?,NULL)", (key, cfg["id"], raw))
        check(db.execute("SELECT repo, record FROM archive_queue WHERE id=?", (key,)).fetchone()
              == (cfg["id"], raw), "Conflicting private checkpoint.")
    return key


def update(root, args, access, team=None):
    root = project.project_root(root)
    result, cfg, key, numbers = _record(root, args, access, team)
    if key or numbers:
        with archive_cli.archive_lock(root):
            check(shared.config(root) == cfg, "Archive binding changed. Check pending rounds.")
            source = shared.remote(cfg, access)
            if key:
                result["archive"] = archive_cli.flush_locked(root, cfg, source, key, merge=bool(cfg.get("autoMerge")))
            if numbers:
                from lts_research.memory import vault_events
                check(shared.config(root) == cfg, "Archive binding changed. Reconcile separately.")
                if key:
                    source = shared.remote(cfg, access)
                result["followup"] = vault_events.reconcile(root, cfg, source, numbers)
    return result


@campaign.exclusive
def _record(root, args, access, team):
    onboarding.require_closed(root)
    campaign.require_owner(root)
    key = args.round
    check(re.fullmatch("[0-9]{8}-[a-z0-9]{1,24}", key), "Use YYYYMMDD-suffix.")
    check(access["storage"] == "vault", "Private storage disabled.")
    name = f"vault/chat/{key}.json"
    path = project.local(root, name)
    cfg = shared.config(root)
    observing = access["learning"] != "off"
    path.parent.mkdir(exist_ok=True, mode=0o700)
    data = parse(path.read_bytes()) if path.exists() else dict(items=[], outcomes={}, closed=False, binding=cfg)
    items = data["items"]
    result = dict(round=key)
    closing_round = args.action == "close"
    if args.action == "incident":
        check(not data["closed"], "Round closed.")
        check(args.route in DESK and re.fullmatch("[0-9a-f]{32}", args.request_id),
              "Use a local desk request ID and route.")
        incidents = data.setdefault("incidents", {})
        check(incidents.setdefault(args.request_id, args.route) == args.route, "Conflicting incident route.")
        streak = getattr(args, "consecutive", None)
        only = getattr(args, "only_1102", False)
        check(not only or streak is not None, "1102 backoff needs a guard streak.")
        if streak is not None:
            check(type(streak) is int and streak > 0, "Expected a positive incident count.")
            closing_round, result["delaySeconds"] = desk_backoff.policy(streak, only)
            check(data.setdefault("streaks", {}).setdefault(args.request_id, streak) == streak,
                  "Conflicting incident streak.")
            check(data.setdefault("only1102", {}).setdefault(args.request_id, only) == only,
                  "Conflicting desk classification.")
    elif args.action == "empty":
        check(observing and not data["closed"], "Observer disabled or round closed.")
        wait = dict(route=args.route, seconds=args.seconds, afterItems=len(items))
        validate_wait(wait)
        data.setdefault("empty", []).append(wait)
    elif args.action == "reflect":
        check(observing and not data["closed"], "Observer disabled or round closed.")
        reflection = parse(sys.stdin.buffer.read(4096))
        fields(reflection, ("worked", "loss", "next", "open"))
        for text in reflection.values():
            check(len(research_notes.safe(text)) <= 180 and text.isprintable(), "Use short private notes.")
        data["reflection"] = reflection
        ref = getattr(args, "observer", None)
        references = {"observer": dict(id=ref[0], since=int(ref[1]))} if ref else {}
        result.update(agent_models.capture(root, team, ["observer"], references))
        data["observerModel"] = result["models"]["observer"]
    elif args.action == "record":
        raw = sys.stdin.buffer.read(256001)
        check(len(raw) <= 256000, "Record too large.")
        item = parse(raw)
        check(isinstance(item, dict), "Expected a record.")
        references = item.pop("threads", {})
        check(isinstance(references, dict), "Expected local references.")
        native_submission = cfg and item.get("stage") == "submitted" and getattr(args, "native", False)
        target = item.get("target")
        sensitive = isinstance(target, str) and research_notes.SENSITIVE.search(target)
        validate(item, public_target=target if sensitive and native_submission else None)
        check(not data["closed"] and args.number == len(items)+1, "Closed round or out-of-order record.")
        start = getattr(args, "measure_from", None)
        if start is not None:
            check(observing and "lead" in item.get("observation", {}).get("roles", {}),
                  "Measurement needs an observed lead.")
        if not observing:
            item.pop("observation", None)
        elif "observation" in item:
            roles = item["observation"]["roles"]
            fields(references, (), set(roles)-{"lead"})
            check(all("runtime" not in turn for turn in roles.values()), "Use host thread references.")
            attestations.restore(root, key, args.number, item, references)
            result.update(agent_models.capture(root, team, roles, references))
            for role, turn in roles.items():
                turn["runtime"] = result["models"][role]
            if start is not None:
                result["tokens"] = agent_models.measure(item, references, start)
        references.clear()
        if native_submission:
            if sensitive:
                from lts_research.evaluation import observer_store, strategy_log
                with observer_store.database(root) as db:
                    plan = strategy_log.get(db, strategy_log.session(key, args.number))
                check(plan and all(plan["context"][k] == item[k] for k in ("route", "kind", "target", "revision")),
                      "Expected the exact frozen assignment and revision.")
            from lts_research.memory.vault_seal import require_record
            require_record(root, cfg, access, item)
            if sensitive:
                data.setdefault("publicTargets", {})[str(args.number)] = public_binding(key, args.number, item)
        items.append(dict(item, end=int(time()), observed=observing))
    elif args.action == "mcp-outcome":
        from lts_research.mcp_config import official as host_status
        from lts_research.lts.mcp_outcomes import observe
        host = host_status(root, access)
        check(host["reads"] and observing and 0 < args.number <= len(items), "Observation unavailable.")
        item = items[args.number-1]
        check(item["stage"] == "submitted" and item["observed"], "Expected an observed submission.")
        raw = sys.stdin.buffer.read(4097)
        check(len(raw) <= 4096, "Expected one compact observation.")
        prior = data["outcomes"].get(str(args.number), {})
        current = observe(item, prior, parse(raw), host["excluded"])
        result.update(changed=current != prior, scope="local")
        if current == prior:
            return result, cfg, None, []
        data["outcomes"][str(args.number)] = current
    elif args.action == "outcome":
        check(0 < args.number <= len(items) and items[args.number-1]["stage"] == "submitted",
              "Expected a submitted attempt.")
        check(len(research_notes.safe(args.evidence)) <= 300, "Expected a short official reference.")
        official = data["outcomes"].setdefault(str(args.number), {})
        check(not any(k.endswith("Source") for k in official), "Keep the receipt-bound MCP stream separate.")
        if args.verdict in NO_VERDICT:
            check(not any(getattr(args, k, None) is not None for k in ("lean", "credit", "points")),
                  "A missing check or checker fault establishes no Lean result or award.")
            check(official.get("verdict") not in ("merged", "accepted", "rejected"),
                  "Keep the recorded verdict. Investigate conflicting evidence separately.")
            official.pop("lean", None)
        official.update(verdict=args.verdict, evidence=args.evidence)
        if observing and items[args.number-1]["observed"]:
            for field in ("lean", "credit", "points"):
                value = getattr(args, field, None)
                if value is not None:
                    check(field != "points" or value >= 0, "Invalid points.")
                    official[field] = value
    if closing_round:
        check(items or data.get("empty") or data.get("incidents"), "No desk activity recorded.")
        if args.action == "incident" or (not items and not data.get("empty")):
            data["interrupted"] = True
        if args.action == "close" and args.archive and (items or data.get("empty")):
            check(cfg and cfg["autoPR"] and cfg == data["binding"], "Automatic private archive unavailable.")
        if not data["closed"]:
            outcomes = {n: v for n, v in data["outcomes"].items() if items[int(n)-1]["observed"]}
            data["snapshot"] = dict(end=int(time()), outcomes=outcomes if observing else {},
                                    diary=desk_observer.diary(key, data) if observing else "")
        data["closed"] = True
    journey.write(root, name, data)
    if args.action == "record":
        attestations.path(root, key, args.number).unlink(missing_ok=True)
    if observing:
        try:
            if args.action == "record" and item.get("observation"):
                result["measurement"] = desk_observer.record(root, access, key, args.number, item)
            diary = desk_observer.diary(key, data)
            if diary:
                project.local(root, f"vault/chat/{key}.md").write_bytes(diary.encode())
        except shared.SAFE:
            result["warning"] = "Observer unavailable. Research record saved."
    result.update(assignments=len(items), closed=data["closed"])
    if data.get("incidents"):
        result.update(incidents=len(data["incidents"]), interrupted=bool(data.get("interrupted")))
    archive_round = args.action == "close" and args.archive and (items or data.get("empty"))
    checkpoint = None
    numbers = []
    if archive_round:
        row = bundle(key, data, bool(cfg.get("researchNotes")))
        checkpoint = queue_archive(root, cfg, row)
    if (getattr(args, "native", False) and cfg and cfg.get("autoMerge") and cfg.get("researchNotes")
            and data["closed"] and data["binding"] == cfg and
            (args.action == "outcome" or archive_round)):
        from lts_research.lts.verification import UPSTREAM
        selected = items if args.action == "close" else [items[args.number-1]]
        numbers = [int(m[1]) for i in selected if (m := re.search(
            r"https://github\.com/"+re.escape(UPSTREAM)+r"/pull/([1-9]\d*)\b", i.get("receipt", "")))]
    return result, cfg, checkpoint, numbers


def execute(args):
    if args.action == "mcp-replay":
        from lts_research.evaluation.mcp_actions import replay
        raw = sys.stdin.buffer.read(100001)
        check(len(raw) <= 100000, "Expected a compact synthetic trace.")
        return replay(parse(raw))
    if args.action == "assignment-pause":
        return desk_backoff.assignment_pause(
            args.status, args.content_type, sys.stdin.buffer.read(65537),
            args.observed_at, args.retry_after, direct_next=args.direct_next)
    if args.action == "overlap":
        from lts_research.lts.screen import overlap
        raw = sys.stdin.buffer.read(2000001)
        check(len(raw) <= 2000000, "Split the PR shortlist.")
        return overlap(args.path, parse(raw))
    root = project.project_root(args.project or Path.cwd())
    with Store(project.settings(root), readonly=True) as db:
        from lts_research.config import project_settings
        settings = project_settings(root, db) if args.action == "status" else None
        run = settings["run"] if settings else db.bind({})
        team = db.get("team", run["teamId"])["settings"]
    access = run["permissions"]
    if args.action in ("mcp-reads", "mcp-check"):
        from lts_research.lts.mcp_reads import inspect_host, plan as read_plan
        raw = sys.stdin.buffer.read(100001)
        check(len(raw) <= 100000, "Split the native read plan.")
        operation = inspect_host if args.action == "mcp-check" else read_plan
        return operation(root, access, native.connected(root, native.files_for(team)), parse(raw))
    if args.action == "route":
        adaptive = getattr(args, "adaptive", False)
        if adaptive:
            check(access["storage"] == "vault" and access["learning"] == "evolve",
                  "Adaptive advice requires Evolve and the Vault.")
        from lts_research.config import project_values
        return desk_checks.recommend(desk_checks.history(root, access, args.round), args.allow,
                                     adaptive=adaptive, weights=project_values(root)["routes"])
    if args.action == "screen":
        data = desk_checks.history(root, access, args.round, optional=True)
        combined = getattr(args, "with_prs", False)
        check(not getattr(args, "pr", []) or combined, "Use --pr with --with-prs.")
        check(not combined or (args.live and args.route == "formalize"), "Use --with-prs on live formalizations.")
        if getattr(args, "live", False):
            from lts_research.lts.public_github import PublicGitHub
            client = PublicGitHub.for_project(access, root, parallel_reads=combined)
            if combined:
                result = desk_checks.statement_screen(data, args.target, args.revision, client, args.pr)
            else:
                result = desk_checks.live_screen(data, args.route, args.target, args.revision, client)
        else:
            raw = sys.stdin.buffer.read(65537) if args.verify else None
            result = desk_checks.screen(data, args.route, args.target, args.revision,
                                       b"" if raw and len(raw) > 65536 else raw)
        if result["status"] == "duplicate":
            return result
        from lts_research.research.context import briefing, compact
        view = briefing(root, access, args.target)
        context = view.get("context", {})
        status = context.get("state") or (view.get("dossier") or {}).get("status") or (
            "unavailable" if view.get("warning") else "disabled")
        result["brief"] = dict(state=status, refs=context.get("refs"), verified=False,
                               findings=compact(view))
        if view.get("warning"):
            result.setdefault("warning", view["warning"])
        return result
    if args.action == "models":
        if getattr(args, "attest", False):
            return attestations.issue(root, access, team, args)
        check(getattr(args, "assignment", None) is None and getattr(args, "round", None) is None,
              "Use --attest with --round and --assignment.")
        return agent_models.command(root, team, args.check)
    if args.action == "skills":
        from lts_research.skills.methods import catalogue
        return dict(skills=catalogue(getattr(args, "role", None), getattr(args, "details", False)))
    if args.action == "status":
        from lts_research.mcp_config import official
        from lts_research.evaluation.mcp_actions import policy as action_policy
        state = journey.route(root)
        registered = native.connected(root, native.files_for(team))
        # A status read never grants permission for an individual public operation.
        state.pop("publicAuthorized", None)
        return dict(state, workflow="codex-chat", handoff=onboarding.handoff(root), mcpRegistered=registered, learning=access["learning"],
                    assignment="official-next-first", mcpRole="advisory", officialMcp=official(root, access),
                    actionPolicy=action_policy(),
                    deliveryChecks="per-candidate" if state["projectApproved"] else "private-only",
                    policy=settings["policy"], methods=settings["methods"], deskSettings=settings["desk"],
                    sources=settings["sources"], team=team, access=access["providers"],
                    limit=run["team"]["effectiveLimit"], storage=access["storage"], network=access["network"],
                    statementApproval=preferences.statement_approval(root, run, journey.receipt(root)),
                    desk={k: ["tools/oma.sh", "next", *v] for k, v in DESK.items()})
    if args.action == "summary":
        check(access["learning"] != "off" and access["storage"] == "vault", "Observer unavailable.")
        check(re.fullmatch("[0-9]{8}-[a-z0-9]{1,24}", args.round), "Use YYYYMMDD-suffix.")
        data = parse(project.local(root, f"vault/chat/{args.round}.json").read_bytes())
        report = desk_observer.breakdown(desk_observer.observed(data), data.get("empty", []),
                                         len(data.get("incidents", {})))
        report["observerModel"] = data.get("observerModel")
        return {k: report[k] for k in ("total", "route", "roles", "skills", "models", "byLead", "observerModel", "mcp",
                                       "byRouteAndKind", "skillCombinations") if k in report}
    if args.action == "plan":
        try:
            return desk_observer.plan(root, access, args.route, args.kind, args.target, args.skill,
                                      getattr(args, "fit", None))
        except shared.SAFE:
            return dict(warning="Observer unavailable. Keep the original task.")
    if args.action == "recall":
        from lts_research.research.context import briefing
        return dict(briefing(root, access, args.target),
                    notes=research_notes.recall(root, access, args.target, full=args.full))
    args.native = True
    return update(root, args, access, team)
