"""Selection-policy trials are isolated from prompt and optional-method experiments."""
from collections import Counter, defaultdict

from . import desk_observer, desk_skills, evolution, methods, observer_store
from .config import check, fingerprint


def scope(root, plan, lead=None):
    ctx = plan["context"]
    desk = desk_observer.context(root, ctx["route"], ctx["kind"], None, lead=lead)
    return fingerprint(["selection-v1", desk, methods.registry(), plan["policy"], plan["model"],
                        {k: v for k, v in ctx.items() if k not in ("target", "revision")}])


def schedule(db, root, plan, test, frozen):
    from .strategy_log import current
    check((test, plan["mode"]) in (("AB", "lead"), ("BC", "adaptive"))
          and plan["context"]["mix"] == "fixed", "Use AB in lead mode or BC in adaptive mode with fixed intake.")
    check(test != "BC" or plan["model"] and (plan["model"].get("allowOpeningPlan")
          or plan["context"]["phase"] == "blocker"), "Strategist unavailable for this phase.")
    check(not observer_store.seen(db, plan["root"]), "Repeated problem.")
    check(not any(v["status"] in ("proposed", "testing", "active")
                  for v in observer_store.load(db, "versions")), "Give instruction trials priority.")
    samples = {r["session"]: r for r in observer_store.load(db, "samples")}
    baseline, used = [], 0
    for previous in frozen:
        if previous["scope"] != plan["scope"]:
            continue
        row = samples.get(previous["session"])
        if not row:
            if previous.get("test"):
                _, key, number = previous["session"].split("/")
                data = current(root, key)
                check(data["closed"] or len(data["items"]) >= int(number), "Finish the pending comparison.")
            continue
        if not row["usable"] or not row.get("methodPlan"):
            continue
        if previous.get("test") == test:
            used += 1
        elif not row["version"] and "advice" not in previous:
            baseline.append(row)
    check(len({r["problem"] for r in baseline}) >= 5 and len({r["round"] for r in baseline}) >= 2,
          "Collect five comparable baseline roots across two rounds first.")
    check(used < len(desk_skills.ARMS), "Comparison complete. Review the evidence.")
    plan.update(test=test, arm=test[int(desk_skills.ARMS[used] == "candidate")])


def bind(root, plan, row, roles):
    if not plan.get("test"):
        return
    arm = plan["arm"]
    lead = roles["lead"]["runtime"]["actual"]
    advisor = roles.get("strategist", {}).get("runtime", {}).get("actual")
    matched = (scope(root, plan, lead) == plan["scope"] and not row["version"]
               and ("lts-skill-selection" in row["skillUses"]["lead"]) == (arm != "A")
               and (advisor is not None) == (arm == "C") == ("advice" in plan)
               and advisor == plan.get("advisor", {}).get("runtime"))
    check(not row["version"], "Conflicting trials.")
    version = fingerprint(["method-selection", plan["scope"], plan["test"]])
    row.update(version=version, scope=version, arm=arm, selectionTest=plan["test"],
               usable=bool(row["usable"] and matched))


def summary(rows):
    groups = defaultdict(list)
    for r in rows:
        if r.get("test"):
            groups[r["scope"], r["test"]].append(r)
    results = []
    for (key, test), group in groups.items():
        arms = {}
        for letter in test:
            arm = [r for r in group if r["arm"] == letter and r["usable"]]
            metrics = evolution.metrics([dict(lesson="reviewed" if r["reviewed"] else "incomplete",
                                              seconds=r["seconds"], gross=r["tokens"]) for r in arm])
            arms[letter] = dict(metrics, exits=desk_skills.route_exits(r["exit"] for r in arm),
                                verdicts=Counter(r["official"].get("verdict", "unknown") for r in arm))
        ready = all(a["attempts"] == 4 for a in arms.values())
        results.append(dict(scope=key, test=test, arms=arms, readyForReview=ready,
                            excludedOrPending=sum(not r["usable"] for r in group), promoted=False))
    return results


def evidence(rows, gap, domain):
    """Broad associations are descriptive. Only repeated local support can break a tie."""
    counts = defaultdict(Counter)
    for row in rows:
        if not row["usable"]:
            continue
        ctx = row["context"]
        for role, uses in row["actual"].items():
            for name, value in uses.items():
                if value == "unknown":
                    continue
                counts[role, name, "general"][value] += 1
                if ctx["gap"] == gap:
                    counts[role, name, "gap"][value] += 1
                    if domain and ctx["domain"] == domain:
                        counts[role, name, "domain-gap"][value] += 1
    result = defaultdict(dict)
    for role, name, level in counts:
        values = counts[role, name, level]
        support = values["helped"] + values["prevented-error"]
        grade = "EXPLORATORY"
        if support >= 2 and not values["blocked"]:
            grade = "PROMISING"
            if level == "domain-gap" and support >= 5 and support * 2 > sum(values.values()):
                grade = "ESTABLISHED"
        result[role][name] = dict(level=grade, scope=level, observations=sum(values.values()), values=values)
    return result
