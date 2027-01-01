"""Native handoff and evidence. No agent invocation, transcript export or host mutations."""
from datetime import datetime, timedelta
import os
from pathlib import Path
import re
import time
import tomllib

from lts_research import native, project
from lts_research.config import check, fields, parse

UNKNOWN = dict(model=None, reasoningEffort=None)
THREAD = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-7[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}")
UNAVAILABLE = (ValueError, TypeError, OSError, KeyError, AttributeError, OverflowError, RuntimeError)


def roster(root, team, *, unavailable=None):
    """Only dispatch unchanged roles. Never substitute the project default."""
    files = native.files_for(team)
    blocked = native.inspect(root, files, isolate_roles=unavailable is not None)
    if unavailable is not None:
        unavailable.extend(blocked)
    selected = {"lead": team["lead"]}
    if team["maxActiveAgents"] > 1:
        for role, spec in team["specialists"].items():
            if role not in blocked:
                selected[role] = {k: spec[k] for k in UNKNOWN}
        if "strategist" not in team["specialists"]:
            from lts_research.skills.strategy_policy import specialist
            extra = specialist(root, team)
            if extra:
                selected["strategist"] = {k: extra[k] for k in UNKNOWN}
        defaults = tomllib.loads(files[native.CONFIG])["agents"]
        selected["observer"] = dict(model=defaults["default_subagent_model"],
                                    reasoningEffort=defaults["default_subagent_reasoning_effort"])
    return selected


def dispatch(selected):
    result = {}
    for role, spec in selected.items():
        if role == "lead":
            continue
        spawn = dict(task_name=role, model=spec["model"], reasoning_effort=spec["reasoningEffort"],
                     fork_turns="none")
        result[role] = dict(spawn=spawn, roleFile=None if role == "observer" else f".codex/agents/lts_{role}.toml")
    return result


def session(thread):
    """Look up one exact UUIDv7 in its local creation day, allowing for a midnight rollover."""
    check(THREAD.fullmatch(thread), "Invalid thread.")
    home = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex").absolute()
    day = datetime.fromtimestamp(int(thread.replace("-", "")[:12], 16)/1000).date()
    for date in (day, day+timedelta(days=1)):
        folder = project.local(home, f"sessions/{date:%Y/%m/%d}")
        matches = list(folder.glob(f"rollout-*-{thread}.jsonl"))
        if matches:
            check(len(matches) == 1, "Ambiguous session.")
            return project.local(folder, matches[0].name)
    raise ValueError("Session unavailable.")


def backwards(stream):
    """Scan complete lines in reverse with bounded memory, including across large tool outputs."""
    end = stream.seek(0, 2)
    check(end > 0, "Empty log.")
    stream.seek(end-1)
    check(stream.read(1) == b"\n", "Incomplete log.")
    end -= 1
    rest = b""
    limit = 2 * 1024 * 1024
    while end:
        start = max(0, end-65536)
        stream.seek(start)
        block = stream.read(end-start)
        check(len(block) == end-start, "Changed log.")
        pieces = block.split(b"\n")
        pieces[-1] = (pieces[-1] + rest)[:limit+1]
        yield from reversed(pieces[1:])
        rest = pieces[0]
        end = start
    yield rest


def latest(stream):
    for raw in backwards(stream):
        if b'"turn_context"' in raw[:128] or b'"turn_context"' in raw[-128:]:
            event = parse(raw)
            if event["type"] == "turn_context":
                return event
    raise ValueError("No context.")


def millis(event):
    stamp = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
    check(stamp.tzinfo, "Missing time zone.")
    return round(stamp.timestamp()*1000)


