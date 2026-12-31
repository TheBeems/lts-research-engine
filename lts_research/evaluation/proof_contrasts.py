"""Prespecified, mutually exclusive experimental plans. Never activate a trial."""
from lts_research.config import MODELS, check, fields, fingerprint
from lts_research.research.proof_map import ident, sha
from lts_research.evaluation.proof_study import register, root_id
from lts_research.skills.strategy_policy import allowance, eligible

PRESETS = {
    "reducer": ("reducer-timing", "normal", "early-reducer", 8),
    "bc": ("strategist", "enhanced-lead", "enhanced-lead-advised", 4),
    "targeted": ("specialist-brief", "free", "gap-directed", 8),
}


def prepare(data):
    fields(data, ("test", "controls", "seed", "strata", "seen", "primary", "mix", "otherTrials"),
           ("baseline", "mode", "advisor"))
    name = ident(data["test"])
    check(name in PRESETS and data["mix"] == "fixed" and data["otherTrials"] == [],
          "Choose one isolated test and fixed intake.")
    factor, control, candidate, pairs = PRESETS[name]
    base = {key: data[key] for key in ("controls", "seed", "strata", "seen", "primary")}
    base.update(contrast=dict(factor=factor, control=control, candidate=candidate), pairs=pairs)
    result = register(base, minimum=pairs)
    protocol = result["protocol"]
    if name == "bc":
        check(data.get("mode") == "adaptive" and allowance(protocol["controls"]["maxSeconds"]),
              "B/C requires adaptive mode and an advisor allowance.")
        advisor = data.get("advisor")
        fields(advisor, ("model", "reasoningEffort", "allowOpeningPlan"))
        check(advisor["reasoningEffort"] in MODELS.get(advisor["model"], ())
              and type(advisor["allowOpeningPlan"]) is bool, "Freeze a supported Strategist.")
        rows = data.get("baseline")
        check(isinstance(rows, list), "Supply comparable baseline evidence.")
        roots, periods, proofs = set(), {}, set()
        for row in rows:
            fields(row, ("target", "round", "controls", "evidence", "stratum", "usable", "advised", "trial"))
            key = root_id(row["target"])
            check(key not in roots and sha(row["evidence"]) not in proofs and row["usable"] is True
                  and row["advised"] is False and row["trial"] is False
                  and row["controls"] == fingerprint(protocol["controls"])
                  and row["stratum"] in protocol["strata"], "Unmatched baseline.")
            roots.add(key)
            proofs.add(row["evidence"])
            periods.setdefault(row["stratum"], []).append(ident(row["round"]))
        check(all(len(periods.get(group, [])) >= 5 and len(set(periods[group])) >= 2
                  for group in protocol["strata"]), "Require five roots across two rounds per B/C stratum.")
        protocol.update(advisor=advisor, mode="adaptive", baseline=rows,
                        seen=sorted(set(protocol["seen"]) | roots))
    else:
        check(not {"mode", "advisor", "baseline"} & data.keys(), "Keep B/C separate.")
    protocol.update(test=name, mix="fixed", otherTrials=[])
    result["digest"] = fingerprint(protocol)
    return result


def intake(protocol, context):
    fields(context, ("mix", "otherTrials", "phase", "signal", "available", "opportunity"))
    check(context["mix"] == "fixed" and context["otherTrials"] == [] and context["available"] is True,
          "Freeze eligible intake before assignment.")
    check(context["phase"] in ("opening", "blocker"), "Invalid phase.")
    ident(context["signal"])
    sha(context["opportunity"])
    if protocol["test"] == "bc":
        plan = dict(mode=protocol["mode"], model=protocol["advisor"], trigger=context["signal"],
                    context=dict(budget=protocol["controls"]["maxSeconds"], phase=context["phase"]))
        check(eligible(plan), "Strategist unavailable for this phase or budget.")
    elif protocol["test"] == "reducer":
        check(context["phase"] == "opening", "Compare timing at intake only.")


def readiness(state, report):
    test = state["protocol"].get("test")
    if test is None:
        return {}
    goal = PRESETS[test][-1]
    ready = report["complete"] and all(arm["matched"] == goal for arm in report["arms"].values())
    return dict(test=test, goalPerArm=goal, readyForReview=ready,
                inconclusive=report["complete"] and not ready, launched=False)


def matched(protocol, row, delivery):
    """Noncompliance stays on the assigned arm and is excluded explicitly."""
    if delivery is None:
        return False
    test = protocol["test"]
    candidate = row["arm"] == "candidate"
    if test == "bc":
        expected = dict(enhancedLead=True, advisor=protocol["advisor"] if candidate else None)
    elif test == "reducer":
        expected = dict(earlyReducer=candidate)
    else:
        expected = dict(targeted=candidate)
    expected["otherTrials"] = []
    return fingerprint(delivery) == fingerprint(expected)
