"""Offline candidate preferences and bounded dependency plans. Nothing is dispatched."""
from collections import defaultdict, deque

from lts_research.config import STRATEGIES, check, choice, fields, selections
from lts_research.lts.targets import SIGNALS, text

PREFER = {
    "quick-wins": "short", "one-proof-away": "last", "counterexample": "witness",
    "finite-certified": "bounded", "lemma-transfer": "transfer", "high-impact": "impact",
    "reuse-close": "reuse",
}
EFFORT = {
    "quick": (15, "stop at the first substantial gap"),
    "focused": (60, "try distinct routes and review the hardest obligation"),
    "persistent": (60, "set a fallback and reconsider a concrete blocker"),
}


CONTEXT_INPUTS = ("owner evidence", "round report")


def missing_inputs(graph, run, owner=None, priority=None):
    missing = list(run["missingInputs"])
    if owner is not None:
        selections(owner, graph.rows, "owner path")
        if "owner evidence" in missing:
            missing.remove("owner evidence")
    if priority is not None:
        selections(priority, SIGNALS, "portfolio preference")
        check(priority, "Empty round priorities.")
        if "round report" in missing:
            missing.remove("round report")
    return missing


def rank(graph, run, assigned=None, owner=None, priority=None):
    """Signals express preferences only. Never change eligibility or the saved strategy."""
    strategy = run["searchStrategy"]
    choice(strategy, STRATEGIES, "strategy")
    if assigned is not None:
        return dict(strategy=strategy, assigned=True, candidates=[graph.explain(assigned)], missing=[])
    missing = missing_inputs(graph, run, owner, priority)
    if missing:
        return dict(strategy=strategy, assigned=False, candidates=[], missing=missing)
    owned = set(owner or [])
    preferences = priority if strategy == "balanced" else [PREFER.get(strategy)]
    candidates = []
    for key, row in graph.rows.items():
        result = graph.explain(key)
        if not result["eligible"]:
            continue
        if strategy == "own-tree-close" and key not in owned:
            continue
        signals = row["signals"]
        if strategy == "balanced":
            score = (min((i for i, pref in enumerate(preferences) if pref in signals),
                         default=len(preferences)), key not in owned)
        else:
            score = (("last" if strategy == "own-tree-close" else preferences[0]) not in signals,)
        candidates.append((score, key, result))
    return dict(strategy=strategy, assigned=False,
                candidates=[item[2] for item in sorted(candidates)], missing=[])


