"""Optional measurements from the visible team. Only local observations enter trials."""
import re
from collections import Counter, defaultdict

from lts_research.research import agent_models, proof_progress
from lts_research.skills import desk_skills, skill_files
from lts_research.evaluation import evolution, observer_store
from lts_research import project
from lts_research.memory import shared
from lts_research.config import check, fields, fingerprint
from lts_research.ledger import digest
from lts_research.store import Store
from lts_research.lts.verification import positive

EFFECTS = {
    "lead": ("continue", "pivot", "stop"),
    "wiki_scout": ("relevant", "duplicate", "irrelevant", "unindexed", "outage"),
    "reducer": ("useful", "redundant", "gap"),
    "lean_formalizer": ("first-pass", "rework", "failed"),
    "proof_reviewer": ("caught", "missed", "clean"),
    "search_engineer": ("witness", "exhaustive", "partial", "gap"),
    "strategist": ("pivot", "useful", "redundant"),
    "ci_reader": ("duplicate", "diagnostics", "runner", "rejected"),
}
CAUSES = ("duplicate", "source", "scope", "premise", "types", "time", "wiki", "other")
CONTRIBUTIONS = ("proof", "reduction", "statement")
METHODS = desk_skills.NAMES
# Keep compact categorical evidence only. Never persist raw provider responses or local plan identifiers.
MCP = {
    "index": ("fresh", "stale", "missing"),
    "reviews": ("current", "last_known", "unavailable"),
    "history": ("warning", "none", "unavailable"),
    "team": ("split", "reused", "unavailable"),
    "reuse": ("avoided-repeat", "new-angle", "unavailable"),
    "stall": ("continue", "watch", "refresh", "reassign", "unavailable"),
    "logged": ("direct", "automatic", "unavailable"),
}


def is_statement(item):
    return (item["route"] == "formalize" or item.get("kind") in ("formalize", "unformalized")
            or item.get("observation", {}).get("contribution") == "statement")


def validate_assignment(item):
    if "observation" not in item:
        return
    obs = item["observation"]
    validate(obs)
    if "firstTestSeconds" in obs:
        check(item["stage"] != "skip" and obs["firstTestSeconds"] <= item["seconds"], "Invalid first test time.")
    if obs.get("proofProgress") is not None:
        report = item.get("report")
        work = report.get("work") if isinstance(report, dict) else None
        check(item["stage"] != "skip" and isinstance(work, dict) and "lead" in obs["roles"],
              "Proof progress requires an actual research attachment and observed lead.")
        proof_progress.validate(obs["proofProgress"], {fingerprint(work)}, item["seconds"])
    event = obs.get("roles", {}).get("lead", {}).get("routeExit")
    if event is not None:
        check(item["stage"] != "skip", "A skip cannot record a mathematical route exit.")
        if "seconds" in event:
            check(type(item["seconds"]) is int and event["seconds"] <= item["seconds"],
                  "Route exit exceeds the assignment duration.")
    if "overlap" not in obs:
        return
    hit = obs["overlap"]
    fields(hit, ("kind", "path"), ("pr", "head"))
    target = item["target"]
    path = hit["path"]
    statement = is_statement(item)
    check(path == ("statements/" if statement else "proofs/")+target+".lean"
          or (not statement and obs.get("contribution") == "reduction"
              and re.fullmatch("reductions/"+re.escape(target)+r"\.R[1-9][0-9]*\.lean", path)),
          "Overlap must concern the assigned contribution.")
    if hit["kind"] == "exact":
        check(positive(hit.get("pr")) and re.fullmatch("[0-9a-f]{40}", hit.get("head", "")),
              "Pin the competing PR.")
    else:
        check(hit["kind"] in ("related", "unknown", "no-match") and len(hit) == 2
              and obs.get("cause") != "duplicate", "Only an exact match can explain a duplicate.")


TIMINGS = ("screenSeconds", "incidentSeconds")


