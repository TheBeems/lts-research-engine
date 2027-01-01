"""Native skill catalogue, role observations and optional local paired comparisons."""
from collections import Counter, defaultdict

from lts_research.research import agent_models
from lts_research.skills import skill_files
from lts_research.config import METHOD_RULES, check, fields

VALUES = ("helped", "neutral", "blocked", "prevented-error", "unknown")
MCP = {
    "lefttosolve": "Official protocol and task context",
    "lts-lean-proof-hygiene": "Static Lean proof checks",
    "lts-paper-and-pr-audit": "Source and contribution audit",
    "lts-science-certified": "Certified science evidence",
    "lts-verifier-comparator": "Compare verifier results",
}
NAMES = (*skill_files.NAMES, *MCP)
# Never vary a required safety check, review, delivery process or service permission.
OPTIONAL = tuple(name for name, rule in METHOD_RULES.items() if rule.get("optionalTrial") is True)


def catalogue():
    return [dict(name=n, source="engine" if n in skill_files.NAMES else "mcp",
                 purpose=MCP[n] if n in MCP else skill_files.description(n), optionalTest=n in OPTIONAL)
            for n in NAMES]


def uses(turn):
    """The first skill is the primary method. Never infer secondary use from the role."""
    check("skill" not in turn and "value" not in turn, "Use the skills list.")
    if "skills" not in turn:
        return {}
    items = turn["skills"]
    check(isinstance(items, list) and 0 < len(items) <= len(NAMES), "Use one nonempty skill list.")
    result = {}
    for item in items:
        fields(item, ("name",), ("value",))
        name = item["name"]
        check(name in NAMES and name not in result and item.get("value", "unknown") in VALUES,
              "Use distinct known skills and observed values.")
        result[name] = item.get("value", "unknown")
    return result


def validate_test(obs):
    test = obs["skillTest"]
    fields(test, ("version", "arm", "extra"))
    check(test["extra"] in OPTIONAL and test["arm"] in ("control", "candidate")
          and isinstance(test["version"], str) and len(test["version"]) == 64
          and all(c in "0123456789abcdef" for c in test["version"]), "Invalid skill comparison.")
    lead = list(uses(obs["roles"].get("lead", {})))
    check(lead and lead[0] in skill_files.NAMES and lead[0] not in (test["extra"], "lts-install")
          and lead[1:] == ([test["extra"]] if test["arm"] == "candidate" else []),
          "Report exactly the assigned lead methods, or omit the test.")


def route_exits(events):
    """First reported mathematical exit per attempt. Its clock overlaps the attempt."""
    kinds, timed, seconds = Counter(), Counter(), Counter()
    for event in events:
        if event is None:
            kinds["unknown"] += 1
            continue
        kind = event["kind"]
        kinds[kind] += 1
        if "seconds" in event:
            timed[kind] += 1
            seconds[kind] += event["seconds"]
    return dict(counts=kinds, timed=timed,
                meanSeconds={k: seconds[k] / count for k, count in timed.items()})


def proof_results(rows, delivered):
    """Count assignments, never infer a root proof from a closed local obligation."""
    accepted = Counter(v["scope"] for v in delivered if v.get("verdict") == "accepted")
    attempts = [r.get("observation", {}).get("proofProgress") for r in rows if r["stage"] != "skip"]
    observed = [p for p in attempts if p is not None]
    return dict(acceptedByScope=accepted, proofProgress=dict(
        observed=len(observed), missing=len(attempts)-len(observed),
        withClosure=sum(bool(p["closed"]) for p in observed) if observed else None,
        byEvidenceClass=Counter(p["evidenceClass"] for p in observed)))


def combinations(pairs):
    """Per-role and per-team associations. Charge a whole attempt only once per group."""
    groups = defaultdict(list)
    for item, verdict in pairs:
        roles = item.get("observation", {}).get("roles", {})
        recorded = {role: tuple(sorted(uses(t))) for role, t in roles.items()}
        recorded = {role: names for role, names in recorded.items() if names}
        if not recorded or item["stage"] == "skip":
            continue
        lead = roles.get("lead", {}).get("runtime", {}).get("actual", {})
        key = (item["route"], item["kind"], agent_models.comparable(roles),
               lead.get("model") or "", lead.get("reasoningEffort") or "")
        for role, names in recorded.items():
            groups[key + (((role, names),), "role")].append((item, verdict))
        if len(recorded) > 1:
            groups[key + (tuple(sorted(recorded.items())), "team")].append((item, verdict))
    result = []
    for (route, kind, matched, model, effort, methods, level), group in sorted(groups.items()):
        rows = [r for r, _ in group]
        from lts_research.evaluation.desk_observer import research_metrics, submissions
        delivered = submissions(group)
        tokens = sum(r["tokens"] for r in rows) if all(r["tokens"] is not None for r in rows) else None
        seconds = sum(r["seconds"] for r in rows)
        counts = Counter(v.get("verdict", "pending") for v in delivered)
        final = set(counts) <= {"accepted", "rejected"}
        values = {role: {name: Counter(uses(r["observation"]["roles"][role])[name] for r in rows)
                         for name in names} for role, names in methods}
        exits = route_exits(r["observation"]["roles"].get("lead", {}).get("routeExit") for r in rows)
        result.append(dict(level=level, route=route, kind=kind, matched=matched, skills=dict(methods),
                           routeExits=exits, **proof_results(rows, delivered),
                           leadModel=model or None, leadEffort=effort or None, values=values,
                           attempts=len(rows), stages=Counter(r["stage"] for r in rows),
                           submitted=len(delivered), verdicts=counts, lean=Counter(v["lean"] for v in delivered),
                           seconds=seconds, tokens=tokens, unknownUsage=sum(r["tokens"] is None for r in rows),
                           submittedPerHour=3600*len(delivered)/seconds if seconds else None,
                           acceptedPerMillion=research_metrics(group)["acceptedPerMillion"] if final else None))
    return result
