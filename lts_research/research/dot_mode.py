"""Private selection and handoff ledger for an external Dot coordinator."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
from time import monotonic, time
from uuid import uuid4

from lts_research.research import managed
from lts_research import onboarding, project
from lts_research.lts import screen
from lts_research.memory import shared
from lts_research.config import check, fields, fingerprint, parse
from lts_research.ledger import canonical
from lts_research.store import Store
from lts_research.lts.targets import Graph, text

LEDGER = "vault/dot-trials.sqlite"
MAX_SECONDS = 900
MAX_WORKERS = 4
MAX_PACKET = 16 << 20
TERMINAL = ("completed", "interrupted", "not-started")


def commands(groups):
    group = groups.add_parser("dot", help="select and track a private trial; the Dot runs and cancels workers")
    sub = group.add_subparsers(dest="action", required=True)
    for action in ("plan", "open"):
        parser = sub.add_parser(action)
        parser.add_argument("--packet", default="workspace/current.json")
        parser.add_argument("--screened-target", action="append", required=True,
                            help="exact public mathematics target cleared by the coordinator; up to five")
        if action == "open":
            parser.add_argument("--authorized", action="store_true")
            parser.add_argument("--seconds", type=int, default=MAX_SECONDS)
    sub.add_parser("status")
    for action in ("reserve", "bind", "finish", "close"):
        parser = sub.add_parser(action)
        parser.add_argument("session")
        if action == "reserve":
            parser.add_argument("role")
        if action in ("bind", "finish"):
            parser.add_argument("reservation")
        if action == "bind":
            parser.add_argument("worker")
        if action == "finish":
            parser.add_argument("--worker")
            parser.add_argument("--outcome", choices=TERMINAL, required=True)
            parser.add_argument("--observed-stopped", action="store_true")
        if action == "close":
            parser.add_argument("--outcome", choices=("completed", "partial", "stopped"), required=True)


def current(db):
    if db.execute("SELECT 1 FROM sqlite_schema WHERE name='trials'").fetchone() is None:
        return None
    row = db.execute("SELECT data FROM trials ORDER BY rowid DESC LIMIT 1").fetchone()
    return parse(row[0]) if row else None


def last(root):
    path = project.local(root, LEDGER)
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return current(db)


def active(root):
    return (last(root) or {}).get("closed") is False


def select(root, run, packet_path, targets, now):
    check(1 <= len(targets) <= 5 and len(set(targets)) == len(targets), "Clear one to five distinct targets.")
    check(all(not k.startswith("statements/") for k in targets), "Dot mode is for existing mathematics problems.")
    path = project.local(root, packet_path)
    check(path.is_file() and path.stat().st_size <= MAX_PACKET, "Missing or oversized private evidence packet.")
    packet = parse(path.read_bytes())
    fields(packet, ("snapshot", "inventories", "assumptions", "main", "desk", "observedAt"),
           ("context", "candidateOrder", "poolSize", "researchOnly", "deskOnly", "wikiAdvisory", "protocolReporting", "observedMain", "scopeReceipt"))
    check(type(packet.get("researchOnly", False)) is bool, "Invalid private evidence marker.")
    from lts_research.lts.desk_only_mode import packet_marker
    selected_mode = packet_marker(packet, targets[0] if len(targets) == 1 else None)
    graph = Graph(packet["snapshot"])
    pin = fingerprint(packet["snapshot"])
    check(graph.complete and screen.sha(packet["main"]) == graph.revision, "Use complete evidence at one main revision.")
    when = packet["observedAt"]
    check(type(when) in (int, float) and 0 <= now-when <= 300, "Refresh stale upstream and desk evidence.")
    check(set(targets) <= graph.rows.keys() and all(k.split("/")[0] in ("catalogue", "extra") for k in targets),
          "Use exact pinned mathematics paths.")
    order = managed.pool_for(graph, run, None, packet)
    check(not order["missing"], "Missing ranking evidence.")
    for row in (r for r in order["candidates"] if r["id"] in targets):
        key = row["id"]
        inventory, desk = packet["inventories"].get(key), packet["desk"].get(key, {})
        if (not inventory or row["progress"] != "open" or desk.get("revision") != graph.revision
                or desk.get("complete") is not True or desk.get("matches") != []):
            continue
        verdict = screen.evaluate(graph, key, pin, inventory, strategy=run["searchStrategy"])
        if verdict["eligible"]:
            return dict(target=key, revision=graph.revision, pin=row["pin"], snapshot=pin,
                        screen=verdict["evidence"], desk=fingerprint(desk),
                        assumptions=text(packet["assumptions"].get(key)),
                        firstTest=managed.tree_test(graph, key)["nextTest"], strategy=run["searchStrategy"],
                        **({"deskOnly": selected_mode, "researchOnly": True,
                            "protocolReporting": packet["protocolReporting"], "wikiAdvisory": packet["wikiAdvisory"],
                            "observedMain":packet.get("observedMain",graph.revision),
                            **({"scopeReceipt":packet["scopeReceipt"]} if "scopeReceipt" in packet else {})}
                           if selected_mode else {}))
    check(False, "No cleared candidate passed rank, duplicate and desk checks.")


def expired(state, now, tick):
    return not (state["started"] <= now < state["deadline"] and state["tick"] <= tick < state["tickDeadline"])


def view(root, state, now, tick):
    if state is None:
        return {"session": None}
    stop = not state["closed"] and (expired(state, now, tick) or project.local(root, ".lts/STOP").exists())
    return {k: v for k, v in state.items() if k not in ("tick", "tickDeadline", "configuration", "policy")} | dict(
        mode="dot-private", stopRequired=stop, dispatch=False, publication=False, tokenUsage=None, weeklyAllowance=None)


def execute(args, *, clock=time, ticks=monotonic):
    check(args.project is not None, "Select a private project with --project.")
    root = project.project_root(args.project)
    with Store(project.settings(root)) as settings, settings.db:
        # Standard session admission also takes this lock. They cannot both open.
        settings.db.execute("BEGIN IMMEDIATE")
        from lts_research.config import project_settings
        preview = project_settings(root, settings) if args.action in ("plan", "open") else None
        run = preview["run"] if preview else settings.bound({})
        now, tick = clock(), ticks()
        if args.action in ("plan", "open"):
            prefs = preview["policy"]
            check(not prefs["publicSubmission"] and prefs["tokens"] is None and not shared.config(root)
                  and run["permissions"]["storage"] == "vault" and not run["permissions"]["localLean"]["effective"],
                  "Use a private, local-vault project with no saved token cap or local Lean.")
            result = select(root, run, args.packet, args.screened_target, now)
            if args.action == "plan":
                return result | dict(mode="dot-private", dispatch=False, publication=False)
            onboarding.require_closed(root)
        path = project.local(root, LEDGER)
        if args.action == "status":
            return view(root, last(root), now, tick)
        check(path.exists() or args.action == "open", "No Dot trial ledger.")
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS trials(id TEXT PRIMARY KEY,data BLOB NOT NULL)")
            state = current(db)
            if args.action == "open":
                check(args.authorized is True and type(args.seconds) is int and 1 <= args.seconds <= MAX_SECONDS,
                      "Explicit authorization and a duration of 1–900 seconds are required.")
                check(not project.local(root, ".lts/STOP").exists(), "Stop signal present.")
                check(not state or state["closed"], "Reconcile and close the existing Dot trial.")
                length = min(args.seconds, prefs["seconds"])
                workers = [role for role, worker in run["team"]["workers"].items()
                           if role != "lead" and worker["status"] == "eligible" and worker["moduleRole"]]
                state = dict(result, session=uuid4().hex, started=now, deadline=now+length, tick=tick,
                             tickDeadline=tick+length, closed=False, configuration=run["digest"], policy=fingerprint(prefs), workers={},
                             roles=workers, slots=min(MAX_WORKERS, max(0, run["team"]["effectiveLimit"]-1)))
                db.execute("INSERT INTO trials VALUES (?,?)", (state["session"], canonical(state)))
                return view(root, state, now, tick)
            check(state and not state["closed"] and state["session"] == args.session, "No matching open Dot trial.")
            workers = state["workers"]
            reply = {}
            if args.action == "reserve":
                # Recheck settings and hard expiry on each admission, not on terminal cleanup.
                check(run["digest"] == state["configuration"] and fingerprint(onboarding.policy(root)) == state["policy"]
                      and not shared.config(root)
                      and not view(root, state, now, tick)["stopRequired"], "Stop; deadline or approval changed.")
                from lts_research.research.sessions import worker_slot
                worker_slot(args.role, state["roles"], state["slots"], workers.values())
                reservation = uuid4().hex
                workers[reservation] = dict(role=args.role, worker=None, outcome=None)
                reply["reservation"] = reservation
            elif args.action == "bind":
                # Record a late handle for cancellation; this never authorizes a launch.
                w = workers.get(args.reservation)
                check(w and w["worker"] is None and w["outcome"] is None
                      and re.fullmatch(r"[a-zA-Z0-9_./:-]{1,160}", args.worker)
                      and all(v["worker"] != args.worker for v in workers.values()), "Reject mismatched worker binding.")
                w["worker"] = args.worker
            elif args.action == "finish":
                w = workers.get(args.reservation)
                check(w and w["outcome"] is None and args.observed_stopped is True,
                      "Confirm the external worker state before recording an outcome.")
                if args.outcome == "not-started":
                    check(args.worker is None and w["worker"] is None, "A bound worker must be reconciled.")
                else:
                    check(args.worker and args.worker == w["worker"], "Wrong external worker handle.")
                w["outcome"] = args.outcome
            elif args.action == "close":
                check(all(w["outcome"] in TERMINAL for w in workers.values()), "Confirm every worker stopped before close.")
                check(args.outcome != "completed" or not view(root, state, now, tick)["stopRequired"],
                      "An expired or stopped trial cannot be marked completed.")
                state.update(closed=True, finished=now, outcome=args.outcome)
            db.execute("UPDATE trials SET data=? WHERE id=?", (canonical(state), state["session"]))
            return view(root, state, now, tick) | reply