def validate(obs):
    fields(obs, ("roles",), ("cause", "signal", "contribution", "trial", "mcp", "reviewedSha256", "overlap", "skillTest", "proofProgress", "firstTestSeconds", "reuse", *TIMINGS))
    if obs.get("reuse") is not None:
        evidence = obs["reuse"]
        fields(evidence, ("source", "effect"))
        check(isinstance(evidence["source"], str) and re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", evidence["source"])
              and evidence["effect"] in ("avoided-repeat", "changed-test", "reused-step"), "Unpinned reuse.")
    for key in (*TIMINGS, "firstTestSeconds"):
        if key in obs:
            check(type(obs[key]) is int and obs[key] >= 0, "Invalid intake duration.")
    fields(obs["roles"], (), EFFECTS)
    if "reviewedSha256" in obs:
        check(obs["roles"].get("proof_reviewer", {}).get("effect") == "caught"
              and re.fullmatch("[a-f0-9]{64}", obs["reviewedSha256"]), "Invalid fresh review.")
    signals = obs.get("mcp", {})
    fields(signals, (), MCP)
    for name, value in signals.items():
        check(value in (*MCP[name], "unknown"), "Unknown MCP observation.")
    for key, choices in (("signal", evolution.RULES), ("cause", CAUSES), ("contribution", CONTRIBUTIONS)):
        if key in obs:
            check(obs[key] in choices, "Unknown diagnostic.")
    if "trial" in obs:
        fields(obs["trial"], ("version", "arm"))
        check(re.fullmatch("[0-9a-f]{64}", obs["trial"]["version"]) and
              obs["trial"]["arm"] in ("control", "candidate", "active"), "Invalid trial.")
    for role, turn in obs["roles"].items():
        fields(turn, ("effect",), ("seconds", "tokens", "netTokens", "skill", "value", "runtime", "skills", "routeExit"))
        if "routeExit" in turn:
            event = turn["routeExit"]
            fields(event, ("kind",), ("seconds",))
            check(role == "lead" and event["kind"] in ("none", "route", "family", "target"),
                  "Only the lead can report a mathematical route exit.")
            if event["kind"] == "none":
                check("seconds" not in event, "No decision to time.")
            else:
                check(turn["effect"] in ("pivot", "stop"), "An exit needs a pivot or stop.")
                if "seconds" in event:
                    check(type(event["seconds"]) is int and event["seconds"] >= 0, "Invalid exit time.")
        if "runtime" in turn:
            agent_models.validate(turn["runtime"], lead=role == "lead")
        check(turn["effect"] in (*EFFECTS[role], "unknown"), "Unknown role outcome.")
        for key in ("seconds", "tokens"):
            value = turn.get(key)
            check(value is None or type(value) is int and value >= 0, "Invalid role measurement.")
        if "netTokens" in turn:
            check(type(turn["netTokens"]) is int and turn.get("tokens") is not None
                  and 0 <= turn["netTokens"] <= turn["tokens"], "Invalid uncached usage.")
        desk_skills.uses(turn)
    if "skillTest" in obs:
        desk_skills.validate_test(obs)


def check_review(item):
    """A caught error alone is not approval. Bind the reviewer's final attestation to saved bytes."""
    approval = item["observation"].get("reviewedSha256")
    if approval is not None:
        work = item.get("report", {}).get("work", {})
        check(isinstance(work, dict) and item["stage"] in ("submitted", "reviewed")
              and work.get("review") and isinstance(work.get("candidate"), str) and work["candidate"]
              and digest(work["candidate"].encode("utf8")) == approval, "Final review does not match candidate.")


def context(root, route, kind, skill, *, lead=None):
    with Store(project.settings(root), readonly=True) as db:
        run = db.bind({})
        if lead is None:
            team = db.get("team", run["teamId"])["settings"]
            lead = agent_models.verify({"lead": team["lead"]}, "lead")["actual"]
    access = {k: v for k, v in run["permissions"].items() if k != "learning"}
    skills = {k: digest(v) for k, v in skill_files.installed().items()}
    return fingerprint(["desk-v2", route, kind, skill, run["teamDigest"], lead, access, skills])


