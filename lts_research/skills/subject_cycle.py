"""Resume a native subject decision from private evidence. Never launch workers."""

from lts_research.config import check, fingerprint
from lts_research.skills.procedures import PROCEDURES, handoff, identifier
from lts_research.skills.subject_planner import plan
from lts_research.memory.subject_vault import screen


def decide(data, rows, old, *, settings=None):
    check(data.get("pending") is False, "Resolve pending receipts first.")
    check("experiment" not in data, "Evaluate experimental changes offline.")
    decision = plan(dict(data, history=rows), settings=settings)
    decision["decisionId"] = fingerprint(dict(decision=decision, registry=data["registry"],
                                               evidence=None))
    if "assignment" not in data:
        return dict(stage="desk-review", decision=decision, evaluation=None)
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
