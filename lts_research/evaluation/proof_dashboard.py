"""Summarize paths from the original statement. Never grant proof authority."""
from lts_research.config import check, fields
from lts_research.evaluation.proof_cost import costs
from lts_research.research.proof_graph import graph_id, report
from lts_research.research.proof_links import summary
from lts_research.research.proof_map import note, sha


def receipt(state, data):
    fields(data, ("graph", "source", "artifact", "evidence", "outcome", "scope"))
    check(data["graph"] == graph_id(state), "Pin the current graph.")
    check(data["source"] in ("local-lean", "official-ci"), "Unknown verification channel.")
    check(data["outcome"] in ("pass", "fail", "pending"), "Record the exact verdict.")
    sha(data["artifact"])
    sha(data["evidence"])
    note(data["scope"])
    state.setdefault("receipts", {}).setdefault(data["artifact"], {})[data["source"]] = data


def frontier(state, graph):
    """Each alternative lists outstanding direct inputs and bridge review separately."""
    needed = ["root"] if not graph["rootReviewed"] else []
    seen, leaves, bridges, paths = set(), [], [], []
    by_parent = {}
    for key, route in state.get("routes", {}).items():
        if key not in graph["staleRoutes"] and route["op"] != "DEPENDS":
            by_parent.setdefault(route["parent"], []).append((key, route))
    complete = set(graph["reviewed"])
    while needed:
        parent = needed.pop()
        if parent in seen:
            continue
        seen.add(parent)
        viable = False
        for key, route in sorted(by_parent.get(parent, [])):
            decision = graph["reviews"].get("route/"+key)
            inputs = set(route["inputs"])
            bad = {k for k in inputs if state["nodes"][k]["status"] in ("refuted", "superseded")}
            any_one = route["op"] == "OR"
            blocked = decision == "reject" or bool(bad == inputs if any_one else bad)
            missing = [] if any_one and inputs & complete else sorted(inputs - complete - bad)
            paths.append(dict(route=key, parent=parent, op=route["op"], missing=missing,
                              blocked=blocked, review=decision))
            if not blocked:
                viable = True
                needed.extend(missing)
                if decision != "accept":
                    bridges.append(key)
        if not viable:
            leaves.append(parent)
    return dict(gaps=sorted(leaves), bridges=sorted(bridges), paths=paths)


def dashboard(state):
    graph = report(state)
    work = frontier(state, graph)
    measurements = summary(state)
    return dict(root=state["root"], graph=graph["graph"], rootReviewed=graph["rootReviewed"],
                reviewed=graph["reviewed"], staleRoutes=graph["staleRoutes"], **work,
                outstanding={k: state["nodes"][k] for k in work["gaps"] if k != "root"},
                observations=measurements["observations"], staleLinks=measurements["stale"],
                recordedCosts=costs(state)["total"], recordedReceipts=state.get("receipts", {}),
                official=None, applied=False)