def plan(root, access, route, kind, target, skill, fit=()):
    if access["learning"] != "evolve" or access["storage"] != "vault":
        return {}
    scope = context(root, route, kind, skill)
    version, arm = observer_store.schedule(root, scope, shared.problem(target))
    if not version:
        from lts_research.evaluation.strategy_log import pending
        assigned = pending(root, route, kind, target)
        if assigned:
            return assigned
    if not version and fit:
        return desk_skills.propose(root, scope, shared.problem(target), skill, fit)
    return instructions(version, arm)


def instructions(version, arm):
    if not version:
        return {}
    proposal = evolution.instruction(version["signal"], "desk")
    check(proposal == version["proposal"], "Modified proposal.")
    return dict(trial=dict(version=version["version"], arm=arm),
                adjustment=None if arm == "control" else proposal)


def record(root, access, key, number, item):
    obs = item.get("observation")
    if not obs or item["stage"] == "skip":
        return {}
    roles = obs["roles"]
    team_ok = agent_models.comparable(roles)
    from lts_research.evaluation import strategy_log
    from lts_research.skills import strategy_policy
    shadow = root is not None and strategy_policy.settings(root)["mode"] == "shadow"
    if not team_ok and not shadow:
        return dict(usable=False, reason="Unverified or mismatched model settings.")
    uses = {role: desk_skills.uses(turn) for role, turn in roles.items()}
    skills = {role: next(iter(methods), None) for role, methods in uses.items()}
    route, kind = item["route"], item["kind"]
    lead = roles.get("lead", {}).get("runtime", {}).get("actual", agent_models.UNKNOWN)
    scope = context(root, route, kind, skills.get("lead"), lead=lead)
    version, arm = (observer_store.schedule(root, scope, shared.problem(item["target"]))
                    if access["learning"] == "evolve" else (None, None))
    planned = instructions(version, arm)
    trial = obs.get("trial", {})
    check(trial == planned.get("trial", {}), "Unmatched trial.")
    test = obs.get("skillTest")
    if test is not None:
        desk_skills.validate_test(obs)
        check(access["learning"] == "evolve" and not version, "Skill test unavailable.")
        expected = desk_skills.propose(root, scope, shared.problem(item["target"]), skills["lead"], [test["extra"]])
        check(test == expected.get("skillTest"), "Unmatched skill comparison.")
    signals = [obs["signal"]] if "signal" in obs else []
    wiki = roles.get("wiki_scout", {}).get("effect")
    missing = {"outage": ["wiki"], "unindexed": ["wiki index entry"]}.get(wiki, [])
    check_review(item)
    effect = roles.get("proof_reviewer", {}).get("effect")
    reviewed = item["stage"] in ("reviewed", "submitted") and (
        effect == "clean" or (effect == "caught" and "reviewedSha256" in obs))
    usable = (item["seconds"] > 0 and "lead" in roles and wiki != "outage"
              and item["stage"] in ("reviewed", "submitted", "incomplete")
              and (reviewed or item["stage"] == "incomplete"))
    for signal in signals:
        check(evolution.RULES[signal][1] in roles, "Missing affected role.")
    if trial:
        role = evolution.RULES[version["signal"]][1]
        usable = usable and role in roles and skills[role] == version.get("skill")
    row = dict(session=f"chat/{key}/{number}", round=key, problem=shared.problem(item["target"]),
               family="desk", route=route, kind=kind, scope=scope, seconds=item["seconds"], gross=item["tokens"],
               lesson="reviewed" if reviewed else "incomplete", turns=[], skills=skills, signals=signals,
               missing=missing, usable=usable, diagnosticVersion=2, version=trial.get("version"), arm=trial.get("arm"))
    row["skillUses"] = uses
    if "routeExit" in roles.get("lead", {}):
        row["routeExit"] = roles["lead"]["routeExit"]
    if test:
        # Keep both arms out of instruction proposal and activation evidence.
        row.update(skillTest=test, version=test["version"], arm=test["arm"])
    if shadow:
        row["leadMatched"] = "lead" in roles and agent_models.comparable({"lead": roles["lead"]})
        row["teamMatched"] = team_ok and row["leadMatched"]
        row["excludedRoles"] = {r: t.get("runtime", {}).get("status", "unverified")
                                for r, t in roles.items() if not agent_models.comparable({r: t})}
        row["costMeasured"] = (item["seconds"] > 0 and all(
            t.get("tokens") is not None and t.get("seconds") is not None for t in roles.values())
            and sum(t["tokens"] for t in roles.values()) == item["tokens"])
        row["reviewMatched"] = reviewed and roles["proof_reviewer"].get("runtime", {}).get("status") == "matched"
        row["usable"] &= team_ok
    strategy_log.bind(root, access, item, row)
    if obs.get("proofProgress") is not None:
        progress = obs["proofProgress"]
        row["proofProgress"] = progress
        row["proofProgressTarget"] = item["target"]
        row["proofProgressRevision"] = item["revision"]
        row["proofProgressReviewed"] = bool(reviewed and roles.get("proof_reviewer", {}).get("runtime", {}).get("status") == "matched"
            and item.get("report", {}).get("work", {}).get("review"))
        # The ordinary Evolve comparison excludes repeated roots. The separate
        # advisory signal may compare repeated exact work, not promote it.
        row["proofProgressComparable"] = fingerprint([row["scope"], sorted(roles), sorted(uses)]) if (
            usable and team_ok and row.get("methodScopeMatched") and not row["version"]
            and item["stage"] == "incomplete" and item.get("lemma") is not True
            and obs.get("contribution") is None) else None
    if not team_ok and "methodPlan" not in row:
        return dict(usable=False, reason="Unverified or mismatched model settings.")
    mode = "observe" if row.get("selectionTest") or not team_ok else access["learning"]
    version = observer_store.record(root, row, mode)
    return dict(usable=row["usable"], status=version["status"] if version else None)


