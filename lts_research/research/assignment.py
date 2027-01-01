"""One trusted host stream per lead. Commands never start a model or execute returned text."""
from argparse import ArgumentParser
from pathlib import Path
from time import time

from lts_research.research import prepare
from lts_research.lts import screen
from lts_research.config import check, fields, fingerprint
from lts_research.ledger import canonical, digest
from lts_research.lts.targets import missing_inputs
from lts_research.project import local
from lts_research.skills.skill_files import METHODS
from lts_research.lts.targets import Graph, text


def resolve(graph, assigned):
    if not assigned or assigned in graph.rows:
        return assigned
    hits = [key for key, row in graph.rows.items()
            if assigned in (".".join(key.split("/")[1:]), screen.contribution_path(key), row["declaration"])]
    check(len(hits) == 1, "Missing or ambiguous assignment. Supply the exact path.")
    return hits[0]


def save_input(root, name, data):
    raw = canonical(data)
    path = local(root, "workspace/"+name+"-"+digest(raw)+".json")
    if not path.exists():
        with path.open("xb") as out:
            out.write(raw)
    check(path.read_bytes() == raw, "Saved evidence changed.")
    return str(path)


def tree_test(graph, key):
    """Falsify the suggestion that this is the only open obligation on the pinned path."""
    if key.startswith("statements/"):
        return dict(hypothesis="The original has one unambiguous interpretation in Mathlib.",
                    testedSiblings=0, unresolved=[], scope="first statement", outcome="translation-needed",
                    nextTest="Check quantifiers, conventions and boundary cases against the full source.",
                    verified=False)
    focus = graph.explain(key)
    others = [s for _, siblings in graph.lineage(key) for s in siblings]
    unresolved = []
    for sibling in others:
        entry = graph.explain(sibling)
        if entry["progress"] != "proved" or graph.problems[sibling]:
            unresolved.append(sibling)
    unresolved.extend(k for k in focus["dependencies"] if graph.rows[k]["status"] != "proved" or graph.problems[k])
    return dict(hypothesis="This path has no other unresolved obligations.",
                testedSiblings=len(others), unresolved=unresolved, scope="pinned metadata only",
                outcome="inspect-other-obligations" if unresolved else "no-other-gap-found",
                nextTest="Verify the parent implication and every sibling in source." if others else
                         "Check the exact assumptions against the first proposed witness or lemma.",
                verified=False)


def pool_for(graph, run, assigned, packet):
    """Respect a fixed target or the supplied evidence order without rescoring."""
    if assigned is not None:
        return dict(candidates=[graph.explain(assigned)], missing=[])
    order = packet.get("candidateOrder", list(packet["inventories"]))
    check(isinstance(order, list) and all(isinstance(k, str) for k in order)
          and len(set(order)) == len(order) and set(order) == set(packet["inventories"]) <= graph.rows.keys(),
          "Invalid screened candidate order.")
    if "candidateOrder" in packet:
        check(1 <= len(order) <= 5 and type(packet.get("poolSize")) is int and packet["poolSize"] >= len(order),
              "Invalid screened pool size.")
    missing = missing_inputs(graph, run, **packet.get("context", {}))
    rows = [graph.explain(k) for k in order]
    return dict(candidates=[r for r in rows if r["eligible"]], missing=missing)


def choose(root, run, assigned, packet):
    fields(packet, ("snapshot", "inventories", "assumptions", "main", "desk", "observedAt"),
           ("context", "candidateOrder", "poolSize", "researchOnly", "deskOnly", "wikiAdvisory", "protocolReporting", "observedMain", "scopeReceipt"))
    check(type(packet.get("researchOnly", False)) is bool, "Invalid private evidence marker.")
    from lts_research.lts.desk_only_mode import packet_marker
    packet_marker(packet, assigned)
    graph = Graph(packet["snapshot"])
    pin = fingerprint(packet["snapshot"])
    check(graph.complete and screen.sha(packet["main"]) == graph.revision,
          "Use complete pages at the current main revision.")
    check(0 <= time()-packet["observedAt"] <= 300, "Refresh stale upstream and desk evidence.")
    key = resolve(graph, assigned)
    context = packet.get("context", {})
    fields(context, (), ("owner", "priority"))
    pool = pool_for(graph, run, key, packet)
    check(not pool["missing"], "Supply missing context evidence.")
    path = save_input(root, "target", dict(snapshot=packet["snapshot"], sha256=pin))
    rejected = []
    for info in [c for c in pool["candidates"] if assigned or c["progress"] == "open"][:5]:
        name = info["id"]
        evidence = packet["inventories"].get(name)
        if not evidence:
            rejected.append(dict(target=name, reasons=["missing-inventory"]))
            continue
        result = screen.evaluate(graph, name, pin, evidence, strategy=run["searchStrategy"])
        # An empty list of desk matches is distinct from an absent or incomplete desk check.
        desk = packet["desk"].get(name, {})
        if desk.get("revision") != graph.revision or desk.get("complete") is not True or desk.get("matches") != []:
            result["eligible"] = False
            result["reasons"].append("desk-review-required")
        if graph.rows[name]["status"] != "open":
            result["eligible"] = False
            result["reasons"].append("not-open")
        if not result["eligible"]:
            ref = screen.record(root, run, graph, name, pin, result)
            rejected.append(dict(target=name, reasons=result["reasons"], attempt=ref))
            continue
        assumptions = text(packet["assumptions"].get(name))
        inventory = save_input(root, "inventory", evidence)
        decision = dict(target=name, snapshot=path, inventory=inventory)
        return decision, dict(rejected=rejected, assumptions=assumptions, screen=result,
                              pool=packet.get("poolSize", len(pool["candidates"])),
                              desk=fingerprint(desk), firstTest=tree_test(graph, name))
    return None, dict(rejected=rejected, pool=len(pool["candidates"]), action="close-screening-stop")


def brief(root, run, decision, report):
    parser = ArgumentParser()
    prepare.options(parser)
    args = parser.parse_args(["--assumptions="+report["assumptions"], "--source-role=scout", "--skill=auto"])
    args.project, args.snapshot, args.id = root, Path(decision["snapshot"]), decision["target"]
    result = prepare.prepare(args, run)
    guide = result["guide"]
    method = METHODS[guide["skill"]] if guide else None
    return dict(report, method=method, guide=guide, prior=result["history"], target=args.id, pin=result["pin"],
                action="Compare the exact source, prior work and lemmas. Test the first unresolved obligation.")
