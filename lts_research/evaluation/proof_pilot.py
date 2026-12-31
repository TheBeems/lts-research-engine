"""Offline work plan. No clock, host control, provider or formalizer calls."""
from lts_research.config import check, fields, fingerprint
from lts_research.research.proof_map import ident, note, sha
from lts_research.evaluation.proof_panel import compare, brief


def positive(n):
    check(type(n) is int and n > 0, "Use positive integer limits.")
    return n


def create(state, data):
    fields(data, ("digest", "gap", "why", "lead", "workers", "reviewer", "capacity",
                  "now", "deadline", "budget", "reserve", "stop"))
    panel = compare(state)
    check("pilot" not in state and panel["complete"] and data["digest"] == brief(state)["digest"],
          "Require a fresh complete panel.")
    check(data["gap"] in panel["byGap"], "Choose an assessed gap.")
    note(data["why"])
    workers = data["workers"]
    check(isinstance(workers, list) and 2 <= len(workers) <= 3 and
          len(workers)+2 <= positive(data["capacity"]), "Reserve lead and independent reviewer slots.")
    check(data["stop"] is False and positive(data["now"]) < positive(data["deadline"]),
          "Stopped or out of time.")
    available = positive(data["budget"])-positive(data["reserve"])
    actors = [ident(data["lead"]), ident(data["reviewer"])]
    methods = set()
    for row in workers:
        fields(row, ("actor", "method", "deliverable", "limit"))
        actors.append(ident(row["actor"]))
        methods.add(note(row["method"]).strip().casefold())
        note(row["deliverable"])
        available -= positive(row["limit"])
    check(len(set(actors)) == len(actors) and len(methods) == len(workers), "Separate actors and methods.")
    authors = {r["author"] for group in ("nodes", "routes") for r in state.get(group, {}).values()}
    check(data["reviewer"] not in authors | {r["actor"] for r in panel["assessments"].values()},
          "Reserve a fresh adversarial reviewer.")
    check(available > 0, "Reserve budget for synthesis and review.")
    state["pilot"] = dict(plan=data, stage="first", spent=0, now=data["now"], drafts=[])


def advance(state, action, data):
    if action == "plan":
        return create(state, data)
    pilot = state["pilot"]
    plan = pilot["plan"]
    check(pilot["stage"] in ("first", "second", "challenge"), "Pilot already closed.")
    if action == "halt":
        fields(data, ("reason",))
        pilot.update(stage="halted", reason=note(data["reason"]))
        return
    common = ("now", "spent", "stop", "actor")
    if action == "synthesize":
        fields(data, (*common, "inputs", "structure", "witnesses", "compatibility", "argument", "gaps"),
               ("previous",))
    else:
        fields(data, (*common, "draft", "attack", "evidence", "verdict"))
    check(type(data["stop"]) is bool and type(data["spent"]) is int and data["spent"] >= pilot["spent"]
          and positive(data["now"]) >= pilot["now"], "Use monotone cumulative readings.")
    pilot.update(now=data["now"], spent=data["spent"])
    if data["stop"] or data["now"] >= plan["deadline"] or data["spent"] >= plan["budget"]:
        pilot.update(stage="halted", reason="stop or limit")
        return
    if action == "synthesize":
        check(pilot["stage"] in ("first", "second") and data["actor"] == plan["lead"], "Expected lead synthesis.")
        expected = pilot["drafts"][-1]["digest"] if pilot["drafts"] else None
        check(data.get("previous") == expected, "Pin the preceding synthesis.")
        if data["spent"] > plan["budget"]-plan["reserve"]:
            pilot.update(stage="halted", reason="review reserve")
            return
        inputs = data["inputs"]
        fields(inputs, tuple(r["actor"] for r in plan["workers"]))
        check(len({sha(x) for x in inputs.values()}) == len(inputs), "Pin distinct route reports.")
        for key in ("structure", "witnesses", "compatibility", "argument"):
            note(data[key])
        check(isinstance(data["gaps"], list), "List remaining gaps.")
        for gap in data["gaps"]:
            note(gap)
        pilot["drafts"].append(dict(digest=fingerprint(data), report=data))
        pilot["stage"] = "second" if len(pilot["drafts"]) == 1 else "challenge"
        return
    check(pilot["stage"] == "challenge" and data["actor"] == plan["reviewer"] and
          data["draft"] == pilot["drafts"][-1]["digest"], "Require fresh review of final composition.")
    note(data["attack"])
    sha(data["evidence"])
    check(data["verdict"] in ("refuted", "gap", "survived"), "Invalid challenge result.")
    pilot["review"] = data
    ready = data["verdict"] == "survived" and not pilot["drafts"][-1]["report"]["gaps"]
    pilot["stage"] = "formalization-candidate" if ready else "revise"


def status(state):
    return dict(pilot=state.get("pilot"), launched=False, verified=False)