def schedule(questions, team, tokens, seconds, *, exceptional=False, blocker=None):
    """Topological waves with one slot per worker. Hold back review and closeout."""
    for amount in (tokens, seconds):
        check(type(amount) is int and amount > 0, "Invalid budget.")
    reserved = {"review": [tokens // 5, seconds // 5],
                "closeout": [tokens // 10, seconds // 10]}
    check(all(reserved["closeout"]), "Insufficient review and closeout budget.")
    remaining = [tokens - sum(v[0] for v in reserved.values()),
                 seconds - sum(v[1] for v in reserved.values())]
    workers = team["workers"]
    check(team["effectiveLimit"] > 0, "Lead unavailable.")
    tasks, seen, pending, following = {}, set(), {}, defaultdict(list)
    for task in questions:
        fields(task, ("id", "ask", "after", "role", "tokens", "seconds"))
        key = text(task["id"])
        normalized = " ".join(text(task["ask"]).casefold().split())
        check(key not in tasks and normalized not in seen, "Duplicate question.")
        seen.add(normalized)
        role = task["role"]
        choice(role, ("local", "lead", "wiki_scout", "reducer", "lean_formalizer",
                      "search_engineer", "strategist"), "task role")
        if role == "strategist":
            policy = workers.get(role)
            check(policy and policy["status"] == "eligible" and policy.get("moduleRole", "researcher")
                  and (blocker and text(blocker) or exceptional and policy["allowOpeningPlan"]),
                  "Strategist needs an available worker and a concrete blocker or permitted opening.")
        for i, unit in enumerate(("tokens", "seconds")):
            amount = task[unit]
            check(type(amount) is int and amount >= 0 and
                  (unit != "tokens" or (amount == 0) == (role == "local"))
                  and (unit != "seconds" or amount > 0), "Invalid question cost.")
            remaining[i] -= amount
            check(remaining[i] >= 0, "Task would consume review or closeout reserve.")
        tasks[key] = task
    queues = defaultdict(deque)

    def enqueue(key):
        role = tasks[key]["role"]
        worker = workers.get(role, {})
        if role != "local" and (worker.get("status") != "eligible" or worker.get("moduleRole", role) is None):
            role = "lead"
        queues[role].append(key)

    for key, task in tasks.items():
        selections(task["after"], tasks, "dependency")
        pending[key] = len(task["after"])
        if not pending[key]:
            enqueue(key)
        for parent in task["after"]:
            following[parent].append(key)
    waves, depth = [], 0
    while any(queues.values()):
        depth = max(depth, sum(map(len, queues.values())))
        wave = []
        slots = team["effectiveLimit"] - 1
        for role, queue in queues.items():
            if role not in ("lead", "local"):
                if not slots or not queue:
                    continue
                slots -= 1
            for _ in range(len(queue) if role == "local" else min(1, len(queue))):
                key = queue.popleft()
                wave.append(dict(tasks[key], worker=role))
                del pending[key]
        check(wave, "No available workers.")
        waves.append(wave)
        for task in wave:
            for child in following[task["id"]]:
                pending[child] -= 1
                if not pending[child]:
                    enqueue(child)
    check(not pending, "Cyclic questions.")
    return dict(waves=waves, readyPeak=depth, reserve=reserved, unallocated=remaining,
                execution=False, independentReview="pending")


def decompose(graph, key, blocker=None, opening=False):
    """Keep obligations for alternative subtrees separate from the chosen branch."""
    info = graph.explain(key)
    check(info["eligible"], "Ineligible target. Inspect blockedBy before planning.")
    tasks = []

    def add(name, ask, after, role="local", tokens=0, seconds=1):
        tasks.append(dict(id=name, ask=ask, after=after, role=role, tokens=tokens, seconds=seconds))

    add("pin", f"Check source, hypotheses and definitions for {key}", [])
    prerequisites = ["pin"]
    for parent, peers in graph.lineage(key):
        name = "link:" + parent
        add(name, f"Check the implication through {parent}", ["pin"])
        prerequisites.append(name)
        for peer in peers:
            add("peer:" + peer, f"Check the remaining obligation at {peer}", ["pin"])
            prerequisites.append("peer:" + peer)
    for child in info["dependencies"]:
        add("child:" + child, f"Inspect the reduction at {child}", ["pin"])
        prerequisites.append("child:" + child)
    if opening:
        check(blocker is None, "Choose a single escalation reason.")
        check("impact" in graph.rows[key]["signals"], "Opening requires an exceptional target.")
        add("strategy", "Choose an exceptional route", prerequisites, "strategist", 800, 120)
        prerequisites = ["strategy"]
    add("prior", f"Which prior result applies to {key} under its exact hypotheses?",
        prerequisites, "wiki_scout", 400, 60)
    add("gap", f"What is the smallest missing implication for {key}?",
        prerequisites, "reducer", 600, 90)
    after = ["prior", "gap"]
    if blocker is not None:
        add("strategy", "Identify a fallback for " + text(blocker), after, "strategist", 800, 120)
        after = ["strategy"]
    add("feasible", "Do the pinned definitions and imports support this route?",
        after, "lean_formalizer", 400, 60)
    if "bounded" in graph.rows[key]["signals"]:
        add("bounds", "Justify every finite bound before starting search", ["feasible"],
            "search_engineer", 700, 120)
        after = ["bounds"]
    else:
        after = ["feasible"]
    add("result", "Return the exact implication, counterexample or surviving gap", after, "lead", 900, 150)
    return tasks


def brief(task, target, stop):
    """Planning only. A worker would have to open the pinned assumptions first."""
    check(task["worker"] not in ("lead", "local"), "No handoff for deterministic or solo work.")
    return dict(task=task, target=target["id"], revision=target["revision"],
                pin=target["pin"], evidence=target["evidence"], stop=stop,
                instructions="Open the pinned declaration. Check the first failing hypothesis. "
                             "Return exact scope, evidence and remaining gap. No external actions.")


def plan(graph, run, key, tokens, seconds, blocker=None, opening=False):
    mode = run["researchMode"]
    minutes, stop = EFFORT[mode]
    check(not opening or mode == "persistent", "Exceptional opening requires persistent mode.")
    tasks = decompose(graph, key, blocker, opening)
    result = schedule(tasks, run["team"], tokens, min(seconds, minutes * 60),
                      exceptional=opening, blocker=blocker)
    result.update(target=graph.explain(key), runDigest=run["digest"], mode=mode,
                  strategy=run["searchStrategy"], stop=stop, seconds=min(seconds, minutes * 60),
                  tokens=tokens)
    result["briefs"] = [brief(task, result["target"], stop) for wave in result["waves"]
                        for task in wave if task["worker"] not in ("local", "lead")]
    return result
