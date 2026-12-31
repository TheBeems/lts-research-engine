"""Resume a native subject decision from private evidence. Never launch workers."""
from collections import defaultdict
from fractions import Fraction

from lts_research.config import check, fingerprint
from lts_research.skills.procedures import PROCEDURES, handoff, identifier
from lts_research.skills.subject_planner import plan
from lts_research.memory.subject_vault import report, screen


def decide(data, rows, old, *, evolve):
    check(data.get("pending") is False, "Resolve pending receipts first.")
    advice = None
    if "experiment" in data:
        check(evolve, "Enable Evolve for an experiment.")
        advice = evaluate(rows, data["experiment"])
    decision = plan(dict(data, history=rows), changes=advice and advice["changes"])
    decision["decisionId"] = fingerprint(dict(decision=decision, registry=data["registry"],
                                               evidence=advice and advice["evidence"]))
    if "assignment" not in data:
        return dict(stage="desk-review", decision=decision, evaluation=advice)
    a = data["assignment"]
    key = decision["subject"]
    check(data["decisionId"] == decision["decisionId"] and key == a["subject"]
          and decision["route"] == a["route"] and a.get("stop") is False
          and a.get("released") is True, "Stale decision or unavailable assignment.")
    if a["route"] == "exact":
        check(a["target"] == decision["deskArguments"][1], "Exact target changed.")
    evidence = data["screen"]
    check((evidence["subject"], evidence["target"]) == (key, a["target"]), "Different screening scope.")
    comparison = screen(evidence, rows, old)
    if comparison["status"] != "review":
        return dict(stage="hold", decision=decision, comparison=comparison)
    packet = handoff(dict(data, capacity=decision["workers"],
                          reviewedDigest=data["offers"][key]["reviewedDigest"]))
    result = dict(stage="independent-review", decision=decision, packet=packet, comparison=comparison)
    if "shadow" in data:
        proposals = data["shadow"]
        check(all(proposals["primary"][k] == a[k] for k in ("subject", "target", "revision")),
              "Different Shadow assignment.")
        result["shadow"] = shadow(proposals["primary"], proposals["alternative"])
    return result


MIN_SAMPLE = 20
STEP = 5


def shadow(primary, alternative):
    for name in ("subject", "target", "revision"):
        check(identifier(primary[name]) == alternative[name], "Different Shadow scope.")
    check(primary["subject"] in PROCEDURES
          and identifier(primary["author"]).casefold() != identifier(alternative["author"]).casefold()
          and alternative["blind"] is True, "Require independent blind advice.")
    fields = ("method", "team", "alternative", "prospect", "transfer")
    for item in (primary, alternative):
        check(all(isinstance(item[k], str) and item[k].strip() for k in fields), "Incomplete proposal.")
    return dict(advisory=True, changed=[k for k in fields if primary[k] != alternative[k]],
                primary=fingerprint(primary), shadow=fingerprint(alternative), verdict=None)


def compare(base, candidate):
    """Use a fixed control and independent cohorts. Credit lag never counts as failure."""
    if min(len(base), len(candidate)) < MIN_SAMPLE:
        return 0, "insufficient sample"
    if any(r["pending"] or not r["agentSeconds"] for r in base + candidate):
        return 0, "incomplete outcomes"
    def rates(rows):
        seconds = sum(r["agentSeconds"] for r in rows)
        return tuple(Fraction(sum(r[k] for r in rows), seconds)
                     for k in ("verified", "original", "progress"))
    before, after = rates(base), rates(candidate)
    if any(a < b for a, b in zip(after, before)):
        return 0, "restore baseline"
    if after > before:
        return STEP, "improved without measured regression"
    return 0, "no improvement"


def evaluate(rows, experiment):
    """Scope the comparison to a named, versioned, comparable offline experiment."""
    baseline, candidate, cohort = (identifier(experiment[k]) for k in ("baseline", "candidate", "cohort"))
    check(baseline != candidate, "Distinct versions required.")
    groups = defaultdict(lambda: {baseline: [], candidate: []})
    seen, evidence = set(), []
    for row in rows:
        version = row.get("policy")
        if row.get("cohort") != cohort or version not in (baseline, candidate):
            continue
        key = row["subject"]
        unit = (key, row["target"], row["revision"])
        check(unit not in seen, "Repeated assignment in comparison.")
        seen.add(unit)
        evidence.append(fingerprint(row))
        for scope in ((key,), (key, row["route"]), (key, row["route"], row["method"])):
            groups[scope][version].append(row)
    changes, details = {}, []
    for scope, arms in sorted(groups.items()):
        base, trial = arms[baseline], arms[candidate]
        shift, reason = compare(base, trial)
        if len(scope) == 1:
            changes[scope[0]] = shift
        details.append(dict(scope=list(scope), baseline=report(sorted(base, key=lambda r: r["id"])),
                            candidate=report(sorted(trial, key=lambda r: r["id"])),
                            opportunitySharePoints=shift, reason=reason))
    return dict(baseline=baseline, candidate=candidate, cohort=cohort,
                evidence=fingerprint(sorted(evidence)), changes=changes, comparisons=details,
                rollback=dict.fromkeys(changes, 0), advisory=True)