def delta(stream, header, start):
    """Subtract cumulative counters once, even across worker follow-ups. Never infer missing usage."""
    last = previous = None
    for raw in backwards(stream):
        if b'"token_count"' not in raw or b'"event_msg"' not in raw:
            continue
        event = parse(raw)
        payload = event["payload"]
        if event["type"] != "event_msg" or payload["type"] != "token_count":
            continue
        stamp = millis(event)
        if payload["info"] is None:
            # Initial rate-limit notifications are not counter readings.
            continue
        total = payload["info"]["total_token_usage"]["total_tokens"]
        check(type(total) is int and total >= 0 and stamp <= time.time()*1000+1000,
              "Invalid counter.")
        if previous is not None:
            check(total <= previous[1] and stamp <= previous[0], "Counter reset.")
        if stamp <= start:
            check(last is not None, "No new reading.")
            return last - total
        if last is None:
            last = total
        previous = stamp, total
    check(last is not None and start <= millis(header) <= previous[0], "No baseline.")
    return last


def launch_confirmed(parent, thread, instance, since):
    """Join a logged empty-context request to the host's exact started child."""
    try:
        with session(parent).open("rb") as stream:
            call = None
            for raw in backwards(stream):
                if thread.encode() not in raw and instance.encode() not in raw:
                    continue
                if b'"item_completed"' not in raw and b'"function_call"' not in raw:
                    continue
                event = parse(raw)
                if millis(event) < since:
                    continue
                payload = event["payload"]
                if event["type"] == "event_msg" and payload["type"] == "item_completed":
                    item = payload["item"]
                    if (item["type"] == "SubAgentActivity" and item["kind"] == "started"
                            and payload["thread_id"] == parent and item["agent_thread_id"] == thread
                            and item["agent_path"] == "/root/"+instance):
                        call = item["id"]
                elif (call and event["type"] == "response_item" and payload["type"] == "function_call"
                      and payload.get("namespace") == "collaboration" and payload["name"] == "spawn_agent"
                      and payload["call_id"] == call):
                    args = parse(payload["arguments"])
                    return args["task_name"] == instance and args["fork_turns"] == "none"
    except UNAVAILABLE:
        pass
    return False


def observed(role, thread, since, *, usage_from=None, instance=None, stamped=False):
    parent = os.environ.get("CODEX_THREAD_ID", "")
    check(THREAD.fullmatch(parent) and type(since) is int and since >= 0, "Missing host binding.")
    if role == "lead":
        thread = parent
    with session(thread).open("rb") as stream:
        header = parse(stream.readline(512*1024))
        meta = header["payload"]
        check(header["type"] == "session_meta" and meta["id"] == thread, "Wrong thread.")
        if role != "lead":
            origin = meta["source"]["subagent"]["thread_spawn"]
            check(thread != parent and origin["parent_thread_id"] == parent
                  and origin["agent_path"] == "/root/"+(instance or role), "Wrong parent or role.")
            if instance:
                check(role == "strategist" and since <= millis(header) <= time.time()*1000+1000,
                      "Context predates replay.")
                empty = origin.get("fork_turns") == "none" or (
                    "fork_turns" not in origin and launch_confirmed(parent, thread, instance, since))
                isolation = "verified" if empty and not meta.get("forked_from_id") else "unverified"
        if usage_from is not None:
            return delta(stream, header, usage_from)
        event = latest(stream)
    check(since <= millis(event) <= time.time()*1000+1000, "Stale turn.")
    payload = event["payload"]
    pair = dict(model=payload["model"], reasoningEffort=payload["effort"])
    if stamped:
        return pair, millis(event)
    return (pair, isolation) if instance else pair


def measure(item, references, start):
    roles = item["observation"]["roles"]
    check(type(start) is int and 0 < start <= time.time()*1000 and "lead" in roles,
          "Invalid measurement start.")
    check(item["tokens"] is None and all(t.get("tokens") is None for t in roles.values()),
          "Do not mix manual and host counters.")
    for role, turn in roles.items():
        try:
            check(turn["runtime"]["status"] in ("matched", "override", "mismatch"), "Unverified role.")
            ref = references.get(role, {})
            if role != "lead":
                check(ref["since"] >= start, "Worker predates attempt.")
            turn["tokens"] = observed(role, ref.get("id"), start, usage_from=start)
        except UNAVAILABLE:
            turn["tokens"] = None
    values = [turn["tokens"] for turn in roles.values()]
    item["tokens"] = None if None in values else sum(values)
    return item["tokens"]


