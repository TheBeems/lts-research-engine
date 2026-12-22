"""Native handoff and evidence. No agent invocation, transcript export or host mutations."""
from datetime import datetime, timedelta
import os
from pathlib import Path
import re
import time
import tomllib

from . import native, project
from .config import check, fields, parse

UNKNOWN = dict(model=None, reasoningEffort=None)
THREAD = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-7[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}")
UNAVAILABLE = (ValueError, TypeError, OSError, KeyError, AttributeError, OverflowError, RuntimeError)


def roster(root, team):
    """Fail visibly on a changed installation. Never replace a specialist with the project default."""
    files = native.files_for(team)
    native.inspect(root, files)
    selected = {"lead": team["lead"]}
    if team["maxActiveAgents"] > 1:
        for role, spec in team["specialists"].items():
            selected[role] = {k: spec[k] for k in UNKNOWN}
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


def latest(stream):
    """Read only a bounded tail. A partial write or missing turn yields no evidence."""
    end = stream.seek(0, 2)
    start = max(0, end-2*1024*1024)
    stream.seek(start)
    if start:
        stream.readline()
    lines = stream.read()
    check(lines.endswith(b"\n"), "Incomplete log.")
    for raw in reversed(lines.splitlines()):
        if b'"turn_context"' in raw[:128]:
            event = parse(raw)
            if event["type"] == "turn_context":
                return event
    raise ValueError("No recent context.")


def observed(role, thread, since):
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
                  and origin["agent_path"] == "/root/"+role, "Wrong parent or role.")
        event = latest(stream)
    stamp = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
    check(stamp.tzinfo and since <= round(stamp.timestamp()*1000) <= time.time()*1000+1000, "Stale turn.")
    payload = event["payload"]
    return dict(model=payload["model"], reasoningEffort=payload["effort"])


def validate_pair(pair):
    fields(pair, UNKNOWN)
    if pair != UNKNOWN:
        check(re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,63}", pair["model"])
              and pair["reasoningEffort"] in ("none", "minimal", "low", "medium", "high", "xhigh", "max"),
              "Unsupported model metadata.")


def status(expected, actual):
    if expected == UNKNOWN or actual == UNKNOWN:
        return "unverified"
    return "matched" if actual == expected else "mismatch"


def validate(runtime):
    fields(runtime, ("expected", "actual", "status"))
    for pair in ("expected", "actual"):
        validate_pair(runtime[pair])
    check(runtime["status"] == status(runtime["expected"], runtime["actual"]), "Inconsistent runtime.")


def verify(selected, role, reference=None):
    expected = selected.get(role, UNKNOWN)
    try:
        check(role in selected, "Unconfigured role.")
        if role == "lead":
            actual = observed(role, None, 0)
        else:
            fields(reference, ("id", "since"))
            check(reference["since"] > 0, "Missing handoff.")
            actual = observed(role, reference["id"], reference["since"])
        validate_pair(actual)
    except UNAVAILABLE:
        actual = UNKNOWN
    return dict(expected=expected, actual=actual, status=status(expected, actual))


def command(root, team, checks):
    selected = roster(root, team)
    if checks:
        results = {}
        for role, thread, since in checks:
            check(role in selected and role != "lead" and role not in results, "Select one thread per worker.")
            results[role] = verify(selected, role, dict(id=thread, since=int(since)))
        return report(results)
    return dict(since=time.time_ns()//1_000_000, lead=verify(selected, "lead"), agents=dispatch(selected))


def report(results):
    return dict(models=results, attention=[role for role, r in results.items() if r["status"] != "matched"])


def capture(root, team, roles, references):
    """Re-read host evidence on record. No caller-supplied verdicts or persistent thread IDs."""
    try:
        selected = roster(root, team) if team else {}
    except UNAVAILABLE:
        selected = {}
    results = {role: verify(selected, role, references.get(role)) for role in roles}
    return report(results)
