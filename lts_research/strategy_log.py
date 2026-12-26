"""Private selection receipts. Only the lead invokes native workers, outside this module."""
import re
import time

from . import agent_models, desk_skills, observer_store, project, shared, strategy_policy, strategy_trials
from .config import check, fields, fingerprint, parse
from .ledger import canonical


def enabled(access):
    return access["storage"] == "vault" and access["learning"] in ("observe", "evolve")


def session(key, number):
    check(re.fullmatch(r"[0-9]{8}-[a-z0-9]{1,24}", key) and type(number) is int and number > 0,
          "Use a chat round and positive assignment number.")
    return f"chat/{key}/{number}"


def current(root, key):
    path = project.local(root, f"vault/chat/{key}.json")
    return parse(path.read_bytes()) if path.is_file() else dict(items=[], closed=False)


def selection(value, roles, extras):
    fields(value, ("methods", "prediction"))
    fields(value["methods"], (), roles)
    for names in value["methods"].values():
        check(isinstance(names, list) and len(names) <= 1+extras and
              all(n in desk_skills.NAMES for n in names) and len(set(names)) == len(names),
              "Supply distinct, available methods within the configured limit.")
    check(value["prediction"] in ("lemma", "proof", "reduction", "counterexample", "bound",
                                  "statement", "obstruction", "unknown"), "Unknown predicted result.")
    return value


def table(db):
    return db is not None and db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='method_plans'").fetchone()


def get(db, sid):
    if table(db):
        row = db.execute("SELECT data FROM method_plans WHERE id=?", (sid,)).fetchone()
        if row:
            return parse(row[0])


def plans(db):
    return [parse(row[0]) for row in db.execute("SELECT data FROM method_plans ORDER BY rowid")] if table(db) else []


def save(db, plan):
    db.execute("UPDATE method_plans SET data=? WHERE id=?", (canonical(plan), plan["session"]))


