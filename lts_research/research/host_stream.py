"""Read metered host events and resume an existing session."""
from time import time
from lts_research.research import meter, sessions
from lts_research import onboarding
from lts_research.config import check, parse
from lts_research.research.assignment import choose, brief


def authorized(req, data, now):
    check(req["authorized"] is True and req["meterConnected"] is True,
          "Require a research assignment and a scoped, interruptible host event feed.")
    check(req["protocolChecked"] is True, "Check the current protocol and Wiki guide.")
    check(not data["privateAutoPR"] or req.get("archiveAuthorized") is True,
          "Automatic private archive PR needs explicit authority.")
    check(req.get("freshThread") is True or "counterBaseline" in req["host"] or req.get("resume"),
          "Bind a fresh lead or include its exact previous counters.")
    p = data["policy"]
    budget = min(p["tokens"], sessions.positive(req.get("tokens", p["tokens"])))
    seconds = min(p["seconds"], sessions.positive(req.get("seconds", p["seconds"])))
    reserve = max(p["reserve"], sessions.balance(req.get("reserve", p["reserve"])))
    limit = min(data["limit"], sessions.positive(req.get("limit", data["limit"])))
    check(0 <= now-req["measuredAt"] <= 120, "Obtain a fresh weekly balance.")
    return dict(authorized=True, host=req["host"], tokens=budget, seconds=seconds, limit=limit,
                reserve=reserve, balance=req["balance"], leadTokens=req.get("leadTokens", budget//2))


def serve(root, db, data, stream, emit):
    """A trusted controller supplies measurements and primary evidence. No model-written event files."""
    first = stream.readline()
    check(first, "Connect the host before the first turn.")
    hello = parse(first)
    now = time()
    req = authorized(hello, data, now)
    run = db.bind({})
    check(data["policy"]["tokens"] and req["tokens"] <= data["policy"]["tokens"], "Check project budget.")
    pending = onboarding.handoff(root)
    check(not pending["stop"] and not pending["uncertain"] and not pending["campaign"]
          and all(row["host"] == "managed" for row in pending["openSessions"]),
          "Reconcile the active assignment before using the metered host.")
    active = onboarding.last(root)
    assigned = data["target"]
    if "resume" in hello:
        check(active and not active["closed"] and hello["resume"] == active["id"],
              "No matching open session. A resume request cannot start a new round.")
    if active and not active["closed"]:
        effective = sessions.opening(run, req, now, True)
        check(not active.get("periodic") and hello.get("resume") == active["id"] and active["lead"] == req["host"]["thread"]
              and active["digest"] == run["digest"] and active["deadline"] > now
              and active["model"] == req["host"]["model"] and active["effort"] == req["host"]["effort"]
              and active["tokens"] <= req["tokens"] and active["limit"] <= effective["limit"]
              and active["deadline"] <= effective["deadline"] and active["leadTokens"] <= req["leadTokens"]
              and active["reserve"] >= req["reserve"] and req["balance"] > active["reserve"]
              and (assigned in (None, active["target"]) or
                   active["target"] and assigned == ".".join(active["target"].split("/")[1:]))
              and not active.get("transportLost"),
              "Reconcile the current session, host and target. Do not start a replacement.")
        meter.guard(active)
        state = sessions.report(active)
        emit(dict(resumed=True, state=state))
    elif assigned:
        check("evidence" in hello, "Resolve the exact assignment and provide its current evidence.")
        sessions.opening(run, req, now, True)
        decision, result = choose(root, run, assigned, hello["evidence"])
        if not decision:
            emit(dict(result, usage=None))
            return 2
        state = sessions.transition(db, root, "start", req | decision)
        emit(dict(state=state, research=brief(root, run, decision, result)))
    else:
        state = sessions.transition(db, root, "discover", req)
        emit(dict(state=state, action="Meter discovery. Supply the full pinned pool and screened inventories."))
    sid = state["session"]
    for raw in stream:
        packet = parse(raw)
        if "method" in packet:
            if meter.notification(packet) is None:
                continue
            receipt = sessions.transition(db, root, "meter", dict(session=sid, event=packet))
            if time() >= state["deadline"]:
                receipt["stop"] = True
            emit(receipt)
            continue
        check(packet["session"] == sid and packet.get("drained") is True, "Confirm the drained session.")
        if packet["action"] == "close":
            close = dict(session=sid, balance=packet["balance"], finalTurn=packet.get("finalTurn"), usage=None)
            if "archive" in packet:
                close["archive"] = packet["archive"]
            emit(sessions.transition(db, root, "close", close))
            return 0
        check(packet["action"] == "select" and state["target"] is None, "Unexpected host operation.")
        current = onboarding.last(root)
        check(current["id"] == sid and not current["closed"] and current["digest"] == db.bind({})["digest"]
              and time() < current["deadline"] and 0 <= time()-packet["measuredAt"] <= 120
              and sessions.balance(packet["balance"]) > current["reserve"], "Refresh budget and session status.")
        meter.guard(current)
        check(meter.settle(current, None, packet["finalTurn"]) is not None
              and current["meter"]["status"] == "completed", "Drain discovery before screening.")
        decision, result = choose(root, run, None, packet["evidence"])
        if not decision:
            emit(result)
            continue
        state = sessions.transition(db, root, "select", decision | dict(session=sid, balance=packet["balance"],
                                                                       finalTurn=packet["finalTurn"]))
        emit(dict(state=state, research=brief(root, run, decision, result)))
    emit(dict(session=sid, status="interrupted", action="Reconcile the open session. Preserve unknown costs."))
    return 2
