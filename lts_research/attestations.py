"""Transient local references. Only host evidence can establish a runtime."""
import os

from . import agent_models, campaign, journey, observer_store, project, strategy_log
from .config import check, fingerprint, parse


def path(root, key, number):
    strategy_log.session(key, number)
    return project.local(root, f".lts/check-{key}-{number}.json")


def binding(sid, context):
    return fingerprint([sid, os.environ.get("CODEX_THREAD_ID"), context])


@campaign.exclusive
def issue(root, access, team, args):
    check(strategy_log.enabled(access) and args.check and args.round and args.assignment,
          "Attest a worker check for an observed assignment.")
    key, number = args.round, args.assignment
    sid = strategy_log.session(key, number)
    data = strategy_log.current(root, key)
    with observer_store.database(root) as db:
        plan = strategy_log.get(db, sid)
    check(plan and not data["closed"] and len(data["items"])+1 == number,
          "Freeze the current assignment before attesting.")
    file = path(root, key, number)
    scope = binding(sid, plan["context"])
    saved = parse(file.read_bytes()) if file.exists() else dict(scope=scope, workers={})
    check(saved["scope"] == scope, "Different lead or assignment.")
    result = agent_models.command(root, team, args.check)
    for role, thread, since in args.check:
        check(role in plan["roles"] and int(since) >= plan["created"], "Stale or unrelated worker.")
        workers = saved["workers"]
        previous = workers.pop(role, {})
        check(int(since) >= previous.get("since", 0), "Older handoff.")
        runtime = result["models"][role]
        if runtime["status"] == "matched":
            actual, stamp = agent_models.observed(role, thread, int(since), stamped=True)
            check(actual == runtime["actual"], "Changed worker turn.")
            workers[role] = dict(id=thread, since=int(since), stamp=stamp, runtime=runtime)
    journey.write(root, str(file.relative_to(root).as_posix()), saved)
    return result


def restore(root, key, number, item, references):
    file = path(root, key, number)
    if not file.exists():
        return
    sid = strategy_log.session(key, number)
    with observer_store.database(root) as db:
        plan = strategy_log.get(db, sid)
    saved = parse(file.read_bytes())
    check(plan and saved["scope"] == binding(sid, plan["context"])
          and all(item.get(k) == plan["context"][k] for k in ("target", "kind", "route", "revision")),
          "Attestation belongs to a different assignment.")
    for role, proof in saved["workers"].items():
        if role not in item["observation"]["roles"] or role in references:
            continue
        try:
            actual, stamp = agent_models.observed(role, proof["id"], proof["since"], stamped=True)
            if stamp == proof["stamp"] and actual == proof["runtime"]["actual"]:
                references[role] = dict(id=proof["id"], since=proof["since"])
        except agent_models.UNAVAILABLE:
            continue