def cause(item):
    obs = item.get("observation", {})
    if "cause" in obs:
        return obs["cause"]
    if "overlap" in obs:
        return obs["overlap"]["kind"]
    reason = item["reason"]
    if item["stage"] == "skip" and re.search(r"^Exact .*\b(?:open|already)\b.*\bPRs? \d+", reason, re.I):
        return "duplicate"
    return reason


def outcome(item, evidence):
    # Compatibility with the first native round format. Never equate compilation with credit.
    lean = evidence.get("lean")
    if not lean and evidence.get("verdict") in ("pending", "accepted", "merged", None) and (
            evidence.get("evidence", "").startswith("Upstream verdict ok=true,")):
        lean = "passed"
    contribution = item.get("observation", {}).get("contribution")
    if not contribution and item["reason"].startswith("Reduction submitted for official checking"):
        contribution = "reduction"
    scope = contribution or "unknown"
    if contribution == "proof":
        if is_statement(item):
            scope = "unknown"
        elif shared.identity(item["target"])[1] or item["route"] == "step" or item["kind"] == "step":
            scope = "stepProof"
        else:
            scope = "rootProof"
    return dict(evidence, lean=lean or "unknown", contribution=contribution or "unknown", scope=scope)


def totals(rows):
    result = {}
    for k in ("seconds", "tokens"):
        measured = [r[k] for r in rows if r.get(k) is not None]
        result[k] = sum(measured) if measured else None
        result[k+"Unknown"] = len(rows)-len(measured)
    return result


def exact_skip(row):
    obs = row.get("observation", {})
    return (row["stage"] == "skip" and obs.get("cause") == "duplicate"
            and obs.get("overlap", {}).get("kind") == "exact")


