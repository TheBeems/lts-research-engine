"""An explicitly requested sequence. Never resume uncertain work automatically."""
from contextlib import closing
import sqlite3
from time import time

from lts_research import journey, onboarding, project
from lts_research.config import check, parse
from lts_research.ledger import canonical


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


def recent_targets(root, now):
    """Keep recent periodic discoveries out of new automatic windows, including recovered sessions."""
    path = project.local(root, "vault/sessions.sqlite")
    if not path.exists() or not path.stat().st_size:
        return set()
    targets = set()
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        for (raw,) in db.execute("SELECT data FROM research_sessions ORDER BY rowid DESC"):
            state = parse(raw)
            if state.get("closed") and state.get("end", now) <= now - 86400:
                break
            if (state.get("periodic") and state.get("closed") and state.get("discovery")
                    and (state.get("target") or state.get("exploration"))):
                if state.get("target"):
                    targets.add(state["target"])
                if state.get("exploration"):
                    targets.add(state["exploration"]["key"])
    return targets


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
    from lts_research.research.rounds import dispatch, ReserveReached
    root = project.project_root(root)
    route = journey.route(root)
    check(route["action"] == "research" and not route["target"], "Resolve the exact assignment separately.")
    continuous = rounds is None
    check(isinstance(request, str) and 1 <= len(request) <= 128 and request.strip()
          and (continuous or type(rounds) is int and rounds > 0) and type(seconds) is int and seconds > 0,
          "Require a unique request, count and time limit.")
    saved = onboarding.policy(root)
    if continuous:
        check(callable(host) and route["periodic"], "Continuous mode requires approved periodic control.")
        from lts_research.guided import effective_policy
        seconds = effective_policy(saved, dict(seconds=seconds), continuous=True)["seconds"]
        tokens = onboarding.token_limit(saved["tokens"], tokens)
    check(tokens is not None or (callable(host) and route["periodic"]), "Hard host controls require a token ceiling.")
    onboarding.validate(saved | dict(tokens=tokens, reserve=reserve))
    floor = max(saved["reserve"], reserve)
    record = dict(request=request, status="running", deadline=time()+seconds, reserve=floor, rounds=rounds,
                  budget=tokens, remaining=tokens, completed=[], inFlight=False)
    owner = dict(request=request, deadline=record["deadline"], continuous=continuous)
    confirmation = project.local(root, ".lts/confirmation.json").read_bytes()
    skipped = recent_targets(root, time()) if continuous else set()
    from lts_research.lts.followup import background
    watch = continuous and route["delivery"] == "autonomous"
    with closing(sqlite3.connect(project.local(root, "vault/campaigns.sqlite"))) as db, background(
            root, record["deadline"], watch) as notify:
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
        notify()
        while continuous or len(record["completed"]) < rounds:
            cap = onboarding.token_limit(saved["tokens"], record["remaining"])
            seconds_left = min(saved["seconds"], int(record["deadline"]-time()))
            if continuous and record["completed"] and seconds_left < min(saved["seconds"], 300):
                reason = "closeout-window"
                break
            if (cap is not None and cap < 10) or seconds_left < 2:
                reason = "budget"
                break
            check(saved == onboarding.policy(root)
                  and confirmation == project.local(root, ".lts/confirmation.json").read_bytes(),
                  "Settings changed between rounds.")
            skipped_before = len(skipped)
            record.pop("delivery", None)
            record.update(inFlight=True, session=None)
            save()
            limits = dict(tokens=cap, seconds=seconds_left, reserve=floor)
            try:
                code = dispatch(root, host, observe, limits=limits, campaign=owner,
                                        archive_authorized=archive_authorized,
                                        exclude=skipped | {row["target"] for row in record["completed"]})
            except ReserveReached:
                if record.get("session"):
                    raise
                record["inFlight"] = False
                reason = "weekly-reserve"
                break
            state = onboarding.last(root)
            check(state and state["closed"] and state["id"] == record["session"], "Reconcile round closure.")
            from lts_research.research.sessions import report
            row = report(state)
            gross = None if row["tokens"] is None else row["tokens"] + row["cached"]
            attempted = row.get("exploration", {}).get("key")
            if attempted:
                skipped.add(attempted)
            record["completed"].append(dict(session=row["session"], target=row["target"] or attempted, gross=gross,
                                            delivery=record.get("delivery")))
            record.update(inFlight=False, remaining=None if gross is None or tokens is None else record["remaining"]-gross)
            save()
            if (record.get("delivery") or {}).get("submitted"):
                notify()
            if continuous and not row["target"] and not row.get("leadTurn") and not row.get("tasks"):
                reason = "no-eligible-target"
                break
            if gross is None or (cap is not None and gross > cap) or row["overrun"]:
                record.update(status="resume-required", reason="unknown-or-excess-cost")
                save()
                return record
            moved_on = continuous and len(skipped) > skipped_before
            if (code or row["closing"] <= floor or not (row["target"] or attempted or moved_on)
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


@exclusive
def recover_discovery(root, request, session, *, apply=False):
    """Retire an expired discovery after the measured selection, before any delivery."""
    from lts_research.research import meter, sessions
    from lts_research.memory.archive_cli import queue
    mode = "?mode=rw" if apply else "?mode=ro"
    ledger = project.local(root, "vault/sessions.sqlite")
    campaigns = project.local(root, "vault/campaigns.sqlite")
    with closing(sqlite3.connect(ledger.as_uri()+mode, uri=True, timeout=0)) as db, db:
        db.execute("ATTACH DATABASE ? AS history", (campaigns.as_uri()+mode,))
        db.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
        now = time()
        def latest(table, key):
            row = db.execute(f"SELECT id,data FROM {table} ORDER BY rowid DESC LIMIT 1").fetchone()
            check(row and key and row[0] == key, "Select the latest campaign and session.")
            return parse(row[1])

        record = latest("history.campaigns", request)
        state = latest("research_sessions", session)
        check(record["request"] == request and record["status"] == "running" and record["inFlight"]
              and record.get("session") == session and "delivery" not in record
              and state["id"] == session and state["periodic"] and not state["closed"]
              and state["discovery"] and state["target"] and not state["tasks"]
              and not state.get("transportLost") and max(record["deadline"], state["deadline"]) < now,
              "Only expired periodic discovery without active work can be retired.")
        current = state["meter"]
        turn = state["discoveryTurn"]
        usage = meter.settle(state, None, turn)
        check(turn and current["seen"] == [turn] and current["status"] == "completed"
              and usage and sessions.cost(usage) == state["discoveryCost"] == current["charged"]
              and not current["overrun"], "Reconcile the host meter manually.")
        delivery = project.local(root, "vault/delivery.sqlite")
        if delivery.exists():
            db.execute("ATTACH DATABASE ? AS transport", (delivery.as_uri()+"?mode=ro",))
            if db.execute("SELECT 1 FROM transport.sqlite_master WHERE name='individual'").fetchone():
                check(not db.execute("SELECT 1 FROM transport.individual WHERE id=?", (session,)).fetchone(),
                      "Reconcile the delivery before closure.")
        result = dict(request=request, session=session, applied=apply, usage=usage, closing=None,
                      remaining=None, archive="local-only" if state.get("archiveBinding") else "unbound")
        if apply:
            state.update(closed=True, end=now, closing=None, leadCost=current["charged"],
                         leadUsage=usage, recovery="expired-discovery")
            if state.get("archiveBinding"):
                state["archiveKey"] = queue(db, state["archiveBinding"], state, None, state["leadCost"])
            record.update(status="closed", reason="expired-discovery", remaining=None, inFlight=False,
                          interrupted=dict(session=session, gross=current["charged"]+usage["cached"]))
            db.execute("UPDATE research_sessions SET data=? WHERE id=?", (canonical(state), session))
            db.execute("UPDATE history.campaigns SET data=? WHERE id=?", (canonical(record), request))
        return result
