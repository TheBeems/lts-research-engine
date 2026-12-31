"""One trusted host stream per lead. Commands never start a model or execute returned text."""
from argparse import ArgumentParser
from pathlib import Path
from time import time

from lts_research.research import meter, prepare, sessions
from lts_research import onboarding
from lts_research.lts import screen
from lts_research.config import check, fields, fingerprint, parse
from lts_research.ledger import canonical, digest
from lts_research.research.planning import rank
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
    pool = rank(graph, run, assigned, **packet.get("context", {}))
    if "candidateOrder" in packet and assigned is None:
        order = packet["candidateOrder"]
        allowed = {row["id"]: row for row in pool["candidates"] if row["progress"] == "open"}
        check(isinstance(order, list) and 1 <= len(order) <= 5 and len(set(order)) == len(order)
              and set(order) == set(packet["inventories"]) <= graph.rows.keys()
              and type(packet.get("poolSize")) is int and packet["poolSize"] >= len(order),
              "Invalid screened candidate order.")
        pool["candidates"] = [allowed[name] for name in order if name in allowed]
    return pool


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
    check(not pool["missing"], "Supply missing ranking evidence.")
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


def authorized(req, data, now):
    check(req["authorized"] is True and req["meterConnected"] is True,
          "Require a research assignment and a scoped, interruptible host event feed.")
    check(req["protocolChecked"] is True, "Check the current protocol and Wiki guide.")
    check(not data["privateAutoPR"] or req.get("archiveAuthorized") is True,
          "Automatic private archive PR needs explicit authority.")
    check(req.get("freshThread") is True or "counterBaseline" in req["host"] or req.get("resume"),
          "Bind a fresh lead or include its exact previous counters.")
    p = data["policy"]
    budget = min(p["tokens"], sessions.positive(req.get("tokens", p["tokens"])))
    seconds = min(p["seconds"], sessions.positive(req.get("seconds", p["seconds"])))
    reserve = max(p["reserve"], sessions.balance(req.get("reserve", p["reserve"])))
    limit = min(data["limit"], sessions.positive(req.get("limit", data["limit"])))
    check(0 <= now-req["measuredAt"] <= 120, "Obtain a fresh weekly balance.")
    return dict(authorized=True, host=req["host"], tokens=budget, seconds=seconds, limit=limit,
                reserve=reserve, balance=req["balance"], leadTokens=req.get("leadTokens", budget//2))


def serve(root, db, data, stream, emit):
    """A trusted controller supplies measurements and primary evidence. No model-written event files."""
    first = stream.readline()
    check(first, "Connect the host before the first turn.")
    hello = parse(first)
    now = time()
    req = authorized(hello, data, now)
    run = db.bind({})
    check(data["policy"]["tokens"] and req["tokens"] <= data["policy"]["tokens"], "Check project budget.")
    active = onboarding.last(root)
    assigned = data["target"]
    if "resume" in hello:
        check(active and not active["closed"] and hello["resume"] == active["id"],
              "No matching open session. A resume request cannot start a new round.")
    if active and not active["closed"]:
        effective = sessions.opening(run, req, now, True)
        check(not active.get("periodic") and hello.get("resume") == active["id"] and active["lead"] == req["host"]["thread"]
              and active["digest"] == run["digest"] and active["deadline"] > now
              and active["model"] == req["host"]["model"] and active["effort"] == req["host"]["effort"]
              and active["tokens"] <= req["tokens"] and active["limit"] <= effective["limit"]
              and active["deadline"] <= effective["deadline"] and active["leadTokens"] <= req["leadTokens"]
              and active["reserve"] >= req["reserve"] and req["balance"] > active["reserve"]
              and (assigned in (None, active["target"]) or
                   active["target"] and assigned == ".".join(active["target"].split("/")[1:]))
              and not active.get("transportLost"),
              "Reconcile the current session, host and target. Do not start a replacement.")
        meter.guard(active)
        state = sessions.report(active)
        emit(dict(resumed=True, state=state))
    elif assigned:
        check("evidence" in hello, "Resolve the exact assignment and provide its current evidence.")
        sessions.opening(run, req, now, True)
        decision, result = choose(root, run, assigned, hello["evidence"])
        if not decision:
            emit(dict(result, usage=None))
            return 2
        state = sessions.transition(db, root, "start", req | decision)
        emit(dict(state=state, research=brief(root, run, decision, result)))
    else:
        state = sessions.transition(db, root, "discover", req)
        emit(dict(state=state, action="Meter discovery. Supply the full pinned pool and screened inventories."))
    sid = state["session"]
    for raw in stream:
        packet = parse(raw)
        if "method" in packet:
            if meter.notification(packet) is None:
                continue
            receipt = sessions.transition(db, root, "meter", dict(session=sid, event=packet))
            if time() >= state["deadline"]:
                receipt["stop"] = True
            emit(receipt)
            continue
        check(packet["session"] == sid and packet.get("drained") is True, "Confirm the drained session.")
        if packet["action"] == "close":
            close = dict(session=sid, balance=packet["balance"], finalTurn=packet.get("finalTurn"), usage=None)
            if "archive" in packet:
                close["archive"] = packet["archive"]
            emit(sessions.transition(db, root, "close", close))
            return 0
        check(packet["action"] == "select" and state["target"] is None, "Unexpected host operation.")
        current = onboarding.last(root)
        check(current["id"] == sid and not current["closed"] and current["digest"] == db.bind({})["digest"]
              and time() < current["deadline"] and 0 <= time()-packet["measuredAt"] <= 120
              and sessions.balance(packet["balance"]) > current["reserve"], "Refresh budget and session status.")
        meter.guard(current)
        check(meter.settle(current, None, packet["finalTurn"]) is not None
              and current["meter"]["status"] == "completed", "Drain discovery before screening.")
        decision, result = choose(root, run, None, packet["evidence"])
        if not decision:
            emit(result)
            continue
        state = sessions.transition(db, root, "select", decision | dict(session=sid, balance=packet["balance"],
                                                                       finalTurn=packet["finalTurn"]))
        emit(dict(state=state, research=brief(root, run, decision, result)))
    emit(dict(session=sid, status="interrupted", action="Reconcile the open session. Preserve unknown costs."))
    return 2
