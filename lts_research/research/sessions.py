"""Single-writer ledger for Codex-native work. The host owns start, stop and usage evidence."""
from contextlib import closing
from pathlib import Path
import sqlite3
from time import time
from uuid import uuid4

from lts_research.research import meter, reuse, review_context
from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import Usage, canonical, digest
from lts_research.native import files_for, inspect
from lts_research.project import local
from lts_research.lts.target_cli import read_snapshot, require_snapshot
from lts_research.lts.targets import text


def positive(n):
    check(type(n) is int and 0 < n <= 2**53-1, "Expected a positive whole number.")
    return n


def balance(n):
    check(type(n) in (float, int) and 0 <= n <= 100, "Supply the measured weekly percentage.")
    return n


def cost(data):
    if data is None:
        return None
    fields(data, ("input", "cached", "output"))
    counters = Usage(**data).totals()
    return None if counters is None else counters[0]+counters[2]


def current(db, root, run):
    team = db.get("team", run["teamId"])
    check(team["digest"] == run["teamDigest"], "Team changed.")
    inspect(root, files_for(team["settings"]))
    return run


def pin_target(run, request):
    require_snapshot(run["permissions"])
    graph, pin = read_snapshot(Path(text(request["snapshot"])))
    key = text(request["target"])
    from lts_research.lts.screen import evaluate
    evidence = parse(Path(text(request["inventory"])).read_bytes())
    result = evaluate(graph, key, pin, evidence, strategy=run["searchStrategy"])
    check(result["eligible"], "Target screening failed. Run screen for details.")
    return dict(screen=result["evidence"], target=key, revision=graph.revision, snapshot=pin, pin=graph.rows[key]["pin"])


