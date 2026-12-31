"""A deterministic paired trial. No provider, agent or official verification is invoked."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from lts_research.lts.catalogue import Catalogue
from lts_research.config import fingerprint, schemas
from tools.studies.holdout import COUNT, assess, snapshot, solve
from lts_research.ledger import canonical, digest, require
from lts_research.lts.reads import Reads
from lts_research.research.research import Review, draft, experiment
from lts_research.lts.search import Search
from lts_research.research.scheduler import simulate
from lts_research.lts.search_cli import tools
from lts_research.store import Store
from lts_research.lts.targets import Graph
from lts_research.memory.vault import actor, archive, target
from lts_research.lts.verification import replay
from tools.studies.verification_bench import proof
from tools.studies.trials import Payloads

TEAMS = ("solo", "balanced", "advanced")
ARMS = ("full", "adaptive")
BUDGET = dict(tokens=30000, seconds=1200)
SKILL = "template/finite-certificates"


def settings(db, team):
    return db.bind(dict(teamId=team, profileId="deep-research", researchMode="focused",
                        searchStrategy="finite-certified"))


def page_for(graph, run, arm, reads, key):
    rows = [dict(id=k, decl=r["declaration"], text=r["statement"], source=r["evidence"],
                 status=r["status"], record=r) for k, r in graph.rows.items()]
    src = Catalogue(graph.revision, rows)
    policy = dict(run["permissions"], output=arm)
    client = Search(src, dict(run, permissions=policy, moduleDigest=fingerprint(policy)),
                    "scout", "synthetic", reads)
    page = client.call("search", dict(query="family"))
    require(page["total"] == 5 and not page["more"], "Partial page.")
    if arm == "full":
        row = next(r["record"] for r in page["rows"] if r["id"] == key)
        return row, page, None
    require(key in [r[0] for r in page["rows"]], "Target absent.")
    detail = client.call("detail", dict(id=key))
    return detail["item"]["record"], page, detail


def recover(path, run, row, pin, test):
    current = target(row, pin, "positive x through upper inclusive")
    facts = dict(mechanism=test["stopped"], scope=current["assumptions"], falsifier=test["falsifier"],
                 observedBreak=test["obligation"], survives=test["survives"], nextTest=test["active"],
                 evidence=row["evidence"], level="primary_only", brief=test["prediction"],
                 unresolved=[test["obligation"]])
    data = canonical(row)
    owner = actor(run, "author", "lead", "check-domain")
    entry = dict(v=1, target=current, actor=owner, artifact=digest(data), facts=facts,
                 usage=dict(input=None, output=None, cached=None))
    mode = run["permissions"]["storage"]
    with archive(path, mode, create=True) as db:
        ref = db.append(entry, data)
    with archive(path, mode) as db:
        result = db.resume(ref, current)
        require(result["first"] == facts["observedBreak"] and db.blob(result["artifact"]) == data,
                "Incomplete checkpoint.")
        return result


def trial(i, team, arm, out):
    start = perf_counter_ns()
    doc = snapshot(i)
    graph = Graph(doc)
    key = f"catalogue/holdout_{i}"
    expected = graph.open(key)
    events = Counter()
    label = team+"."+arm+"."

    def charge(role, kind, value):
        out.add(label+role+"."+kind, value)
        events[role+"."+kind] += 1

    with TemporaryDirectory() as tmp, Store(Path(tmp)/"settings") as store, Reads() as reads:
        run = settings(store, team)
        tool_start = perf_counter_ns()
        row, page, detail = page_for(graph, run, arm, reads, key)
        retrieval = perf_counter_ns()-tool_start
        require(row == expected, "Lost exact target.")
        case = dict(route="omit the upper endpoint", rival="enumerate the closed interval",
                    prediction="a boundary witness could be missed", test="check both endpoints",
                    stop="stop if a legal input is absent", survives="interior values",
                    lostAssumption="include the upper endpoint")
        test = experiment(graph, key, case, run["permissions"], skill=SKILL)
        first = perf_counter_ns()-start
        require(test["issue"] == "lostAssumption", "Boundary omission missed.")
        checkpoint = recover(Path(tmp)/"vault", run, row, fingerprint(doc), test)
        plan = simulate(graph, run, key, **BUDGET)
        require(plan["ledger"]["complete"] and not plan["active"] and plan["official"] is None,
                "Unsettled plan.")
        workers = {x["task"]: x["role"] for x in plan["actions"]}
        scout = workers["prior"]
        charge(scout, "schema", tools(True))
        charge(scout, "output", dict(query="family"))
        if detail:
            charge(scout, "output", dict(id=key))
        charge(scout, "input", page)
        if detail:
            charge(scout, "expansion", detail)
        charge("lead", "input", checkpoint)
        reviewer = None
        if "review" in workers:
            reviewer = Review(row, "independent", "author")
            charge("proof_reviewer", "input", reviewer.original)
            charge("proof_reviewer", "schema", schemas(run["permissions"], "reviewer"))
            reviewer.derive("Check both endpoints and every included and omitted integer.")
            charge("proof_reviewer", "output", reviewer.requirements)
        investigations = []
        # One controlled cancellation per six problems. Include its replacement and discarded work.
        retry = i % 6 == 0
        extra_seconds = extra_queue = 0
        if retry:
            cancelled = simulate(graph, run, key, cancel="gap", **BUDGET)
            require(cancelled["ledger"]["cancelled"] == 1 and not cancelled["active"],
                    "Cancellation lost.")
            extra_seconds = cancelled["elapsed"]
            extra_queue = sum(cancelled["queueSeconds"].values())
            for task in cancelled["actions"]:
                role = task["role"]
                investigations.append((row["pin"], task["task"]))
                module = run["team"]["workers"][role]["moduleRole"]
                charge(role, "discarded", dict(task=task["task"], source=page if arm == "full" else row,
                                               schemas=schemas(run["permissions"], module)))
                charge(role, "discardedOutput", dict(
                    status="cancelled" if task["task"] == "gap" else "unused"))
        # Every active worker sees the full exact row. Only the reference forwards all other hits.
        for task in plan["actions"]:
            role, name = task["role"], task["task"]
            if name == "review":
                continue
            investigations.append((row["pin"], name))
            if name != "prior":
                charge(role, "handoff", dict(task=name, source=page if arm == "full" else row))
            module = run["team"]["workers"][role]["moduleRole"]
            charge(role, "input", dict(task=name, target=key, schemas=schemas(run["permissions"], module)))
            if name == "gap":
                charge(role, "input", test)
            if name != "result":
                handoff = dict(task=name, pin=row["pin"], obligation=checkpoint["first"])
                charge(role, "output", handoff)
                if role != "lead":
                    charge("lead", "input", handoff)
        require(plan["elapsed"]+extra_seconds <= BUDGET["seconds"], "Time cap exceeded.")
        answer = solve(row)
        charge("lead", "output", answer)
        if reviewer:
            inspected = reviewer.show(draft(row, "-- "+canonical(answer).decode()))
            require(inspected["independentReview"] == "pending", "False review.")
            charge("proof_reviewer", "handoff", inspected)
            charge("proof_reviewer", "output", dict(review="pending"))
        event = proof(verdict="rejected", message="Demo.lean:5:4 expected Nat")
        roles = dict(reader="ci_reader", author="author", reviewer="independent") if team != "solo" else {}
        verdict = replay(dict(scope=event["scope"], events=[event, event]), **roles)
        require(verdict["verdict"] == "rejected" and verdict["rootClosure"] == "unconfirmed"
                and len(verdict["briefs"]) == int(bool(roles)), "Wrong historical report.")
        charge("lead", "input", event)
        for brief in verdict["briefs"]:
            charge("ci_reader", "handoff", brief)
            charge("ci_reader", "output", dict(verdict="rejected", scope=brief["scope"]))
        charge("lead", "output", dict(scope=verdict["scope"], verdict=verdict["verdict"],
                                      independent="pending", official=None))
        fetches = reads.fetches
    elapsed = perf_counter_ns()-start
    # Uniform external deterministic scoring. Neither the team nor the arm is a scorer input.
    scoring = perf_counter_ns()
    correct = assess(expected, answer)
    detected = not assess(expected, dict(answer, values=answer["values"][:-1]))
    return dict(correct=correct, detected=detected, review=int(bool(reviewer)), retry=int(retry),
                investigations=len(investigations), duplicates=len(investigations)-len(set(investigations)),
                elapsed=elapsed, first=first, retrieval=retrieval, scoring=perf_counter_ns()-scoring, events=events,
                fetches=fetches, peak=plan["peakAgents"], schedule=plan["elapsed"]+extra_seconds,
                useful=plan["firstUseful"]+extra_seconds, queue=extra_queue+sum(plan["queueSeconds"].values()))


def paired(encode=None):
    out = Payloads(encode)
    groups = {f"{t}.{a}": [] for t in TEAMS for a in ARMS}
    for i in range(COUNT):
        order = TEAMS[i % 3:]+TEAMS[:i % 3]
        for j, team in enumerate(order):
            for arm in (ARMS if (i+j) % 2 == 0 else ARMS[::-1]):
                before = out.costs.total()
                result = trial(i, team, arm, out)
                key = team+"."+arm
                if encode is not None:
                    used = out.costs.total()-before
                    require(0 < used <= BUDGET["tokens"], "Trial exceeds token cap.")
                    out.trial_costs.setdefault(key, []).append(used)
                groups[key].append(result)
    return out, groups
