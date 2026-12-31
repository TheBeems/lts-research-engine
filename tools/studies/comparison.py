"""Pre-register matched, disjoint roots. Descriptive offline replay only."""
from math import isfinite
from random import Random
import re

from lts_research.config import STRATEGIES, check, fields, fingerprint, requirements
from lts_research.evaluation.decisions import enabled
from lts_research.lts.targets import path_parts, text
from lts_research.lts.verification import Outcomes, SOURCES, Scope, positive

FLOOR = 30
TEAMS = ("legacy", "solo", "balanced", "advanced")


def observer(db):
    run = db.bind({})
    check(enabled(run) and run["permissions"]["learning"] == "observe", "Select Observe with Vault storage.")
    return run


def register(db, spec, created):
    fields(spec, ("experiment", "axis", "strategies", "engine", "baseline", "seed", "start", "cutoff",
                  "tokenCap", "secondsCap", "blocks"))
    run = observer(db)
    text(spec["experiment"])
    for key in ("seed", "start", "cutoff", "tokenCap", "secondsCap"):
        check(positive(spec[key]), "Invalid seed, window or caps.")
    check(positive(created) and created < spec["start"], "Register before the first round.")
    check(spec["secondsCap"] <= 3600 and spec["start"]+spec["secondsCap"] <= spec["cutoff"],
          "Invalid research or outcome window.")
    strategies = spec["strategies"]
    check(isinstance(strategies, list) and all(s in STRATEGIES for s in strategies)
          and len(set(strategies)) == len(strategies), "Choose distinct search strategies.")
    check(not any(requirements(s, run["permissions"]) for s in strategies), "Missing strategy inputs.")
    if spec["axis"] == "team":
        arms = TEAMS
        check(len(strategies) == 1, "Fix the search strategy across teams.")
    else:
        check(spec["axis"] == "strategy" and len(strategies) >= 2, "Choose at least two strategies.")
        check(spec["baseline"] in strategies, "Choose a registered baseline strategy.")
        arms = strategies
    teams = {arm: db.get("team", arm)["digest"] for arm in TEAMS[1:]} if spec["axis"] == "team" else {
        run["teamId"]: run["teamDigest"]}
    text(spec["baseline"])
    text(spec["engine"])
    blocks = spec["blocks"]
    check(isinstance(blocks, list) and len(blocks) >= 10, "Require ten matched blocks or more.")
    rng = Random(spec["seed"])
    assigned, roots, constructions = [], set(), set()
    for block in blocks:
        fields(block, ("family", "cases"))
        family = text(block["family"])
        cases = block["cases"]
        check(isinstance(cases, list) and len(cases) == len(arms), "One distinct root per arm and block.")
        order = list(arms)
        rng.shuffle(order)
        for arm, case in zip(order, cases):
            fields(case, ("root", "construction", "revision"))
            parts = path_parts(case["root"])
            root = parts[1].casefold()
            construction = text(case["construction"]).strip().casefold()
            check(len(parts) == 2 and not re.search(r"\.(r|h)\d+(\.|$)", root)
                  and root not in roots and construction not in constructions,
                  "Repeated root, subgoal or construction.")
            text(case["revision"])
            roots.add(root)
            constructions.add(construction)
            build = spec["baseline"] if spec["axis"] == "team" and arm == "legacy" else spec["engine"]
            team = arm if spec["axis"] == "team" else run["teamId"]
            strategy = strategies[0] if spec["axis"] == "team" else arm
            configuration = dict(build=build, mode=run["researchMode"], strategy=strategy,
                                 modules=run["moduleDigest"], team=teams.get(team, team))
            assigned.append(dict(case, family=family, arm=arm, configuration=configuration))
    return dict(v=1, created=created, spec=spec, assignments=assigned, teams=teams,
                profile=run["profileDigest"], reserve=FLOOR,
                stop="earliest of protocol stop, duplicate, decisive outcome, budget cap, weekly floor or cutoff",
                modules=run["moduleDigest"], mode=run["researchMode"], arms=list(arms))


def score(row, assignment, spec, as_of):
    fields(row, ("root", "arm", "revision", "configuration", "started", "seconds", "allowance", "tokens",
                 "firstUseful", "minimumBalance", "duplicate", "corrections", "scope", "receipts"))
    check(all(assignment[k] == row[k] for k in ("arm", "revision", "root", "configuration")), "Assignment changed.")
    start, cutoff = row["started"], spec["cutoff"]
    check(positive(start) and spec["start"] <= start <= min(as_of, cutoff), "Outside study window.")
    check(type(row["duplicate"]) is bool, "Invalid duplicate flag.")
    for key in ("seconds", "allowance", "tokens", "firstUseful", "minimumBalance", "corrections"):
        x = row[key]
        check(x is None or (type(x) in (float, int) and 0 <= x <= 2**53 and isfinite(x)), "Invalid cost.")
    seconds, first = row["seconds"], row["firstUseful"]
    check(seconds is None or start + seconds <= as_of, "Round has not finished yet.")
    check(first is None or (seconds is not None and first <= seconds), "Invalid first finding time.")
    check(all(row[k] is None or type(row[k]) is int for k in ("tokens", "corrections"))
          and all(row[k] is None or row[k] <= 100 for k in ("allowance", "minimumBalance")), "Invalid counters.")
    over = (row["minimumBalance"] is not None and row["minimumBalance"] < FLOOR
            or seconds is not None and (seconds > spec["secondsCap"] or start + seconds > cutoff)
            or row["tokens"] is not None and row["tokens"] > spec["tokenCap"])
    return dict(row, over=over, **evidence(row, start, cutoff, as_of))


