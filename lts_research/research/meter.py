"""Direct, local adapter for a trusted, ordered Codex app-server notification stream."""
import sys
from time import time_ns

from lts_research.config import check, parse
from lts_research.ledger import Usage, canonical, count
from lts_research.lts.targets import text
from lts_research.research.telemetry import delta


def counters(raw):
    check(isinstance(raw, dict), "Missing cumulative token counters.")
    value = Usage(count(raw["inputTokens"]), count(raw["cachedInputTokens"]), count(raw["outputTokens"]))
    check(count(raw["totalTokens"]) == value.input + value.output
          and count(raw.get("reasoningOutputTokens", 0)) <= value.output, "Invalid token totals.")
    return value


def notification(event):
    """Drop all content, paths, prompts, unrelated events and tool outputs at the boundary."""
    check(isinstance(event, dict), "Expected a host notification.")
    method = event.get("method")
    if method not in ("turn/started", "thread/tokenUsage/updated", "turn/completed"):
        return None
    data = event["params"]
    if method == "thread/tokenUsage/updated":
        return text(data["threadId"]), text(data["turnId"]), "usage", counters(data["tokenUsage"]["total"])
    turn = data["turn"]
    if method == "turn/started":
        status = "open"
    else:
        status = turn["status"]
        check(status in ("completed", "interrupted", "failed"), "Unexpected turn status.")
    return text(data["threadId"]), text(turn["id"]), status, None


def usage(meter):
    if not meter or meter["status"] == "open" or not meter["measured"]:
        return None
    delta = Usage(**meter["total"]).delta(Usage(**meter["base"]))
    return dict(input=delta.input, cached=delta.cached, output=delta.output)


def values(u):
    return dict(input=u.input, cached=u.cached, output=u.output)


def remaining(state):
    """Gross room across all periodic turns, counting the cache exactly once."""
    if state["tokens"] is None:
        return None
    used = 0
    for owner in [state, *state["tasks"].values()]:
        if owner is not state and owner.get("cost") is not None:
            used += owner["cost"] + owner["usage"]["cached"]
        elif "meter" in owner:
            used += owner["meter"]["charged"] + owner["meter"]["cached"]
    return state["tokens"] - used


def ingest(state, event):
    thread, turn, kind, value = notification(event)
    owner = state if thread == state["lead"] else next(
        (t for t in state["tasks"].values() if t.get("thread") == thread), None)
    check(owner and (owner is state or owner["status"] == "running"), "Unassigned or stopped thread.")
    limit = state["leadTokens"] if owner is state else owner["reserved"]
    base = state.get("leadBaseline") if owner is state else None
    meter = owner.get("meter")
    if kind == "open":
        if not meter:
            initial = base or values(Usage(0, 0, 0))
            initial_reasoning = state.get("leadReasoning") if owner is state else 0
            meter = owner["meter"] = dict(base=initial, total=initial, seen=[], reasoning=initial_reasoning)
        if turn not in meter["seen"]:
            check(not meter["seen"] or usage(meter) is not None, "Reconcile the previous turn.")
            check(not meter.get("overrun"), "Reservation exceeded.")
            if meter["seen"] and "workTokens" in owner and owner.get("lastRevision") != meter["turn"]:
                owner["unapprovedRevision"] = True
            meter.update(turnBase=meter["total"], reasoningBase=meter.get("reasoning"),
                         startedMs=time_ns() // 1_000_000)
            meter.setdefault("records", []).append(dict(turnId=turn, first=not meter["seen"],
                                                        effectiveEffort=None, status="open", durationMs=None))
            meter["seen"].append(turn)
            meter.update(status="open", measured=False, turn=turn)
    check(meter and meter["turn"] == turn, "Missing or stale turn start.")
    if kind == "usage":
        previous = Usage(**meter["total"])
        value.delta(previous)  # Reject decreases and impossible cached increments.
        reasoning = event["params"]["tokenUsage"]["total"].get("reasoningOutputTokens")
        if meter.get("records"):
            delta(meter["total"], values(value), meter.get("reasoning"), reasoning)
            meter["records"][-1].update(delta(meter["turnBase"], values(value),
                                              meter["reasoningBase"], reasoning))
        meter.update(total=values(value), measured=True, reasoning=reasoning)
    elif kind != "open":
        check(meter["status"] in ("open", kind), "Conflicting turn completion.")
        if meter.get("records") and meter["status"] == "open":
            elapsed = time_ns() // 1_000_000 - meter["startedMs"]
            meter["records"][-1].update(status=kind, durationMs=elapsed if elapsed >= 0 else None)
        meter["status"] = kind
    uncached, cached, output = Usage(**meter["total"]).delta(Usage(**meter["base"])).totals()
    meter.update(charged=uncached+output, cached=cached, overrun=limit is not None and uncached+output > limit)
    if state.get("sharedBudget") and state["tokens"] is not None:
        meter["overrun"] = remaining(state) < 0
    if owner is state and state.get("discoveryTurn") == turn:
        state["discoveryCost"] = meter["charged"]
    if owner is not state and len(meter["seen"]) == 1 and usage(meter):
        owner.update(firstTurnCost=meter["charged"], firstTurnCached=meter["cached"])
    return dict(turn=turn, status=meter["status"], charged=meter["charged"], cached=cached,
                pending=usage(meter) is None, overrun=meter["overrun"], stop=bool(owner.get("unapprovedRevision") or meter["overrun"]))


def guard(state):
    for owner in [state, *state["tasks"].values()]:
        check(not owner.get("unapprovedRevision"), "Stop unapproved follow-up work.")
        meter = owner.get("meter")
        if meter and (owner is state or owner.get("status") == "running"):
            check(not meter["overrun"] and (meter["status"] == "open" or meter["measured"]),
                  "Meter exceeded or missing final counters. Stop and reconcile.")


def settle(owner, supplied, final_turn):
    meter = owner.get("meter")
    if not meter:
        check(final_turn is None, "No metered turn to confirm.")
        return supplied
    check(meter["status"] != "open", "Wait for turn completion.")
    check(final_turn == meter["turn"], "Drain the host stream and confirm finalTurn before settlement.")
    measured = usage(meter)
    check(supplied is None or measured == supplied, "Manual counters conflict with the meter.")
    return measured


def pipe(db, root, session, stream):
    from lts_research.research.sessions import transition
    for line in stream:
        event = parse(line)
        if isinstance(event, dict) and event.get("method") in (
                "turn/started", "thread/tokenUsage/updated", "turn/completed"):
            result = transition(db, root, "meter", dict(session=session, event=event))
            sys.stdout.buffer.write(canonical(result)+b"\n")
            sys.stdout.buffer.flush()
