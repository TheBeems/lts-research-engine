"""Execute a bounded plan against a deterministic simulated clock, without dispatch."""
from lts_research.config import check
from lts_research.ledger import Ledger, digest
from lts_research.research.planning import plan


def simulate(graph, run, key, tokens, seconds, *, cancel=None, lost=None, serial=False):
    work = plan(graph, run, key, tokens, seconds)
    team = run["team"]
    workers = team["workers"]
    reserve = work["reserve"]
    ledger = Ledger(tokens - reserve["closeout"][0], team["effectiveLimit"])
    waves = work["waves"]
    if serial:
        waves = [[task] for wave in waves for task in wave]
    reviewer = workers.get("proof_reviewer", {})
    if reviewer.get("status") == "eligible" and reviewer.get("moduleRole") == "reviewer":
        waves.append([dict(id="review", worker="proof_reviewer", after=["result"],
                           seconds=reserve["review"][1], tokens=reserve["review"][0])])
    names = {t["id"] for wave in waves for t in wave if t["worker"] != "local"}
    check(all(k is None or k in names for k in (cancel, lost)), "Unknown simulated worker task.")
    elapsed = 0
    first = None
    status, finished, waits = {}, {}, {}
    actions = []
    peak = 1

    def emit(task, kind, /, **data):
        ledger.accept(dict(v=1, session=run["digest"], agent=task["worker"], request=task["id"],
                           kind=kind, data=data))

    for wave in waves:
        active = []
        duration = 0
        for task in wave:
            name, role = task["id"], task["worker"]
            if any(status[parent] != "ok" for parent in task["after"]):
                status[name] = "invalidated"
                continue
            waits[name] = elapsed - max((finished[p] for p in task["after"]), default=0)
            delay = task["seconds"]
            duration = max(duration, delay)
            finished[name] = elapsed + delay
            if role == "local":
                status[name] = "ok"
                continue
            spec = workers[role]
            model, effort = spec["model"], spec["reasoningEffort"]
            emit(task, "request", target=key, revision=graph.revision, role=role, task=name,
                 parent=None, requested_model=model, effective_model=model,
                 requested_effort=effort, effective_effort=effort, attempt=1,
                 reserved=task["tokens"], queue_ms=waits[name]*1000, handoff_tokens=0)
            active.append(task)
            actions.append(dict(task=name, role=role, start=elapsed, end=finished[name]))
        peak = max(peak, 1 + sum(t["worker"] != "lead" for t in active))
        check(peak <= team["effectiveLimit"], "Host capacity exceeded.")
        for task in active:
            name = task["id"]
            uncertain = name == lost
            stopped = name == cancel or uncertain
            status[name] = "unreconciled" if uncertain else "cancelled" if stopped else "ok"
            observation = dict(target=key, revision=graph.revision, source="simulation",
                               content=name, checksum=digest(name.encode()))
            if not stopped:
                emit(task, "observation", **observation)
                if name in ("gap", "prior"):
                    first = min(first or finished[name], finished[name])
            emit(task, "finish", status="cancelled" if stopped else "ok",
                 latency_ms=task["seconds"]*1000)
            if stopped:
                emit(task, "observation", **observation)
            if not uncertain:
                emit(task, "usage", input=task["tokens"]//2, cached=0, output=task["tokens"]//4)
        elapsed += duration
    check(elapsed <= work["seconds"] - reserve["closeout"][1], "Time reserve exceeded.")
    return dict(simulated=True, actions=actions, status=status, elapsed=elapsed,
                queueSeconds=waits, firstUseful=first, peakAgents=peak, active=len(ledger.active),
                ledger=ledger.summary(), independentReview="pending", official=None)
