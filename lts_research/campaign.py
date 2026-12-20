"""An explicitly requested sequence. Never resume uncertain work automatically."""
from contextlib import closing
import sqlite3
from time import time

from . import journey, onboarding, project, runtime
from .config import check, parse
from .ledger import canonical


def status(root):
    path = project.local(root, "vault/campaigns.sqlite")
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='campaigns'").fetchone():
            return None
        row = db.execute("SELECT data FROM campaigns ORDER BY rowid DESC LIMIT 1").fetchone()
        data = parse(row[0]) if row else None
        if data and data["inFlight"]:
            data["remaining"] = None
        return data


def require_owner(root, request=None):
    current = status(root)
    if current and current["status"] != "closed":
        check(request is not None and current["request"] == request and current["inFlight"]
              and current.get("session") is None, "Reconcile the pending campaign before opening a session.")
    else:
        check(request is None, "Missing active campaign.")


def exclusive(operation):
    from functools import wraps
    @wraps(operation)
    def locked(root, *args, **kwargs):
        root = project.project_root(root)
        lock = project.local(root, "vault/campaign-lock.sqlite")
        with closing(sqlite3.connect(lock, timeout=0)) as db:
            db.execute("BEGIN IMMEDIATE")
            return operation(root, *args, **kwargs)
    return locked


@exclusive
def run(root, host, emit, *, request, rounds, tokens=None, seconds, reserve, archive_authorized=False):
    root = project.project_root(root)
    route = journey.route(root)
    check(route["action"] == "research" and not route["target"], "Resolve the exact assignment separately.")
    continuous = rounds is None
    check(isinstance(request, str) and 1 <= len(request) <= 128 and request.strip()
          and (continuous or type(rounds) is int and rounds > 0) and type(seconds) is int and seconds > 0,
          "Require a unique request, count and time limit.")
    saved = onboarding.policy(root)
    if continuous:
        check(host is None and route["periodic"], "Continuous mode requires approved periodic control.")
        seconds = min(seconds, saved["seconds"])
        tokens = onboarding.token_limit(saved["tokens"], tokens)
    check(tokens is not None or (host is None and route["periodic"]), "Hard host controls require a token ceiling.")
    onboarding.validate(saved | dict(tokens=tokens, reserve=reserve))
    floor = max(saved["reserve"], reserve)
    record = dict(request=request, status="running", deadline=time()+seconds, reserve=floor, rounds=rounds,
                  budget=tokens, remaining=tokens, completed=[], inFlight=False)
    owner = dict(request=request, deadline=record["deadline"], continuous=continuous)
    confirmation = project.local(root, ".lts/confirmation.json").read_bytes()
    with closing(sqlite3.connect(project.local(root, "vault/campaigns.sqlite"))) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS campaigns(id TEXT PRIMARY KEY, data BLOB)")
            last = db.execute("SELECT data FROM campaigns ORDER BY rowid DESC LIMIT 1").fetchone()
            check(not last or parse(last[0])["status"] == "closed", "Reconcile the previous campaign.")
            check(db.execute("INSERT OR IGNORE INTO campaigns VALUES(?,?)",
                             (request, canonical(record))).rowcount == 1, "Request already used.")

        def save():
            with db:
                db.execute("UPDATE campaigns SET data=? WHERE id=?", (canonical(record), request))

        skipped = set()

        def observe(event):
            if continuous:
                skipped.update(r["target"] for r in event.get("rejected", []) if r.get("target"))
            if event.get("mode") == "auto" and "session" in event:
                record["session"] = event["session"]
                save()
            if "delivery" in event:
                record["delivery"] = event["delivery"]
                save()
            emit(event)

        reason = "round-limit"
        while continuous or len(record["completed"]) < rounds:
            cap = onboarding.token_limit(saved["tokens"], record["remaining"])
            seconds_left = min(saved["seconds"], int(record["deadline"]-time()))
            if (cap is not None and cap < 10) or seconds_left < 2:
                reason = "budget"
                break
            check(saved == onboarding.policy(root)
                  and confirmation == project.local(root, ".lts/confirmation.json").read_bytes(),
                  "Settings changed between rounds.")
            record.pop("delivery", None)
            record.update(inFlight=True, session=None)
            save()
            limits = dict(tokens=cap, seconds=seconds_left, reserve=floor)
            try:
                code = runtime.dispatch(root, host, observe, limits=limits, campaign=owner,
                                        archive_authorized=archive_authorized,
                                        exclude=skipped | {row["target"] for row in record["completed"]})
            except runtime.controller.ReserveReached:
                if record.get("session"):
                    raise
                record["inFlight"] = False
                reason = "weekly-reserve"
                break
            state = onboarding.last(root)
            check(state and state["closed"] and state["id"] == record["session"], "Reconcile round closure.")
            from .sessions import report
            row = report(state)
            gross = None if row["tokens"] is None else row["tokens"] + row["cached"]
            record["completed"].append(dict(session=row["session"], target=row["target"], gross=gross,
                                            delivery=record.get("delivery")))
            record.update(inFlight=False, remaining=None if gross is None or tokens is None else record["remaining"]-gross)
            save()
            if continuous and not row["target"] and not row.get("leadTurn") and not row.get("tasks"):
                reason = "no-eligible-target"
                break
            if gross is None or (cap is not None and gross > cap) or row["overrun"]:
                record.update(status="resume-required", reason="unknown-or-excess-cost")
                save()
                return record
            if (code or row["closing"] <= floor or not row["target"]
                    or not continuous and record.get("delivery", {}).get("submitted")):
                reason = "stop"
                break
        record.update(reason=reason, status="closed")
        save()
        return record


@exclusive
def acknowledge(root, request):
    """Retire an interrupted campaign after reconciliation. Never restore unknown capacity."""
    onboarding.require_closed(root)
    check(status(root), "No previous campaign.")
    with closing(sqlite3.connect(project.local(root, "vault/campaigns.sqlite"))) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT id,data FROM campaigns ORDER BY rowid DESC LIMIT 1").fetchone()
        check(row and row[0] == request, "Wrong campaign.")
        record = parse(row[1])
        check(record["status"] != "closed", "Already closed.")
        record.update(status="closed", reason="retired-after-reconciliation", remaining=None, inFlight=False)
        db.execute("UPDATE campaigns SET data=? WHERE id=?", (canonical(record), request))
        return record