def research_metrics(pairs):
    """Never infer net usage from gross usage, or acceptance from a merge."""
    from statistics import median
    timed, accepted, reuse = [], set(), Counter()
    measured = net = attempts = 0
    for row, verdict in pairs:
        obs = row.get("observation", {})
        roles = obs.get("roles", {})
        if row["stage"] != "skip":
            attempts += 1
            if "firstTestSeconds" in obs:
                timed.append(obs["firstTestSeconds"])
            if "reuse" in obs:
                reuse[(obs["reuse"] or {}).get("effect", "unchanged")] += 1
        if row["stage"] == "submitted" and verdict.get("verdict") == "accepted" and row.get("receipt"):
            accepted.add(row["receipt"])
        if ("lead" in roles and all(t.get("netTokens") is not None for t in roles.values())
                and sum(t["tokens"] for t in roles.values()) == row["tokens"]):
            measured += 1
            net += sum(t["netTokens"] for t in roles.values())
    observed = sum(reuse.values())
    return dict(medianFirstTestSeconds=median(timed) if timed else None, missingFirstTest=attempts-len(timed),
                changedByVault=(observed-reuse["unchanged"])/observed if observed else None,
                reuseEvidence=dict(reuse), unknownReuse=attempts-observed,
                acceptedReceipts=len(accepted), netTokens=net if measured else None,
                missingTeamUsage=len(pairs)-measured,
                acceptedPerMillion=len(accepted)*1_000_000/net if net and measured == len(pairs) else None)


def stats(pairs, waits=()):
    rows = [r for r, _ in pairs]
    reasons = defaultdict(set)
    for r in rows:
        if r["stage"] in ("skip", "incomplete", "interrupted"):
            reasons[cause(r)].add(shared.problem(r["target"]))
    skipped = [r for r in rows if r["stage"] == "skip"]
    duplicates = [r for r in skipped if cause(r) == "duplicate"]
    overlaps = Counter(r["observation"]["overlap"]["kind"] for r in rows if "overlap" in r.get("observation", {}))
    avoided = [r for r in duplicates if exact_skip(r)]
    timed = [r for r in avoided if "screenSeconds" in r["observation"]]
    screens = [r["observation"]["screenSeconds"] for r in timed]
    incidents = [r["observation"]["incidentSeconds"] for r in rows if "incidentSeconds" in r.get("observation", {})]
    merged = sum(v.get("merge", v.get("verdict")) == "merged" for r, v in pairs if r["stage"] == "submitted")
    cases = [r.get("report", r)["counterexample"] for r in rows if "counterexample" in r.get("report", r)]
    refuted = {step for case in cases for step in case["steps"]}
    confirmed = {step for case in cases if case["confirmation"] == "lts" for step in case["steps"]}
    submitted = [outcome(r, v) for r, v in pairs if r["stage"] == "submitted"]
    lean = Counter(v["lean"] for v in submitted)
    seconds = sum(r["seconds"] for r in [*rows, *waits])
    usage, lost = totals(rows), totals(skipped)
    points = [v["points"] for v in submitted if v.get("points") is not None]
    checked = lean["passed"] + lean["failed"]
    return dict(research=research_metrics(pairs), checkedPerHour=3600*checked/seconds if seconds and checked else None,
                requests=len(rows)+len(waits), empty=len(waits), waitSeconds=sum(w["seconds"] for w in waits),
                attempts=len(rows)-len(skipped), skippedSeconds=lost["seconds"] or 0,
                skippedMeasuredTokens=lost["tokens"], skippedUnknownUsage=lost["tokensUnknown"],
                correctedReviews=sum("reviewedSha256" in r.get("observation", {}) for r in rows),
                duplicates=len(duplicates), duplicateSeconds=sum(r["seconds"] for r in duplicates),
                exactSkipRate=len(avoided)/len(rows) if rows else None,
                exactSkipElapsedSeconds=sum(r["seconds"] for r in timed) if timed else None,
                exactSkipScreenSeconds=sum(screens) if timed else None,
                timedExactSkips=len(screens), meanScreenSeconds=sum(screens)/len(screens) if screens else None,
                timedIncidents=len(incidents), incidentSeconds=sum(incidents) if incidents else None,
                mergedPerHour=3600*merged/seconds if seconds and submitted else None,
                overlap=overlaps, avoidedDuplicates=len(avoided), counterexamples=len(cases),
                refutedSteps=len(refuted), ltsConfirmedSteps=len(confirmed),
                ltsConfirmedFindings=sum(c["confirmation"] == "lts" for c in cases),
                assignments=len(rows), distinct=len({shared.problem(r["target"]) for r in rows}),
                stages=Counter(r["stage"] for r in rows), seconds=seconds,
                measuredTokens=usage["tokens"], unknownUsage=usage["tokensUnknown"],
                skipReasons=Counter(cause(r) for r in skipped),
                recurring={k: len(v) for k, v in reasons.items() if len(v) >= 3},
                outcomes=Counter(v.get("verdict", "pending") for v in submitted), lean=lean,
                passedPerHour=3600*lean["passed"]/seconds if seconds and lean["passed"]+lean["failed"] else None,
                contributions=Counter(v["contribution"] for v in submitted),
                **desk_skills.proof_results(rows, submitted),
                credit=Counter(v.get("credit", "unknown") for v in submitted),
                points=sum(points) if points else None, unknownPoints=len(submitted)-len(points))