def opening(run, request, now, discover=False, *, periodic=False, private_trial=False):
    required = ("host", "seconds", "tokens", "leadTokens", "balance", "reserve", "limit", "authorized")
    fields(request, required if discover else required + ("snapshot", "target", "inventory"))
    check(request["authorized"] is True, "Research authorization required.")
    host = request["host"]
    fields(host, ("models", "limit", "thread", "model", "effort", "isolated", "cancellation",
                  "extraCreditsDisabled"), ("counterBaseline",))
    credit_ok = host["extraCreditsDisabled"] is (None if periodic else True)
    check(host["isolated"] is True and credit_ok
          and host["cancellation"] is True, "Unconfirmed isolation, cancellation or spending limits.")
    workers = run["team"]["workers"]
    check(isinstance(host["models"], dict), "Missing active host capabilities.")
    eligible = []
    for role, worker in workers.items():
        efforts = host["models"].get(worker["model"], [])
        if (worker["status"] == "eligible" and isinstance(efforts, list)
                and worker["reasoningEffort"] in efforts
                and (role in ("lead", "ci_reader") or worker["moduleRole"])):
            eligible.append(role)
    lead = workers["lead"]
    check("lead" in eligible and host["model"] == lead["model"]
          and host["effort"] == lead["reasoningEffort"], "Effective lead settings unavailable or mismatched.")
    seconds, budget = positive(request["seconds"]), request["tokens"]
    check(seconds <= 3600, "Round exceeds one hour.")
    if private_trial:
        check(not periodic and seconds <= 900 and budget is None and request["balance"] is None,
              "Private trial must be time-bounded without a weekly measurement.")
    if budget is None:
        check((periodic or private_trial) and request["leadTokens"] is None,
              "Only periodic rounds or private trials can omit the token ceiling.")
    elif periodic:
        positive(budget)
        check(request["leadTokens"] is None, "Periodic work uses the shared round budget.")
    else:
        check(positive(request["leadTokens"]) <= positive(budget)*7//10, "Invalid lead budget.")
    if not private_trial:
        check(balance(request["balance"]) > balance(request["reserve"]), "Reserve reached.")
    target = (dict(target=None, revision=None, snapshot=None, pin=None)
              if discover else pin_target(run, request))
    return dict(id=uuid4().hex, digest=run["digest"], team=run["teamId"], profile=run["profileId"],
                mode=run["researchMode"], strategy=run["searchStrategy"], eligible=eligible,
                limit=min(positive(host["limit"]), positive(request["limit"]), run["team"]["effectiveLimit"]),
                leadBaseline=meter.values(meter.counters(host["counterBaseline"])) if "counterBaseline" in host else None,
                leadReasoning=host.get("counterBaseline", {"reasoningOutputTokens": 0}).get("reasoningOutputTokens"),
                lead=text(host["thread"]), model=lead["model"], effort=lead["reasoningEffort"],
                **target, **({"privateTrial": True} if private_trial else {}), discovery=discover, periodic=periodic,
                start=now, deadline=now+seconds, tokens=budget, leadTokens=request["leadTokens"], sharedBudget=periodic,
                reserve=request["reserve"], opening=request["balance"], tasks={}, closed=False)


def select_target(state, run, req):
    fields(req, ("session", "snapshot", "target", "inventory", "balance", "finalTurn"))
    check(state.get("discovery") and state["target"] is None, "Target already selected.")
    measured = meter.settle(state, None, req["finalTurn"])
    check(measured is not None and state["meter"]["status"] == "completed",
          "Complete and drain discovery before selection.")
    check(state["leadTokens"] is None or cost(measured) < state["leadTokens"], "Lead allowance exhausted.")
    state.update(**pin_target(run, req), discoveryTurn=req["finalTurn"], discoveryCost=cost(measured))


def work_deadline(state):
    duration = state["deadline"] - state["start"]
    reserve = duration * .1
    if state.get("periodic"):
        # Allow time for final metering and archive receipts even in the last short round.
        reserve = max(reserve, min(90, duration * .25))
    return state["deadline"] - reserve


def worker_slot(role, eligible, slots, workers):
    """A host may narrow the roster. The lead always occupies a separate slot."""
    check(role != "lead" and role in eligible, "Worker unavailable or missing role grant.")
    check(len(workers) < slots and all(w["role"] != role for w in workers), "No free slot.")


def reserve(state, run, req, now, ledger, root):
    exploring = state["target"] is None and state.get("exploration")
    check(state["target"] is not None or (exploring and req.get("role") in exploring["roles"]),
          "Select a target first.")
    fields(req, ("session", "role", "question", "tokens", "seconds", "balance", "snapshot"),
           ("after", "blocker", "exceptional", "candidate", "reviewLayout"))
    role = text(req["role"])
    worker = run["team"]["workers"].get(role, {})
    tasks = state["tasks"]
    question = text(req["question"])
    check(len(question) <= 1500, "Use a bounded question.")
    if role == "strategist":
        check((req.get("exceptional") is True and worker.get("allowOpeningPlan") and state["mode"] == "persistent")
              or (req.get("blocker") and text(req["blocker"])), "Strategist needs a blocker.")
    after = req.get("after", [])
    check(isinstance(after, list) and all(isinstance(t, str) and t in tasks and tasks[t]["status"] == "ok" for t in after),
          "Unresolved dependency.")
    check(not any(t["status"] == "reserved" or t.get("overrun") or
                  (t["status"] != "running" and t.get("cost") is None) for t in tasks.values()),
          "Reconcile previous dispatch or usage first.")
    active = [t for t in tasks.values() if t["status"] == "running"]
    worker_slot(role, state["eligible"], state["limit"]-1, active)
    check(all(now < t["deadline"] for t in active), "Cancel expired work first.")
    qid = digest(" ".join(question.casefold().split()).encode())
    check(not any(t["question"] == qid and t["status"] in ("ok", "running") for t in tasks.values()),
          "Duplicate investigation.")
    review = role == "proof_reviewer"
    candidate_sha = None
    if "candidate" in req or (review and state["mode"] == "quick"):
        from lts_research.lts.preflight import candidate
        check(review, "Only independent review accepts a candidate.")
        candidate_sha = candidate(root, state, req.get("candidate"))
        check(not any(t.get("candidateDigest") == candidate_sha and t["status"] == "ok"
                      for t in tasks.values()), "Reuse the completed review of this digest.")
    startup = reuse.startup(ledger, role, worker)
    shared = state.get("sharedBudget", False)
    if shared:
        check(req["tokens"] is None, "Periodic assignments share the round budget.")
        reserved = None
    else:
        reserved = positive(req["tokens"]) + startup
    if not shared and state["tokens"] is not None:
        pool = state["tokens"]*(2 if review else 7)//10
        used = 0 if review else state["leadTokens"]
        used += sum(t.get("cost") if t.get("cost") is not None else t["reserved"]
                    for t in tasks.values() if (t["role"] == "proof_reviewer") == review)
        check(used+reserved <= pool, "Protect review and closeout tokens.")
    if shared:
        deadline = work_deadline(state)
        check(req["seconds"] is None and now < deadline, "Use the periodic work window.")
    else:
        deadline = now+positive(req["seconds"])
        check(deadline <= state["start"]+(state["deadline"]-state["start"])*(.9 if review else .7),
              "Protect review and closeout time.")
    if exploring:
        check(not review and req["snapshot"] is None, "Private hints cannot authorize review.")
        row = dict(id=exploring["key"], revision=None, pin=None, statement="Unverified research hint",
                   definitions=None, source="desk")
    else:
        graph, _ = read_snapshot(Path(text(req["snapshot"])), state["snapshot"])
        row = graph.open(state["target"])
    key = uuid4().hex
    tasks[key] = dict(role=role, question=qid, status="reserved", reserved=reserved, after=after,
                      startupTokens=startup, workTokens=req["tokens"],
                      deadline=deadline, model=worker["model"], effort=worker["reasoningEffort"])
    # Reviewer input never contains the caller's question, proposal, Vault or transcript.
    if candidate_sha:
        tasks[key]["candidateDigest"] = candidate_sha
    brief = dict(task=key, session=state["id"], target=row["id"], revision=row["revision"], pin=row["pin"],
                 statement=row["statement"], definitions=row["definitions"], source=row["source"],
                 question=review_context.QUESTION if review else question,
                 tokens=req["tokens"], deadline=deadline, evidenceOnly=True)
    handoff = dict(message=canonical(brief).decode())
    if "reviewLayout" in req:
        check(review and candidate_sha and req["reviewLayout"] == review_context.LAYOUT,
              "Use a pinned reviewer and a supported layout.")
        handoff = review_context.packet(brief, row["declaration"])
        tasks[key]["contextDigest"] = handoff["contextDigest"]
    return dict(startupTokens=startup, reserved=reserved, agent_type="lts_"+role, fork_turns="none", **handoff,
                task=key, deadline=deadline, expectedModel=worker["model"],
                expectedEffort=worker["reasoningEffort"], dispatched=False)


def recover(state, req, now):
    """Record a drained transport loss, never synthesize turn completion or final cost."""
    fields(req, ("session", "thread", "finalTurn", "terminated", "drained"), ("task",))
    check(req["terminated"] is True and req["drained"] is True,
          "Confirm actual termination and drain all available notifications.")
    if "task" in req:
        owner = state["tasks"].get(text(req["task"]))
        check(owner and owner["status"] == "running" and owner["thread"] == req["thread"],
              "Expected an active assignment on this thread.")
    else:
        check(state["lead"] == req["thread"] and
              not any(t["status"] in ("running", "reserved") for t in state["tasks"].values()),
              "Stop specialists before recovering the lead.")
        owner = state
    current = owner.get("meter")
    check(current and current["turn"] == req["finalTurn"] and current["status"] == "open"
          and not owner.get("transportLost"), "No matching unterminated turn.")
    owner["transportLost"] = True
    if owner is not state:
        owner.update(status="cancelled", finished=now, cost=None, usage=None, overrun=current["overrun"])


def coverage(state):
    """Count each thread once, preferring final usage over a partial event stream."""
    seen, losses, pending = [], 0, 0
    for owner in [state, *state["tasks"].values()]:
        lead = owner is state
        current = owner.get("meter", {})
        cost = owner.get("leadCost" if lead else "cost")
        if owner.get("transportLost"):
            losses += 1
        if cost is not None:
            usage = owner["leadUsage" if lead else "usage"]
            seen.append((cost, usage["cached"]))
        else:
            pending += 1
            if current.get("measured") or len(current.get("seen", [])) > 1:
                seen.append((current["charged"], current["cached"]))
    return dict(netLowerBound=sum(a for a, _ in seen) if seen else None,
                cachedLowerBound=sum(b for _, b in seen) if seen else None,
                missingFinal=pending, transportLosses=losses)


def update(state, run, action, req, now):
    if action == "recover":
        return recover(state, req, now)
    tasks = state["tasks"]
    if action == "close":
        fields(req, ("session", "usage", "balance"), ("finalTurn", "archive", "lesson"))
        if "lesson" in req:
            check(state.get("exploration") and req["lesson"] in ("incomplete", "unverified", "reviewed", "pending"),
                  "Invalid research observation.")
            state["lesson"] = req["lesson"]
        check(not any(t["status"] in ("running", "reserved") for t in tasks.values()), "Stop open threads.")
        if state.get("transportLost"):
            check(req["usage"] is None and req.get("finalTurn") == state["meter"]["turn"],
                  "Keep lost lead usage unknown and identify the interrupted turn.")
        else:
            req = dict(req, usage=meter.settle(state, req["usage"], req.get("finalTurn")))
        closing = req["balance"]
        if state.get("privateTrial"):
            check(closing is None, "Private trial closing allowance must remain unobserved.")
        else:
            closing = balance(closing)
        state.update(closed=True, end=now, closing=closing, leadCost=cost(req["usage"]),
                     leadUsage=req["usage"])
        return
    check(action in ("started", "finish", "reconcile", "unused"), "Unknown transition.")
    task = tasks.get(text(req.get("task")))
    check(task is not None, "Unknown task.")
    if action == "unused":
        fields(req, ("session", "task", "thread", "terminated", "drained", "neverDispatched"))
        check(task["status"] in ("reserved", "running") and req["thread"] == task.get("thread")
              and "meter" not in task and not task.get("transportLost"),
              "Only an unused reservation with matching thread evidence can be released.")
        check(all(req[key] is True for key in ("terminated", "drained", "neverDispatched")),
              "Confirm termination, drain and absence of any turn request.")
        task.update(status="cancelled", finished=now, cost=0, overrun=False,
                    usage=dict(input=0, cached=0, output=0), neverDispatched=True)
        return
    if action == "reconcile":
        if task.get("transportLost"):
            fields(req, ("session", "task", "usage", "thread", "finalTurn"))
            check(req["thread"] == task["thread"] and req["finalTurn"] == task["meter"]["turn"],
                  "Delayed counters belong to another turn.")
        else:
            fields(req, ("session", "task", "usage"))
        value = cost(req["usage"])
        check(task["status"] not in ("running", "reserved") and task["cost"] is None and value is not None,
              "Reconcile a terminated task with complete counters once.")
        if "meter" in task:
            measured = task["meter"]
            if task.get("transportLost"):
                last = Usage(**measured["total"]).delta(Usage(**measured["base"]))
                check(all(req["usage"][key] >= getattr(last, key) for key in ("input", "output", "cached"))
                      and req["usage"]["input"]-req["usage"]["cached"] >= last.input-last.cached,
                      "Delayed counters cannot erase observed components.")
            check(value >= measured["charged"] and req["usage"]["cached"] >= measured["cached"],
                  "Reconciliation cannot erase observed usage.")
        original = task["usage"] or {}
        check(all(n is None or req["usage"][key] == n for key, n in original.items()),
              "Existing usage counters changed.")
        task.update(cost=value, usage=req["usage"])
        task["overrun"] = exceeded(state, task, value)
        if task["overrun"] and task["status"] == "ok":
            task["status"] = "quarantined"
        return
    if action == "started":
        fields(req, ("session", "task", "thread", "model", "effort", "balance", "isolated"))
        check(all(t["status"] != "running" or now < t["deadline"] for t in tasks.values())
              and not any(t.get("overrun") or (t["status"] not in ("running", "reserved")
                          and t.get("cost") is None) for t in tasks.values()), "Reconcile open work.")
        check(task["status"] == "reserved" and now < task["deadline"], "Not an active reservation.")
        thread = text(req["thread"])
        check(thread != state["lead"] and not any(t.get("thread") == thread for t in tasks.values()),
              "Use a fresh specialist thread.")
        check(task["model"] == req["model"] and task["effort"] == req["effort"]
              and req["isolated"] is True, "Host mismatch. Cancel and reconcile this reservation.")
        task.update(status="running", thread=thread, started=now)
        return
    fields(req, ("session", "task", "status", "usage", "terminated"), ("result", "finalTurn"))
    check(task["status"] in ("reserved", "running") and req["terminated"] is True,
          "Record termination once after the thread stops.")
    status = req["status"]
    check(status in ("cancelled", "failed", "ok"), "Invalid task outcome.")
    req = dict(req, usage=meter.settle(task, req["usage"], req.get("finalTurn")))
    if status == "ok" and "meter" in task:
        check(task["meter"]["status"] == "completed" and req["usage"] is not None
              and task.get("lastRevision") != task["meter"]["turn"],
              "Incomplete or interrupted host result.")
    charge = cost(req["usage"])
    task.update(cost=charge, usage=req["usage"])
    overrun = exceeded(state, task, charge)
    if status == "ok":
        check(task["status"] == "running", "Missing host start confirmation.")
        task["resultDigest"] = digest(text(req.get("result")).encode())
        if now >= task["deadline"] or run is None or run["digest"] != state["digest"] or overrun or task.get("unapprovedRevision"):
            status = "quarantined"
    task.update(status=status, finished=now, overrun=overrun)


def exceeded(state, task, charge):
    if state.get("sharedBudget"):
        return state["tokens"] is not None and meter.remaining(state) < 0
    return charge is not None and charge > task["reserved"]


def report(state):
    tasks = {k: dict(t, meter={f: v for f, v in t["meter"].items()
                              if f not in ("records", "turnBase", "startedMs", "reasoningBase", "reasoning")})
             if "meter" in t else t for k, t in state["tasks"].items()}
    totals = [state.get("leadCost"), *(t.get("cost") for t in tasks.values())]
    known = sum(v for v in totals if v is not None)
    usage = [state.get("leadUsage"), *(t.get("usage") for t in tasks.values())]
    cached = sum(u["cached"] for u in usage) if None not in totals else None
    holds = dict(lead=state["leadTokens"] if state.get("leadCost") is None else 0,
                 reserved=0, running=0, missingUsage=0)
    for task in tasks.values():
        if task.get("cost") is None:
            status = task["status"]
            reason = status if status in ("reserved", "running") else "missingUsage"
            holds[reason] = None if task["reserved"] is None else holds[reason] + task["reserved"]
    held = sum(holds.values()) if None not in holds.values() else None
    if state.get("sharedBudget"):
        exceeded_limit = state["tokens"] is not None and meter.remaining(state) < 0
    else:
        exceeded_limit = state["tokens"] is not None and (
            known > state["tokens"] or (state.get("leadCost") or 0) > state["leadTokens"])
    meters = [owner["meter"] for owner in [state, *tasks.values()] if "meter" in owner]
    lead = state.get("leadCost") if state["closed"] else state.get("meter", {}).get("charged")
    discovery = state.get("discoveryCost") if state["target"] else lead
    coordination = None if lead is None or discovery is None else lead - discovery
    return dict(coverage=coverage(state), periodic=state.get("periodic", False), heldByReason=holds,
                leadTransportLost=bool(state.get("transportLost")),
                leadTurn=state.get("meter", {}).get("turn"),
                **({"exploration": state["exploration"], "lesson": state.get("lesson")}
                   if state.get("exploration") else {}),
                screen=state.get("screen"), discoveryTokens=discovery, coordinationTokens=coordination,
                metered=sum(m["charged"] for m in meters), meteredCached=sum(m["cached"] for m in meters),
                session=state["id"], target=state["target"], revision=state["revision"],
                profile=state["profile"], team=state["team"], mode=state["mode"], strategy=state["strategy"],
                snapshot=state["snapshot"], pin=state["pin"], digest=state["digest"],
                start=state["start"], end=state.get("end"), opening=state["opening"],
                closing=state.get("closing"), reserve=None if state.get("privateTrial") else state["reserve"],
                **({"budgetControl": "private-time-only"} if state.get("privateTrial") else {}),
                budget=state["tokens"],
                limit=state["limit"], deadline=state["deadline"], closed=state["closed"],
                eligible=state["eligible"], tasks=tasks, usageSource="codex-events-and-host" if meters else "host-reported",
                known=known, cached=cached, tokens=known if None not in totals else None, held=held,
                overrun=exceeded_limit or any(m["overrun"] for m in meters) or any(t.get("overrun") for t in tasks.values()),
                independentReview="pending", official=None,
                **({"archiveAutoMerge": True} if state.get("archiveKey") and
                   state["archiveBinding"].get("autoMerge") else {}),
                **({"archiveKey": state["archiveKey"], "archiveAutoPR": state["archiveBinding"]["autoPR"]}
                   if state.get("archiveKey") else {}))


def transition(db, root, action, req, clock=time, *, campaign_request=None, periodic=False, private_trial=False):
    """Keep remote work outside the metering transaction, including during outages."""
    from lts_research.memory import shared
    result = _transition(db, root, action, req, clock, campaign_request=campaign_request, periodic=periodic,
                         private_trial=private_trial)
    if action not in ("start", "discover", "select", "close"):
        return result
    try:
        permissions = db.bind({})["permissions"]
        if action != "close":
            prior = shared.brief(root, permissions, result["target"], refresh=action != "select")
            if prior is not None:
                result["shared"] = prior
        elif "archiveKey" in result:
            cfg = shared.config(root)
            if result.get("archiveAutoMerge"):
                check(cfg and cfg.get("autoMerge"), "Private archive merge permission changed.")
            if cfg and cfg["autoPR"] and result["archiveAutoPR"]:
                from lts_research.memory.archive_cli import pending
                merge = bool(cfg.get("autoMerge") and result.get("archiveAutoMerge"))
                receipt = pending(root, cfg, shared.remote(cfg, permissions), result["archiveKey"], merge=merge)
                if merge:
                    result["archiveReceipt"] = receipt
    except shared.SAFE as exc:
        if action != "close":
            result["shared"] = dict(status="unavailable")
        elif result.get("archiveAutoMerge"):
            reason = str(exc) if isinstance(exc, ConfigError) else "Private archive verification unavailable."
            result["archiveAttention"] = dict(reason=reason, key=result["archiveKey"],
                                              action="Inspect archive pending before archive flush KEY --merge.")
    return result


def _transition(db, root, action, req, clock, *, campaign_request=None, periodic=False, private_trial=False):
    """Serialize reservations across lead restarts. A lost response cannot create another worker."""
    check(isinstance(req, dict), "Invalid session request.")
    with db.db:
        db.db.execute("BEGIN IMMEDIATE")
        selection = db.bound({})
        check(selection["permissions"]["storage"] == "vault", "Persistent sessions require writable storage.")
        with closing(sqlite3.connect(local(root, "vault/sessions.sqlite"))) as ledger, ledger:
            ledger.execute("BEGIN IMMEDIATE")
            ledger.execute("CREATE TABLE IF NOT EXISTS research_sessions(id TEXT PRIMARY KEY, data BLOB)")
            if action in ("reserve", "finish"):
                ledger.execute("CREATE TABLE IF NOT EXISTS starts(role TEXT,model TEXT,effort TEXT,cost INTEGER)")
                ledger.execute("CREATE INDEX IF NOT EXISTS by_worker ON starts(role,model,effort)")
            row = ledger.execute("SELECT data FROM research_sessions ORDER BY rowid DESC LIMIT 1").fetchone()
            state = parse(row[0]) if row else None
            now = clock()
            if action == "turns":
                from lts_research.research.telemetry import session
                return session(state) if state else {"session": None}
            if action == "status":
                result = report(state) if state else {"session": None}
                if result.get("archiveAutoMerge"):
                    row = ledger.execute("SELECT receipt FROM archive_queue WHERE id=?", (result["archiveKey"],)).fetchone()
                    if row and row[0]:
                        result["archiveReceipt"] = parse(row[0])
                return result
            run = None
            if action in ("start", "discover", "explore", "select", "reserve", "revise", "started") or req.get("status") == "ok":
                run = current(db, root, selection)
            dispatch = None
            if action in ("start", "discover"):
                from lts_research.research.campaign import require_owner
                from lts_research.research.dot_mode import active as dot_active
                check(not dot_active(root), "Close or reconcile the open Dot trial first.")
                require_owner(root, campaign_request)
                check(state is None or state["closed"], "Close the previous session.")
                if periodic:
                    from lts_research.journey import receipt
                    from lts_research.preferences import approval
                    check(approval(root, run, receipt(root))[1], "Periodic budget checks are not approved.")
                if private_trial:
                    from lts_research.journey import receipt
                    from lts_research.onboarding import policy
                    from lts_research.memory.shared import config
                    check(action == "discover" and campaign_request is None and receipt(root)
                          and not policy(root)["publicSubmission"] and not config(root),
                          "Private trial requires an isolated local research project.")
                state = opening(run, req, now, action == "discover", periodic=periodic, private_trial=private_trial)
                from lts_research.onboarding import POLICY, policy
                if local(root, POLICY).exists():
                    limits = policy(root)
                    cap = limits["tokens"]
                    within_cap = (periodic or private_trial) if cap is None else state["tokens"] is not None and state["tokens"] <= cap
                    check(within_cap and state["reserve"] >= limits["reserve"] and req["seconds"] <= limits["seconds"],
                          "Session exceeds the saved limits. Check configure and ready.")
                from lts_research.memory.shared import config
                binding = config(root)
                if binding:
                    state["archiveBinding"] = binding
                ledger.execute("INSERT INTO research_sessions VALUES(?,?)", (state["id"], canonical(state)))
            else:
                check(state and not state["closed"] and state["id"] == req.get("session"), "No matching session.")
                check(not state.get("transportLost") or action in ("close", "reconcile"),
                      "Recovered lead cannot start further work.")
                if action in ("explore", "select", "reserve", "revise", "started"):
                    meter.guard(state)
                    check(run["digest"] == state["digest"], "Selection changed. Cancel open work.")
                    allowance_ok = (req["balance"] is None if state.get("privateTrial")
                                    else balance(req["balance"]) > state["reserve"])
                    check(state["start"] <= now < state["deadline"] and allowance_ok,
                          "Time or allowance exhausted.")
                if action == "meter":
                    fields(req, ("session", "event"))
                    dispatch = meter.ingest(state, req["event"])
                elif action == "confirm":
                    from lts_research.research.telemetry import confirm
                    dispatch = confirm(state, req)
                elif action == "revise":
                    dispatch = reuse.revise(state, req, now, root)
                elif action == "explore":
                    from lts_research.research.exploration import plan
                    from lts_research.research.work_queue import public_id
                    from lts_research.lts.statements import node, requested
                    fields(req, ("session", "choice", "balance"))
                    choice = req["choice"]
                    key = choice["key"]
                    if requested(key):
                        node(key)
                    else:
                        public_id(key)
                    check(state["periodic"] and state["discovery"] and not state["target"]
                          and not state.get("exploration") and state.get("meter", {}).get("status") == "completed"
                          and choice == plan(canonical(choice), [dict(key=key)], run["permissions"]["roles"]["lead"]["skills"]),
                          "Only a measured periodic lead can start private exploration.")
                    state["exploration"] = choice
                elif action == "select":
                    select_target(state, run, req)
                elif action == "reserve":
                    dispatch = reserve(state, run, req, now, ledger, root)
                else:
                    update(state, run, action, req, now)
                    if action == "close" and state.get("archiveBinding"):
                        from lts_research.memory.archive_cli import queue
                        state["archiveKey"] = queue(ledger, state["archiveBinding"], state,
                                                    req.get("archive"), report(state)["tokens"], root=root)
                    elif action == "close":
                        check("archive" not in req, "No private archive bound at session start.")
                    if action == "finish":
                        task = state["tasks"][req["task"]]
                        if "firstTurnCost" in task:
                            ledger.execute("INSERT INTO starts VALUES(?,?,?,?)", (
                                task["role"], task["model"], task["effort"], task["firstTurnCost"]))
                ledger.execute("UPDATE research_sessions SET data=? WHERE id=?", (canonical(state), state["id"]))
            return dispatch or report(state)
