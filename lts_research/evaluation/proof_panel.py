"""Commit before reveal. The coordinator distributes only the shared brief."""
from lts_research.config import fields, fingerprint, check
from lts_research.evaluation.proof_dashboard import dashboard
from lts_research.research.proof_map import ident, note, sha

ROLES = ("mathematics", "method", "critic")


def brief(state):
    view = dashboard(state)
    gaps = {k: dict(claim=n["claim"], assumptions=n["assumptions"]) for k, n in view["outstanding"].items()}
    if "root" in view["gaps"]:
        gaps["root"] = dict(claim=state["root"]["statement"], assumptions="as stated")
    for key in view["bridges"]:
        r = state["routes"][key]
        gaps["bridge/"+key] = dict(claim=r["bridge"], assumptions=r["inputs"], conclusion=r["parent"],
                                    operation=r["op"], coverage=r.get("coverage"))
    relevant, routes = set(), {}
    for path in view["paths"]:
        route = state["routes"][path["route"]]
        routes[path["route"]] = dict(parent=route["parent"], inputs=route["inputs"],
                                     operation=route["op"], bridge=route["bridge"],
                                     coverage=route.get("coverage"), review=path["review"],
                                     missing=path["missing"], blocked=path["blocked"])
        relevant.update(route["inputs"])
        relevant.add(route["parent"])
    context = {k: dict(claim=n["claim"], assumptions=n["assumptions"])
               for k, n in state["nodes"].items() if k in relevant}
    packet = dict(root=view["root"], graph=view["graph"], gaps=gaps, context=context, routes=routes)
    return dict(packet=packet, digest=fingerprint(packet), roles=list(ROLES))


def panel(state, action, data):
    fields(data, ("digest", "role", "actor", "commitment") if action == "seal" else
           ("digest", "role", "actor", "nonce", "gap", "approach", "obstruction", "test", "impact"))
    info = brief(state)
    role = data["role"]
    actor = ident(data["actor"])
    check(role in ROLES and data["digest"] == info["digest"] and info["packet"]["gaps"],
          "Choose the current nonempty brief and a panel role.")
    frozen = state.setdefault("panel", dict(seals={}, replies={}))
    seals, replies = frozen["seals"], frozen["replies"]
    if action == "seal":
        check(role not in seals and actor not in {s["actor"] for s in seals.values()},
              "One independent assessment per reviewer and role.")
        sha(data["commitment"])
        seals[role] = data
        return
    check(len(seals) == len(ROLES) and role not in replies, "Freeze all assessments before revealing.")
    check(actor == seals[role]["actor"] and fingerprint(data) == seals[role]["commitment"],
          "Report does not match the frozen assessment.")
    sha(data["nonce"])
    check(data["gap"] in info["packet"]["gaps"], "Select a reachable gap.")
    for key in ("approach", "obstruction", "test", "impact"):
        note(data[key])
    replies[role] = {k: v for k, v in data.items() if k != "nonce"}


def compare(state):
    frozen = state.get("panel", dict(seals={}, replies={}))
    replies = frozen["replies"]
    complete = len(replies) == len(ROLES)
    groups = {}
    if complete:
        for role in ROLES:
            groups.setdefault(replies[role]["gap"], []).append(role)
    return dict(sealed=len(frozen["seals"]), revealed=len(replies), complete=complete,
                byGap=groups, disagreement=len(groups) > 1 if complete else None,
                assessments=replies if complete else None, selected=None)