def diary(key, data):
    pairs = observed(data)
    waits = data.get("empty", [])
    incidents = len(data.get("incidents", {}))
    if not pairs and not waits and not incidents:
        return ""
    s = stats(pairs, waits)
    accepted = s["acceptedByScope"]
    progress = s["proofProgress"]
    lines = [f"# Desk round {key}", "",
             f"- {len(pairs)} assignments, {len(waits)} empty, {s['attempts']} attempts in {s['seconds']}s",
             f"- {s['duplicates']} reported duplicates ({s['duplicateSeconds']}s), "
             f"{s['avoidedDuplicates']} exact skips, {s['skippedSeconds']}s skipped in total",
             f"- {s['counterexamples']} counterexamples, {s['refutedSteps']} distinct steps refuted, "
             f"{s['ltsConfirmedFindings']} findings confirmed by LTS ({s['ltsConfirmedSteps']} steps)",
             f"- {sum(s['outcomes'].values())} submitted, {s['lean']['passed']} passed Lean, "
             f"{s['outcomes']['pending']} pending, {s['unknownPoints']} without reported points",
             f"- Accepted or merged by recorded scope · {accepted['rootProof']} root proofs, "
             f"{accepted['stepProof']} step proofs, {accepted['reduction']} reductions, "
             f"{accepted['statement']} statements, {accepted['unknown']} unknown",
             f"- Proof progress reported for {progress['observed']} attempts, {progress['missing']} unknown",
             f"- {s['unknownUsage']} assignments without measured usage"]
    if incidents:
        lines.append(f"- {incidents} pre-assignment desk incidents")
    counts = Counter()
    methods = Counter()
    for row, _ in pairs:
        for role, turn in row.get("observation", {}).get("roles", {}).items():
            methods.update(desk_skills.uses(turn).keys())
            counts[role, model_label(turn.get("runtime", {}))] += 1
    if methods:
        lines.append("- Recorded skill uses: " + ", ".join(f"{k} x{v}" for k, v in sorted(methods.items())))
    if "observerModel" in data:
        counts["observer", model_label(data["observerModel"])] += 1
    for (role, label), n in sorted(counts.items()):
        lines.append(f"- {role} · {label} ×{n}")
    signals = [r["observation"]["mcp"] for r, _ in pairs if r.get("observation", {}).get("mcp")]
    if signals:
        avoided = sum(s.get("reuse") == "avoided-repeat" for s in signals)
        split = sum(s.get("team") in ("split", "reused") for s in signals)
        logged = sum(s.get("logged") in ("direct", "automatic") for s in signals)
        lines.append(f"- MCP · {len(signals)} observed, {avoided} repeats avoided, {split} team plans used, "
                     f"{logged} attempts logged")
    for k, v in data.get("reflection", {}).items():
        lines.append(f"\n    {k} | {v}")
    return "\n".join(lines)+"\n"


