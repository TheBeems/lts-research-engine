"""Resume a native subject decision from private evidence. Never launch workers."""
from lts_research.config import check, fingerprint
from lts_research.skills.procedures import handoff
from lts_research.evaluation.subject_evolve import evaluate, shadow
from lts_research.skills.subject_planner import plan
from lts_research.memory.subject_vault import screen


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
