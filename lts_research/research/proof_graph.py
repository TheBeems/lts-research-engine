"""Dependency calculus for a single pinned root. Descriptive review only."""
from graphlib import TopologicalSorter, CycleError

from lts_research.config import fields, fingerprint, check
from lts_research.research.proof_map import ident, note, sha


def bindings(state):
    check("root" not in state["nodes"], "Legacy node named root. Read the snapshot and rebuild under a new ID.")
    scope = {"root": fingerprint(state["root"])}
    for key, node in state["nodes"].items():
        scope[key] = fingerprint([state["root"], node])
    return scope


def graph_id(state):
    return fingerprint([bindings(state), state.get("routes", {})])


def order(routes):
    edges = {}
    for route in routes.values():
        edges.setdefault(route["parent"], set()).update(route["inputs"])
    try:
        return list(TopologicalSorter(edges).static_order())
    except CycleError:
        check(False, "Circular dependence, including across alternative routes.")


def connect(state, data):
    fields(data, ("id", "parent", "op", "inputs", "output", "bridge", "author"), ("coverage",))
    scopes = bindings(state)
    parent = ident(data["parent"])
    ident(data["author"])
    note(data["bridge"])
    op = data["op"]
    children = data["inputs"]
    check(parent in scopes and scopes[parent] == data["output"], "Wrong conclusion.")
    check(isinstance(children, dict) and children and "root" not in children and
          all(k in scopes and scopes[k] == v for k, v in children.items()), "Wrong premise or assumptions.")
    check(op in ("AND", "OR", "CASES", "IMPLIES", "DEPENDS"), "Unknown dependency.")
    if op == "IMPLIES":
        check(len(children) == 1, "Implication needs one premise.")
    if op == "CASES":
        note(data.get("coverage"))
    else:
        check("coverage" not in data, "Only cases take a coverage argument.")
    routes = state.get("routes", {}) | {ident(data["id"]): data}
    order(routes)
    state["routes"] = routes


def attest(state, data):
    fields(data, ("graph", "kind", "id", "evidence", "reviewer", "decision", "rationale"))
    check(data["graph"] == graph_id(state), "Review the current graph.")
    kind = data["kind"]
    check(kind in ("node", "route"), "Review a specific node or bridge.")
    item = state.get(kind+"s", {}).get(ident(data["id"]))
    check(item and ident(data["reviewer"]) != item["author"], "Independent review required.")
    if kind == "node":
        check(item["status"] == "candidate", "Review a candidate proof.")
    else:
        check(data["id"] not in report(state)["staleRoutes"], "Reconnect stale interfaces first.")
    sha(data["evidence"])
    note(data["rationale"])
    check(data["decision"] in ("accept", "reject"), "Record an explicit decision.")
    state.setdefault("reviews", {})[kind+"/"+data["id"]] = data


def report(state):
    graph = graph_id(state)
    scopes = bindings(state)
    routes = state.get("routes", {})
    reviews = state.get("reviews", {})
    current = {k: v["decision"] for k, v in reviews.items() if v["graph"] == graph}
    complete = {k for k in state["nodes"] if current.get("node/"+k) == "accept"}
    via = {}
    indexed = {}
    stale = []
    for key, r in sorted(routes.items()):
        if r["output"] != scopes[r["parent"]] or any(scopes[k] != v for k, v in r["inputs"].items()):
            stale.append(key)
        elif r["op"] != "DEPENDS" and current.get("route/"+key) == "accept":
            indexed.setdefault(r["parent"], []).append((key, r))
    for parent in order(routes):
        if parent != "root" and state["nodes"][parent]["status"] in ("refuted", "superseded"):
            continue
        for key, r in indexed.get(parent, []):
            satisfied = (k in complete for k in r["inputs"])
            if (any if r["op"] == "OR" else all)(satisfied):
                complete.add(parent)
                via[parent] = key
                break
    return dict(graph=graph, bindings=scopes, staleRoutes=stale, reviews=current, via=via,
                reviewed=sorted(complete), remaining=sorted(set(scopes)-complete),
                rootReviewed="root" in complete, official=None)
