"""Private, content-free turn measurements from cumulative host counters."""
from math import isfinite

from lts_research.config import WORKERS, check, fields, parse
from lts_research.ledger import Usage, count, digest
from lts_research.lts.targets import text


def delta(before, after, prior_reasoning, reasoning):
    u = Usage(**after).delta(Usage(**before))
    extra = None
    if reasoning is not None:
        check(count(reasoning) <= after["output"], "Invalid cumulative reasoning count.")
        if prior_reasoning is not None:
            extra = count(reasoning - prior_reasoning)
            check(extra <= u.output, "Invalid reasoning increment.")
    return dict(input=u.input, cached=u.cached, output=u.output, reasoning=extra,
                net=u.input - u.cached + u.output, cacheRatio=u.cached/u.input if u.input else None)


def summarize(rows):
    def total(key):
        if rows and all(row.get(key) is not None for row in rows):
            return sum(row[key] for row in rows)
    result = {k: total(k) for k in ("input", "cached", "output", "net", "reasoning", "durationMs")}
    result["turns"] = len(rows)
    result["cacheRatio"] = (result["cached"]/result["input"]
                            if result["input"] and result["cached"] is not None else None)
    return result


def report(rows, details=False):
    by_role = {}
    for role in sorted({r["role"] for r in rows}):
        group = [r for r in rows if r["role"] == role]
        by_role[role] = dict(total=summarize(group),
                             first=summarize([r for r in group if r["first"]]),
                             followUp=summarize([r for r in group if not r["first"]]))
    return dict(total=summarize(rows), roles=by_role, **({"rows": rows} if details else {}))


def confirm(state, request):
    """Host supplies thread/read settings after draining this turn, before the next start."""
    fields(request, ("session", "thread", "finalTurn", "model", "effort"))
    thread = text(request["thread"])
    owner = state if thread == state["lead"] else next(
        (w for w in state["tasks"].values() if w.get("thread") == thread), None)
    records = owner.get("meter", {}).get("records") if owner else None
    check(records and records[-1]["turnId"] == request["finalTurn"]
          and records[-1]["status"] == "completed" and "net" in records[-1],
          "Expected latest completed measured turn.")
    check(request["model"] == owner["model"] and request["effort"] == owner["effort"],
          "Host settings changed. Stop and reconcile.")
    records[-1]["effectiveEffort"] = request["effort"]
    return dict(confirmed=request["finalTurn"])


def session(state):
    rows, missing = [], 0
    unmetered = []
    for worker in (state, *state["tasks"].values()):
        meter = worker.get("meter", {})
        records = meter.get("records", [])
        if (not meter and not worker.get("neverDispatched")
                and worker.get("status") != "reserved"):
            unmetered.append(worker.get("role", "lead"))
        missing += len(meter.get("seen", [])) - len(records)
        for record in records:
            rows.append(dict(record, role=worker.get("role", "lead"), model=worker["model"],
                             threadId=worker.get("thread", state["lead"]),
                             requestedEffort=worker["effort"]))
    result = report(rows, True)
    partial = any(r["status"] == "open" or "net" not in r for r in rows)
    complete = not (partial or missing or unmetered)
    result["observed"] = summarize([r for r in rows if "net" in r])
    if not complete:
        result["total"] = {key: None for key in result["total"]}
    return dict(session=state["id"], unavailableTurns=missing, unmeteredRoles=unmetered,
                complete=complete, **result)


def replay(paths, details=False):
    """Legacy perRole reports start at zero per role and have no per-turn effort attestation."""
    seen, rows = set(), []
    for path in paths:
        raw = path.read_bytes()
        key = digest(raw)
        check(key not in seen, "Repeated report.")
        seen.add(key)
        workers = parse(raw)["perRole"]
        check(isinstance(workers, dict) and workers, "Expected role reports.")
        for role, worker in workers.items():
            check(role == "lead" or role in WORKERS, "Invalid role.")
            turns = worker["turns"]
            check(isinstance(turns, list), "Expected ordered turns.")
            previous = dict(input=0, cached=0, output=0)
            last_reasoning = phase = 0
            for index, t in enumerate(turns):
                check(count(t["phase"]) > phase, "Repeated or unordered phase.")
                phase = t["phase"]
                after = {k: count(t[k]) for k in previous}
                stats = delta(previous, after, last_reasoning, t.get("reasoning"))
                check(stats["net"] == count(t["net"]) and
                      after["input"] - after["cached"] + after["output"] == count(t["cumulativeNet"]),
                      "Inconsistent legacy meter.")
                seconds = t["seconds"]
                check(type(seconds) in (float, int) and isfinite(seconds) and 0 <= seconds <= 86400,
                      "Invalid elapsed time.")
                rows.append(dict(reportDigest=key, role=role, model=text(worker["model"]),
                                 phase=phase, first=index == 0, durationMs=round(1000*seconds),
                                 requestedEffort=text(worker["effort"]), effectiveEffort=None, **stats))
                previous, last_reasoning = after, t.get("reasoning")
    return dict(reports=len(seen), **report(rows, details))
