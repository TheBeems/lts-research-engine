"""Offline reconstruction from explicitly supplied historical extracts."""
from lts_research.config import check, fields, fingerprint
from lts_research.research.proof_graph import bindings
from lts_research.research.proof_map import change, ident, note, sha

SOURCES = ("vault", "wiki", "paper", "lean", "review", "pr")
KINDS = ("lemma", "family", "witness", "obstruction", "counterexample", "gap")


def reconstruct(state, data):
    fields(data, ("root", "sources", "routes"))
    check(data["root"] == state["root"], "Manifest target, statement or revision changed.")
    check(not state["nodes"] and "archive" not in state, "Use an empty map for reconstruction.")
    check(isinstance(data["sources"], list) and 0 < len(data["sources"]) <= 512, "Bound the source set.")
    check(isinstance(data["routes"], list), "Supply a list of proposed routes.")
    archive = {}
    seen = {}
    for source in data["sources"]:
        fields(source, ("sha256", "extract"))
        row = source["extract"]
        fields(row, ("root", "type", "ref", "revision", "id", "claim", "assumptions", "kind", "finding"))
        key = sha(source["sha256"])
        check(key == fingerprint(row) and key not in archive, "Changed or duplicate extract.")
        check(row["root"] == fingerprint(state["root"]), "Wrong theorem binding.")
        check(row["type"] in SOURCES and row["kind"] in KINDS, "Unknown historical source or content.")
        for field in ("ref", "revision", "finding"):
            note(row[field])
        node_id = ident(row["id"])
        identity = (row["type"], row["ref"], row["revision"], node_id)
        check(identity not in seen, "Conflicting records at a single source locator.")
        seen[identity] = key
        # Even a reported proof only seeds an open question.
        node = dict(id=node_id, claim=row["claim"], assumptions=row["assumptions"],
                    status="open", author="archive")
        check(state["nodes"].get(node_id, node) == node, "Split incompatible scopes before import.")
        change(state, "node", node, None)
        archive[key] = row
    scopes = bindings(state)
    for route in data["routes"]:
        fields(route, ("id", "parent", "op", "children", "bridge", "author"), ("coverage",))
        children = route["children"]
        check(isinstance(children, list) and all(ident(k) in state["nodes"] for k in children)
              and len(children) == len(set(children)), "Use distinct existing inputs.")
        check(ident(route["parent"]) in scopes and ident(route["id"]) not in state.get("routes", {}),
              "Unknown parent or duplicate route.")
        proposal = {k: v for k, v in route.items() if k != "children"}
        proposal.update(output=scopes[route["parent"]], inputs={k: scopes[k] for k in children})
        change(state, "route", proposal, None)
    state["archive"] = dict(manifest=fingerprint(data), sources=archive, bindings=scopes)


def inventory(state):
    recorded = state["archive"]
    current = bindings(state)
    by_node = {}
    for key, row in recorded["sources"].items():
        node = row["id"]
        entry = by_node.setdefault(node, dict(stale=current.get(node) != recorded["bindings"][node],
                                              kinds=[], sources=[]))
        entry["sources"].append(key)
        entry["kinds"].append(row["kind"])
    return dict(manifest=recorded["manifest"], byNode=by_node, verified=False)
