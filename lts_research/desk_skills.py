"""Native skill catalogue, role observations and optional local paired comparisons."""
from collections import Counter, defaultdict

from . import agent_models, evolution, observer_store, skill_files
from .config import check, fields, fingerprint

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
OPTIONAL = ("lts-arithmetic-tensor", "lts-certificate-design", "lts-earlier-together-inside",
            "lts-mathematical-research", "lts-pattern-to-proof", "lts-lemma-transfer",
            "lts-proof-architecture", "lts-countercheck", "lts-research-triage", "lts-dead-end-handoff",
            "lts-witness-preservation", "lts-differential-reconstruction",
            "lts-symmetry-analysis", "lts-structural-obstruction", "lts-normal-series",
            "lts-sylow-hall-analysis", "lts-coset-witness-lifting",
            "lts-graded-operator-method", "lts-symbolic-rank-certificates",
            "lts-invariant-synthesis", "lts-transfer-operator")
ARMS = ("control", "candidate", "candidate", "control") * 2


def catalogue():
    return [dict(name=n, source="engine" if n in skill_files.NAMES else "mcp",
                 purpose=MCP[n] if n in MCP else skill_files.description(n), optionalTest=n in OPTIONAL)
            for n in NAMES]


def uses(turn):
    """The first skill is the primary method. Never infer secondary use from the role."""
    if "skills" in turn:
        items = turn["skills"]
        check("skill" not in turn and "value" not in turn and isinstance(items, list)
              and 0 < len(items) <= len(NAMES), "Use one nonempty skill list.")
    elif "skill" in turn or "value" in turn:
        items = [dict(name=turn.get("skill"), value=turn.get("value"))]
    else:
        return {}
    result = {}
    for item in items:
        fields(item, ("name", "value"))
        name = item["name"]
        check(name in NAMES and name not in result and item["value"] in VALUES,
              "Use distinct known skills and observed values.")
        result[name] = item["value"]
    return result


def validate_test(obs):
    test = obs["skillTest"]
    fields(test, ("version", "arm", "extra"))
    check("trial" not in obs and test["extra"] in OPTIONAL and test["arm"] in ARMS
          and isinstance(test["version"], str) and len(test["version"]) == 64
          and all(c in "0123456789abcdef" for c in test["version"]), "Invalid skill comparison.")
    lead = list(uses(obs["roles"].get("lead", {})))
    check(lead and lead[0] in skill_files.NAMES and lead[0] not in (test["extra"], "lts-install")
          and lead[1:] == ([test["extra"]] if test["arm"] == "candidate" else []),
          "Report exactly the assigned lead methods, or omit the test.")


def propose(root, scope, problem, primary, fit):
    """The lead supplies suitable optional methods only. No ranking of desk assignments."""
    if not fit or primary not in skill_files.NAMES or primary == "lts-install":
        return {}
    check(all(n in OPTIONAL and n != primary for n in fit), "Choose suitable additional methods.")
    with observer_store.database(root) as db:
        if db is None or observer_store.seen(db, problem):
            return {}
        rows = [r for r in observer_store.load(db, "samples", scope) if r["usable"]]
    baseline = [r for r in rows if not r.get("version") and not r.get("skillTest")]
    if len({r["problem"] for r in baseline}) < 5 or len({r["round"] for r in baseline}) < 2:
        return {}
    counts = Counter(name for r in baseline for name in r.get("skillUses", {}).get("lead", {}))
    choices = []
    for extra in dict.fromkeys(fit):
        version = fingerprint(["skill-test-v1", scope, primary, extra])
        done = sum(r.get("skillTest", {}).get("version") == version for r in rows)
        if done < len(ARMS) and (done or counts[extra] < 3):
            choices.append((not done, counts[extra], extra, version, done))
    if not choices:
        return {}
    _, prior, extra, version, done = min(choices)
    test = dict(version=version, extra=extra, arm=ARMS[done])
    return dict(skillTest=test, priorUses=prior, adjustment=None if test["arm"] == "control"
                else dict(kind="optional-skill", role="lead", skill=extra))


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


def trial_metrics(rows):
    return dict(evolution.metrics(rows), routeExits=route_exits(r.get("routeExit") for r in rows))


def comparisons(rows):
    """Only matched, unique local roots enter a trial. Archived summaries remain descriptive."""
    groups = defaultdict(list)
    for row in rows:
        if row.get("skillTest") and row["usable"]:
            groups[row["skillTest"]["version"]].append(row)
    result = []
    for version, rows in sorted(groups.items()):
        first = rows[0]
        control, candidate = [trial_metrics([r for r in rows if r["skillTest"]["arm"] == arm])
                             for arm in ("control", "candidate")]
        complete = control["attempts"] == candidate["attempts"] == 4
        delta = {}
        if complete:
            for key in ("reviewed", "perHour", "perMillion"):
                delta[key] = (candidate[key]-control[key]
                              if None not in (candidate[key], control[key]) else None)
        result.append(dict(version=version, route=first["route"], kind=first["kind"],
                           primary=first["skills"]["lead"], extra=first["skillTest"]["extra"],
                           control=control, candidate=candidate, complete=complete,
                           candidateMinusControl=delta, applied=False))
    return result


def proof_results(rows, delivered):
    """Count assignments, never infer a root proof from a closed local obligation."""
    accepted = Counter(v["scope"] for v in delivered if v.get("verdict") in ("accepted", "merged"))
    attempts = [r.get("observation", {}).get("proofProgress") for r in rows if r["stage"] != "skip"]
    observed = [p for p in attempts if p is not None]
    return dict(acceptedByScope=accepted, proofProgress=dict(
        observed=len(observed), missing=len(attempts)-len(observed),
        withClosure=sum(bool(p["closed"]) for p in observed) if observed else None,
        byEvidenceClass=Counter(p["evidenceClass"] for p in observed)))


def combinations(pairs, outcome):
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
        delivered = [outcome(r, v) for r, v in group if r["stage"] == "submitted"]
        accepted = sum(v.get("verdict") in ("accepted", "merged") for v in delivered)
        tokens = sum(r["tokens"] for r in rows) if all(r["tokens"] is not None for r in rows) else None
        seconds = sum(r["seconds"] for r in rows)
        counts = Counter(v.get("verdict", "pending") for v in delivered)
        final = set(counts) <= {"accepted", "merged", "rejected"}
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
                           acceptedPerMillion=1_000_000*accepted/tokens if tokens and final else None))
    return result