def start(root, access, sid, context, proposal, roles, *, model=None, test=None):
    from .chat import DESK
    policy = strategy_policy.settings(root)
    check(enabled(access) and policy["mode"] != "off", "Enable selection and private observation first.")
    _, key, number = sid.split("/")
    check(session(key, int(number)) == sid, "Invalid selection ID.")
    fields(context, ("route", "kind", "target", "revision", "domain", "gap", "phase", "budget", "mix"))
    check(context["route"] in DESK and context["phase"] in ("opening", "blocker")
          and context["mix"] in ("fixed", "adaptive") and type(context["budget"]) is int
          and 0 < context["budget"] <= 31536000, "Invalid assignment context.")
    for field, pattern in (("target", r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}"), ("revision", "[0-9a-f]{40}"),
                           ("kind", "[a-z0-9_-]{1,48}"), ("domain", "[a-z0-9-]{1,48}"),
                           ("gap", "[a-z0-9-]{1,48}")):
        check(isinstance(context[field], str) and re.fullmatch(pattern, context[field]), "Invalid "+field)
    initial = selection(proposal, roles, policy["extras"])
    plan = dict(session=sid, context=context, policy=policy, roles=roles, initial=initial,
                mode=policy["mode"], model=model, root=shared.problem(context["target"]),
                created=time.time_ns()//1_000_000)
    plan["scope"] = strategy_trials.scope(root, plan)
    with observer_store.database(root, write=True) as db:
        data = current(root, key)
        check(not data["closed"] and len(data["items"])+1 == int(number) and not get(db, sid),
              "Freeze once, before the assignment result.")
        if test:
            check(access["learning"] == "evolve", "Evolve required for selection trials.")
            strategy_trials.schedule(db, root, plan, test, plans(db))
        db.execute("CREATE TABLE IF NOT EXISTS method_plans(id TEXT PRIMARY KEY, data BLOB)")
        db.execute("INSERT INTO method_plans VALUES(?,?)", (sid, canonical(plan)))
    return dict(session=sid, mode=plan["mode"], arm=plan.get("arm"), frozen=fingerprint(context), applied=False)


def update(root, access, team, sid, action, payload=None):
    check(enabled(access), "Private observation unavailable.")
    _, key, number = sid.split("/")
    with observer_store.database(root, write=True) as db:
        plan = get(db, sid)
        check(plan and plan["policy"] == strategy_policy.settings(root), "Missing or stale method plan.")
        data = current(root, key)
        before = not data["closed"] and len(data["items"])+1 == int(number)
        shadow = plan["mode"] == "shadow"
        if action == "choose":
            check(before and "chosen" not in plan, "Freeze the decision once before recording.")
            plan["chosen"] = selection(payload, plan["roles"], plan["policy"]["extras"])
        else:
            sample = db.execute("SELECT data FROM samples WHERE id=?", (sid,)).fetchone()
            check(shadow and data["closed"] and "chosen" in plan and sample
                  and parse(sample[0]).get("methodPlan") == fingerprint(plan["context"]),
                  "Shadow replay requires a recorded assignment in a closed round.")
            if action == "replay":
                check("advice" not in plan, "Already advised.")
                plan.setdefault("replaySince", time.time_ns()//1_000_000)
                save(db, plan)
                return dict(context=plan["context"], roles=plan["roles"], since=plan["replaySince"])
            check(action == "advise" and "advice" not in plan and "replaySince" in plan, "Invalid advice stage.")
            fields(payload, ("selection", "thread", "seconds", "tokens"))
            ref = payload["thread"]
            fields(ref, ("id", "since"))
            check(type(ref["since"]) is int and ref["since"] >= plan["replaySince"], "Stale handoff.")
            runtime = agent_models.verify(agent_models.roster(root, team, unavailable=[]), "strategist", ref)
            check(runtime["status"] == "matched", "Unverified strategist.")
            check(type(payload["seconds"]) is int and 0 <= payload["seconds"] <= 31536000 and
                  (payload["tokens"] is None or type(payload["tokens"]) is int and payload["tokens"] >= 0),
                  "Invalid advice cost.")
            plan["advice"] = selection(payload["selection"], plan["roles"], plan["policy"]["extras"])
            plan["advisor"] = dict(runtime=runtime["actual"], seconds=payload["seconds"], tokens=payload["tokens"])
        save(db, plan)
        return dict(session=sid, recorded=action)


def bind(root, access, item, row):
    """Join only a matching pre-work receipt to the ordinary local observer sample."""
    if root is None or not enabled(access) or strategy_policy.settings(root)["mode"] == "off":
        return
    with observer_store.database(root) as db:
        plan = get(db, row["session"])
    if not plan:
        return
    ctx = plan["context"]
    check(plan["policy"] == strategy_policy.settings(root) and "chosen" in plan
          and all(ctx[k] == item.get(k) for k in ("target", "route", "kind", "revision")),
          "Selection drift. Exclude this attempt from method comparisons.")
    row["methodPlan"] = fingerprint(ctx)
    if plan.get("test"):
        check(access["learning"] == "evolve", "Evolve required.")
        strategy_trials.bind(root, plan, row, item["observation"]["roles"])


def reports(root, access, *, key=None, target=None):
    check(enabled(access), "Private observation unavailable.")
    with observer_store.database(root) as db:
        samples = {r["session"]: r for r in observer_store.load(db, "samples")}
        frozen = plans(db)
    out, outcomes = [], {}
    for plan in frozen:
        ctx = plan["context"]
        if (key and plan["session"].split("/")[1] != key) or (target and ctx["target"] != target):
            continue
        row = samples.get(plan["session"], {})
        if row.get("methodPlan") != fingerprint(ctx):
            row = {}
        _, round_id, number = plan["session"].split("/")
        if round_id not in outcomes:
            outcomes[round_id] = current(root, round_id).get("outcomes", {})
        official = outcomes[round_id].get(number, {}) if row else {}
        out.append(dict(plan, official={k: v for k, v in official.items() if k != "evidence"}, actual=row.get("skillUses"), reviewed=row.get("lesson") == "reviewed" if row else None,
                        usable=row.get("usable", False), seconds=row.get("seconds"), tokens=row.get("gross"),
                        exit=row.get("routeExit"), agreement=plan["initial"] == plan["advice"]
                        if "advice" in plan else None))
    return out