def observed(data):
    return [(row, data["outcomes"].get(str(i), {})) for i, row in enumerate(data["items"], 1) if row["observed"]]


def model_label(runtime):
    def label(spec):
        return (spec["model"]+"/"+spec["reasoningEffort"]) if spec.get("model") else "unknown"
    actual = label(runtime.get("actual", {}))
    state = runtime.get("status", "unverified")
    if state == "matched":
        return actual
    return f"{actual} ({state}, expected {label(runtime.get('expected', {}))})"


def breakdown(pairs, waits, incidents=0):
    groups = defaultdict(lambda: defaultdict(list))
    roles, skills, empty = defaultdict(list), defaultdict(list), defaultdict(list)
    models = defaultdict(list)
    leads = defaultdict(list)
    signals = defaultdict(list)
    for wait in waits:
        empty[wait["route"]].append(wait)
        groups["route"][wait["route"]]
    for row, verdict in pairs:
        for dimension in ("route", "kind", "source", "topic", "lemma"):
            value = row[dimension]
            groups[dimension][str(value) if value is not None else "unknown"].append((row, verdict))
        obs = row.get("observation", {})
        lead = obs.get("roles", {}).get("lead", {}).get("runtime", {}).get("actual", {})
        if lead.get("model"):
            leads[row["route"], row["kind"], lead["model"], lead["reasoningEffort"]].append((row, verdict))
        for name, value in obs.get("mcp", {}).items():
            signals[row["route"], row["kind"], name, value].append(row)
        for role, turn in obs.get("roles", {}).items():
            roles[role, row["kind"]].append(turn)
            runtime = turn.get("runtime", {})
            actual = runtime.get("actual", {})
            expected = runtime.get("expected", {})
            models[role, row["kind"], actual.get("model"), actual.get("reasoningEffort"),
                   expected.get("model"), expected.get("reasoningEffort"), runtime.get("status", "unverified")].append(turn)
            used = desk_skills.uses(turn)
            for name, value in used.items():
                # A multi-skill turn has one total cost, with no known split.
                cost = turn if len(used) == 1 else {}
                skills[name, row["kind"]].append(dict(cost, value=value))
    result = {k: {v: stats(p, empty[v] if k == "route" else ()) for v, p in group.items()}
              for k, group in groups.items()}
    for label, field, values in (("roles", "effect", roles), ("skills", "value", skills)):
        result[label] = [dict(name=name, kind=kind, count=len(turns), outcomes=Counter(t[field] for t in turns),
                              **totals(turns)) for (name, kind), turns in sorted(values.items())]
    result["models"] = [
        dict(role=role, kind=kind, model=model, reasoningEffort=effort, expectedModel=target,
             expectedEffort=level, status=status, count=len(turns),
             outcomes=Counter(t["effect"] for t in turns), **totals(turns))
        for (role, kind, model, effort, target, level, status), turns in models.items()]
    result["total"] = stats(pairs, waits)
    result["total"]["deskIncidents"] = incidents
    result["byLead"] = [
        dict(route=route, kind=kind, model=model, reasoningEffort=effort, **stats(group))
        for (route, kind, model, effort), group in sorted(leads.items())]
    result["mcp"] = [
        dict(route=route, kind=kind, signal=name, value=value, count=len(rows),
             distinct=len({shared.problem(r["target"]) for r in rows}),
             stages=Counter(r["stage"] for r in rows), **totals(rows))
        for (route, kind, name, value), rows in sorted(signals.items())]
    result["skillCombinations"] = desk_skills.combinations(pairs, outcome)
    result["structuredAssignments"] = sum("observation" in r for r, _ in pairs)
    result["byRouteAndKind"] = []
    combinations = defaultdict(list)
    for row, verdict in pairs:
        combinations[row["route"], row["kind"]].append((row, verdict))
    for (route, kind), group in sorted(combinations.items()):
        result["byRouteAndKind"].append(dict(route=route, kind=kind, **stats(group)))
    return result
