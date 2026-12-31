"""Private installation and versioned, non-secret project preferences."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile

from lts_research import native, project
from lts_research.lts.catalogue import SQLite, build
from lts_research.skills.skill_files import installed as skills
from .store import Store
from .private_path import outside_git
from .config import (POLICY, PROJECT_DEFAULTS as DEFAULT, check, parse, policy, save_policy as save,
                     validate_policy as validate)


def interpreter(root):
    # A hint for the lead, never an executable command or a source of authority.
    project.local(root, ".lts/interpreter.txt").write_text(sys.executable+"\n", encoding="utf-8")


def recent_sessions(root):
    """Read from the newest round. A private archive queue can exist before the first session."""
    path = project.local(root, "vault/sessions.sqlite")
    if not path.exists() or not path.stat().st_size:
        return
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_sessions'").fetchone():
            for raw, in db.execute("SELECT data FROM research_sessions ORDER BY rowid DESC"):
                yield parse(raw)


def last(root):
    with closing(recent_sessions(root)) as states:
        return next(states, None)


def handoff(root, *, in_campaign=False):
    """Local reservations only. Host activity and official ownership require live evidence."""
    from time import monotonic, time
    from lts_research.research import campaign, dot_mode
    pending = []
    now, tick = time(), monotonic()
    stop = project.local(root, ".lts/STOP").exists()
    for host, state in (("dot-private", dot_mode.last(root)), ("managed", last(root))):
        if not state or state["closed"]:
            continue
        if host == "dot-private":
            expired = dot_mode.expired(state, now, tick)
        else:
            expired = not state["start"] <= now < state["deadline"]
        stop = stop or expired
        workers = state.get("workers", state.get("tasks", {}))
        unresolved = [key for key, task in workers.items() if
                      (task.get("status") in ("reserved", "running") if "status" in task else task["outcome"] is None)]
        pending.append(dict(host=host, session=state.get("session", state.get("id")),
                            target=state.get("target"), deadline=state["deadline"], unresolved=unresolved,
                            tokens=state.get("tokens"), reserve=state.get("reserve")))
    for path in sorted(project.local(root, "vault/chat").glob("????????-*.json")):
        data = parse(project.local(root, "vault/chat/"+path.name).read_bytes())
        if not data["closed"]:
            items = data["items"]
            pending.append(dict(host="chat", session=path.stem, recorded=len(items), deadline=None,
                                target=items[-1].get("target") if items else None, unresolved=[]))
    from lts_research.evaluation import observer_store
    from lts_research.memory import dot_observer
    with observer_store.database(root) as db:
        if dot_observer.table(db):
            for raw, in db.execute("SELECT data FROM dot_observations AS a WHERE stage='start' "
                                   "AND NOT EXISTS (SELECT 1 FROM dot_observations WHERE id=a.id AND stage='close')"):
                row = dot_observer.start(parse(raw))
                if row.get("dotSession") and any(p["session"] == row["dotSession"] for p in pending):
                    continue
                end = row["started"] + row["budgetSeconds"]
                stop = stop or not row["started"] <= now < end
                pending.append(dict(host="dot", session=row["id"], target=row["target"],
                                    deadline=end, unresolved=[]))
    active = None if in_campaign else campaign.status(root)
    if active and active["status"] != "closed":
        active = {k: active.get(k) for k in ("request", "session", "deadline", "reserve", "remaining", "inFlight")}
        stop = stop or (active["deadline"] is not None and now >= active["deadline"])
    else:
        active = None
    uncertain = pending_delivery(root)
    if stop:
        action = "stop-and-reconcile"
    elif uncertain:
        action = "reconcile-original-client"
    elif len(pending) > 1:
        action = "reconcile-sessions"
    elif pending and pending[0]["unresolved"]:
        action = "reconcile-workers"
    elif active:
        action = "reconcile-campaign"
    elif pending:
        action = "verify-existing-assignment"
    else:
        action = "check-host-state"
    return dict(openSessions=pending, campaign=active, uncertain=uncertain, ownership="unknown", stop=stop, nextAction=action)


def pending_delivery(root):
    """Inspect the same durable intent that excludes a concurrent send."""
    from lts_research.lts.delivery_route import HOLD_STAGES
    path = project.local(root, "vault/delivery.sqlite")
    if not path.is_file():
        return []
    held, resolved, jobs = {}, set(), {}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table, column in (("jobs", "state"), ("routed", "data"), ("individual", "summary")):
            if table not in tables:
                continue
            for key, raw in db.execute(f"SELECT id,{column} FROM {table}"):
                item = parse(raw)
                stage, target = item["stage"], item["path"]
                if table == "routed":
                    key = "route:"+key
                if table == "jobs":
                    jobs[key] = stage
                    if stage not in ("closed", "monitor") or not item.get("pr"):
                        continue
                if table != "individual":
                    resolved.add(key)
                if (stage in HOLD_STAGES or stage in ("opening", "claim", "staging", "preflight", "dispatch",
                                                      "conflict", "unavailable", "await-sync")):
                    held[target] = dict(path=target, client=table, stage=stage)
        if "dispatch" in tables:
            for target, job in db.execute("SELECT path,job FROM dispatch"):
                if job not in resolved:
                    held.setdefault(target, dict(path=target, client="dispatch", stage=jobs.get(job, "unknown")))
    return list(held.values())


def require_closed(root, *, in_campaign=False, restricting=False, starting=False):
    state = handoff(root, in_campaign=in_campaign)
    check(not starting or not state["stop"], "Stop requested.")
    check(not state["campaign"], "Reconcile the pending campaign first.")
    if not restricting:
        check(not state["uncertain"], "Reconcile the previous delivery with the original client.")
    sessions = state["openSessions"]
    check(not sessions, "Close or reconcile the open Dot trial first." if sessions and sessions[0]["host"] == "dot-private"
          else "Close or reconcile the existing session first.")


def check_install(root):
    data = project.doctor(root)
    with Store(project.settings(root)) as db:
        team = db.get("team", data["team"])["settings"]
    native.inspect(root, native.files_for(team))
    for name, content in skills().items():
        check(project.local(root, name).read_bytes() == content, "Skill changed. Preview a staged upgrade.")
    return data


def smoke(path):
    source = SQLite(path)
    hit = source.search("a", 0, 1)
    return dict(revision=source.revision, pin=source.pin, querySucceeded=True, matches=hit["total"])


def outside_project(root):
    return outside_git(root) and not any((d/".lts/project.json").exists() for d in root.parents)


def install(root, changes, pages=None, preview=False):
    root = project.project_root(root)
    prefs = validate(DEFAULT | changes)
    check(outside_project(root), "Choose a private parent outside existing projects.")
    if root.exists():
        check(project.local(root, POLICY).is_file(), "Choose a new directory or use the release migration tool.")
        current = policy(root)
        check(all(current[k] == v for k, v in changes.items()), "Settings differ. Use configure explicitly.")
        return dict(created=False, project=str(root), checks=check_install(root), policy=current)
    check(root.parent.is_dir(), "Choose a private parent outside existing projects.")
    default_team = native.research_team()
    result = dict(project=str(root), policy=prefs, created=False, setup="codex", team=default_team["name"],
                  profile="Research", catalogue="import pages" if pages else "authorized Wiki atlas")
    if preview:
        return result
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        stage = Path(tmp)/"project"
        project.initialize(stage, True)
        with Store(project.settings(stage)) as db:
            profile = db.get("profile", "deep-research")["settings"]
            profile["name"] = "Research"
            profile["routes"]["problem.search"] = ["sqlite", "snapshot", "hawktalk"]
            saved = db.save("profile", profile, source="deep-research")
            team = db.save("team", default_team)
            run = db.bind(dict(profileId=saved["id"], teamId=team["id"]), action="select")
            native.install(stage, db.get("team", run["teamId"])["settings"])
        save(stage, prefs)
        interpreter(stage)
        if pages:
            from lts_research.lts.public import listing
            dest = stage/"workspace/discovery.sqlite"
            build(dest, listing(pages))
            result["catalogue"] = smoke(dest)
        else:
            # Exercise the actual SQLite adapter without leaving demo inputs in the workspace.
            from lts_research.lts.catalogue import Catalogue
            path = Path(tmp)/"probe.sqlite"
            build(path, Catalogue("probe", [dict(id="a", decl="a", source="probe", status="test", text="a")]))
            check(smoke(path)["matches"] == 1, "SQLite lookup failed.")
        result.update(created=True, checks=check_install(stage))
        check(not root.exists() and outside_project(root), "Destination changed during installation.")
        stage.rename(root)
    return result