def evidence(row, start, cutoff, as_of):
    if row["scope"] is not None:
        fields(row["scope"], ("repository", "pr", "path", "head"))
    scope = Scope(**row["scope"]) if row["scope"] is not None else None
    ledger = Outcomes(scope) if scope else None
    root = row["root"].split("/")[1]
    if scope:
        prefix = re.escape(root) + r"(?:\.R[1-9]\d*\.H[1-9]\d*)*"
        check(re.fullmatch("proofs/" + prefix + r"\.lean", scope.path)
              or re.fullmatch("reductions/" + prefix + r"(?:\.R[1-9]\d*)?\.lean", scope.path),
              "Evidence for a different root.")
    receipts = row["receipts"]
    check(isinstance(receipts, list), "Expected dated receipts.")
    active, failed = {}, False
    for receipt in receipts:
        fields(receipt, ("at", "event"))
        at, event = receipt["at"], receipt["event"]
        check(positive(at) and start <= at <= as_of, "Invalid receipt time.")
        if at > cutoff:
            continue
        if event == "no-progress":
            failed = True
            continue
        check(ledger and isinstance(event, dict) and fingerprint(event["scope"]) == fingerprint(vars(scope)),
              "Wrong receipt scope.")
        kind = event["kind"]
        if kind in ("closure", "branch"):
            fields(event, ("scope", "source", "kind", "revision", "evidence", "active"))
            check(event["source"] == "lts" and event["revision"] == row["revision"]
                  and type(event["active"]) is bool and text(event["evidence"]), "Invalid LTS evidence.")
            # A withdrawal wins a same-time tie.
            active[kind] = max(active.get(kind, (0, False)), (at, not event["active"]))
        else:
            check(kind in SOURCES and event["source"] == SOURCES[kind], "Wrong receipt source.")
            if kind == "proof":
                files = event.get("files", [])
                check(isinstance(files, list) and all(isinstance(f, dict) for f in files), "Invalid files.")
            ledger.observe(event)
    state = ledger.explain()["state"] if ledger else {}
    verdict = state.get("proof", {}).get("value")
    accepted = verdict == "accepted"
    merged = state.get("merge", {}).get("value") == "merged"
    eligible = accepted and merged and not failed and not row["duplicate"]
    closure = eligible and "closure" in active and not active["closure"][1]
    reduction = (eligible and scope.path.startswith("reductions/")
                 and "branch" in active and not active["branch"][1])
    points = state.get("points", {}).get("value")
    return dict(accepted=accepted, merged=merged, eligible=eligible, closure=closure, reduction=reduction,
                credited=state.get("attribution", {}).get("value") == "credited",
                award=state.get("points", {}).get("evidence"),
                points=points if type(points) is int else None,
                known=closure or reduction or (failed and not state and not active)
                or verdict == "rejected" or (row["duplicate"] and not scope),
                independent=state.get("independent", {}).get("value") == "checked")


def summarize(rows, expected, rates):
    def total(key):
        if len(rows) == expected and all(r[key] is not None for r in rows):
            return sum(r[key] for r in rows)
    tokens, allowance, points = (total(k) for k in ("tokens", "allowance", "points"))
    count = sum(r["closure"] or r["reduction"] for r in rows)
    first = [r["firstUseful"] for r in rows if r["firstUseful"] is not None]
    known = sum(r["known"] for r in rows)
    over = sum(r["over"] for r in rows)
    metric = dict(closures=sum(r["closure"] for r in rows), reductions=sum(r["reduction"] for r in rows),
                  corrections=total("corrections"), duplicates=total("duplicate"), points=points)
    return dict(received=len(rows), missing=expected-len(rows), overruns=over, unknown=expected-known,
                accepted=sum(r["accepted"] for r in rows), independent=sum(r["independent"] for r in rows),
                **metric, tokens=tokens, allowance=allowance, seconds=total("seconds"), timedFindings=len(first),
                meanFirstSeconds=sum(first)/len(first) if first else None,
                tokensPerResult=tokens/count if rates and count and tokens is not None else None,
                perAllowance={k: v/allowance if rates and allowance and v is not None else None
                              for k, v in metric.items()})


def compare(db, plan, frozen, observations, as_of):
    check(fingerprint(plan) == frozen == fingerprint(register(db, plan["spec"], plan["created"])),
          "Plan, permissions or team settings changed.")
    check(positive(as_of) and as_of >= plan["created"], "Invalid observation time.")
    fields(observations, ("plan", "rows"))
    check(observations["plan"] == frozen and isinstance(observations["rows"], list), "Wrong study.")
    assignments = {a["root"]: a for a in plan["assignments"]}
    groups = {arm: [] for arm in plan["arms"]}
    for row in observations["rows"]:
        a = assignments.pop(row["root"], None)
        check(a is not None, "Duplicate or unassigned result.")
        groups[a["arm"]].append(score(row, a, plan["spec"], as_of))
    final = as_of >= plan["spec"]["cutoff"]
    # Never publish rates from an unmatched subset or discard an overrun.
    costs = ("seconds", "tokens", "minimumBalance", "allowance")
    comparable = final and not assignments and all(
        r["known"] and not r["over"] and all(r[k] is not None for k in costs)
        for group in groups.values() for r in group)
    summary = {k: summarize(v, len(plan["spec"]["blocks"]), comparable) for k, v in groups.items()}
    return dict(plan=frozen, byArm=summary, pending=len(assignments), windowClosed=final, comparable=comparable,
                liveChanges=False, recommendation=None, provenance="private-replay")