def validate_pair(pair):
    fields(pair, UNKNOWN)
    if pair != UNKNOWN:
        check(re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,63}", pair["model"])
              and pair["reasoningEffort"] in ("none", "minimal", "low", "medium", "high", "xhigh", "max"),
              "Unsupported model metadata.")


def status(expected, actual, *, lead=False):
    if expected == UNKNOWN or actual == UNKNOWN:
        return "unverified"
    if actual == expected or (lead and expected["model"] == actual["model"] == "gpt-6.3-astra"
                              and expected["reasoningEffort"] == "high" and actual["reasoningEffort"] == "medium"):
        return "matched"
    return "override" if lead else "mismatch"


def comparable(roles):
    for role, turn in roles.items():
        state = turn.get("runtime", {}).get("status")
        if state != "matched" and not (role == "lead" and state == "override"):
            return False
    return bool(roles)


def validate(runtime, *, lead=False):
    fields(runtime, ("expected", "actual", "status"))
    for pair in ("expected", "actual"):
        validate_pair(runtime[pair])
    expected, actual = runtime["expected"], runtime["actual"]
    check(runtime["status"] == status(expected, actual, lead=lead), "Inconsistent runtime.")


def verify(selected, role, reference=None, *, stamps=None):
    expected = selected.get(role, UNKNOWN)
    try:
        check(role in selected, "Unconfigured role.")
        if role == "lead":
            actual = observed(role, None, 0)
        else:
            fields(reference, ("id", "since"))
            check(reference["since"] > 0, "Missing handoff.")
            actual, stamp = observed(role, reference["id"], reference["since"], stamped=True)
            if stamps is not None:
                stamps[role] = stamp
        validate_pair(actual)
    except UNAVAILABLE:
        actual = UNKNOWN
    return dict(expected=expected, actual=actual, status=status(expected, actual, lead=role == "lead"))


def command(root, team, checks, *, stamps=None):
    unavailable = []
    selected = roster(root, team, unavailable=unavailable)
    if checks:
        results = {}
        for role, thread, since in checks:
            check((role in selected or role in unavailable) and role != "lead" and role not in results,
                  "Select one thread per worker.")
            results[role] = verify(selected, role, dict(id=thread, since=int(since)), stamps=stamps)
        return report(results)
    agents = dispatch(selected)
    if "strategist" in agents and "strategist" not in team["specialists"]:
        from lts_research.skills.strategy_policy import GUIDE
        agents["strategist"]["roleFile"] = GUIDE
    return dict(since=time.time_ns()//1_000_000, lead=verify(selected, "lead"), agents=agents,
                unavailable=unavailable)


def select(handoff, diary, target, requested, size, available, *, review):
    """Remember distinct roles per problem, independently of concurrently free slots."""
    agents = {k: v for k, v in handoff["agents"].items() if k != "observer"}
    check(isinstance(target, str) and re.fullmatch(r"[\w.-]{1,200}", target)
          and requested and len(set(requested)) == len(requested) and set(requested) <= agents.keys(),
          "Use the assigned problem and distinct available research roles.")
    state = diary.setdefault("specialists", {"size": size if size is not None else 1+len(agents), "used": {}})
    cap = state["size"]
    check(type(cap) is int and 1 <= cap and (size is None or size == cap), "Keep the original team limit.")
    chosen = requested[:available]
    used = set(state["used"].get(target, ()))
    used.update(chosen)
    required = used | ({"proof_reviewer"} if review and used else set())
    check(len(required) < cap, "Keep the problem's team limit and an independent review role.")
    state["used"][target] = sorted(used)
    return dict(handoff, agents={k: agents[k] for k in chosen}, deferred=requested[available:],
                teamSize=cap, remaining=cap-1-len(used))


def report(results):
    return dict(models=results, attention=[role for role, r in results.items()
                                           if r["status"] not in ("matched", "override")])


def capture(root, team, roles, references):
    """Re-read host evidence on record. Never trust caller-supplied verdicts."""
    try:
        selected = roster(root, team, unavailable=[]) if team else {}
    except UNAVAILABLE:
        selected = {}
    results = {role: verify(selected, role, references.get(role)) for role in roles}
    return report(results)
