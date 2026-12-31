"""Selection-policy trials are isolated from prompt and optional-method experiments."""
from collections import Counter, defaultdict

from lts_research.evaluation import desk_observer, evolution, observer_store
from lts_research.skills import desk_skills, methods, strategy_policy
from lts_research.config import check, fingerprint


def scope(root, plan, lead=None):
    ctx = plan["context"]
    desk = desk_observer.context(root, ctx["route"], ctx["kind"], None, lead=lead)
    return fingerprint(["selection-v1", desk, methods.registry(), plan["policy"], plan["model"], plan["trigger"],
                        plan["capacity"], plan["roles"],
                        {k: v for k, v in ctx.items() if k not in ("target", "revision")}])


def schedule(db, root, plan, test, frozen):
    from lts_research.evaluation.strategy_log import current
    check((test, plan["mode"]) in (("AB", "lead"), ("BC", "adaptive"))
          and plan["context"]["mix"] == "fixed", "Use AB in lead mode or BC in adaptive mode with fixed intake.")
    check(test != "BC" or strategy_policy.eligible(plan), "Strategist unavailable for this phase.")
    check(not observer_store.seen(db, plan["root"]), "Repeated problem.")
    check(not any(v["status"] in ("proposed", "testing", "active")
                  for v in observer_store.load(db, "versions")), "Give instruction trials priority.")
    samples = {r["session"]: r for r in observer_store.load(db, "samples")}
    baseline, used = [], 0
    for previous in frozen:
        if previous["scope"] != plan["scope"]:
            continue
        row = samples.get(previous["session"])
        if not row:
            if previous.get("test"):
                _, key, number = previous["session"].split("/")
                data = current(root, key)
                check(data["closed"] or len(data["items"]) >= int(number), "Finish the pending comparison.")
            continue
        if not row["usable"] or not row.get("methodScopeMatched"):
            continue
        if previous.get("test") == test:
            used += 1
        elif not row["version"] and "advice" not in previous:
            baseline.append(row)
    check(len({r["problem"] for r in baseline}) >= 5 and len({r["round"] for r in baseline}) >= 2,
          "Collect five comparable baseline roots across two rounds first.")
    check(used < (60 if plan.get("extended") else len(desk_skills.ARMS)),
          "Comparison complete. Review the evidence.")
    check(not plan.get("extended") or used >= 8, "Complete the pilot before extending the trial.")
    plan.update(test=test, arm=test[int(desk_skills.ARMS[used % len(desk_skills.ARMS)] == "candidate")])


def bind(plan, row, roles):
    if not plan.get("test"):
        return
    arm = plan["arm"]
    advisor = roles.get("strategist", {}).get("runtime", {}).get("actual")
    matched = (row["methodScopeMatched"] and not row["version"]
               and ("lts-skill-selection" in row["skillUses"]["lead"]) == (arm != "A")
               and (advisor is not None) == (arm == "C") == ("advice" in plan)
               and advisor == plan.get("advisor", {}).get("runtime"))
    check(not row["version"], "Conflicting trials.")
    version = fingerprint(["method-selection", plan["scope"], plan["test"]])
    row.update(version=version, scope=version, arm=arm, selectionTest=plan["test"],
               usable=bool(row["usable"] and matched))


def summary(rows):
    groups = defaultdict(list)
    for r in rows:
        if r.get("test"):
            groups[r["scope"], r["test"]].append(r)
    results = []
    for (key, test), group in groups.items():
        arms = {}
        for letter in test:
            arm = [r for r in group if r["arm"] == letter and r["usable"]]
            metrics = evolution.metrics([dict(lesson="reviewed" if r["reviewed"] else "incomplete",
                                              seconds=r["seconds"], gross=r["tokens"]) for r in arm])
            arms[letter] = dict(metrics, exits=desk_skills.route_exits(r["exit"] for r in arm),
                                **reporting(arm))
        goal = 30 if any(r.get("extended") for r in group) else 4
        ready = all(a["attempts"] == goal for a in arms.values())
        change = {}
        if ready:
            for metric in ("perHour", "perMillion", "acceptedPerMillion", "reviewed"):
                a, b = [arms[letter][metric] for letter in test]
                change[metric] = b-a if None not in (a, b) else None
        results.append(dict(scope=key, test=test, version=fingerprint(["method-selection", key, test]),
                            arms=arms, goalPerArm=goal, delta=change, readyForReview=ready,
                            excludedOrPending=sum(not r["usable"] for r in group), promoted=False))
    return results


def evidence(rows, gap, domain):
    """Broad associations are descriptive. Only repeated local support can break a tie."""
    counts = defaultdict(Counter)
    for row in rows:
        if not row["usable"] or row.get("experiment"):
            continue
        ctx = row["context"]
        for role, uses in row["actual"].items():
            for name, value in uses.items():
                if value == "unknown":
                    continue
                counts[role, name, "general"][value] += 1
                if ctx["gap"] == gap:
                    counts[role, name, "gap"][value] += 1
                    if domain and ctx["domain"] == domain:
                        counts[role, name, "domain-gap"][value] += 1
    result = defaultdict(dict)
    for role, name, level in sorted(counts, key=lambda k: ("general", "gap", "domain-gap").index(k[2])):
        values = counts[role, name, level]
        if level != "general" and sum(values.values()) < 2 and not values["blocked"]:
            continue
        support = values["helped"] + values["prevented-error"]
        grade = "EXPLORATORY"
        if support >= 2 and not values["blocked"]:
            grade = "PROMISING"
            if level == "domain-gap" and support >= 5 and support * 2 > sum(values.values()):
                grade = "ESTABLISHED"
        result[role][name] = dict(level=grade, scope=level, observations=sum(values.values()), values=values)
    return result


def evaluate(rows, limit):
    """Recompute from pre-work tags only. Observed use is a comparator, never a training label."""
    check(1 <= limit <= 100, "Evaluate one to 100 historical selections.")
    observed, proposed, overlap, cases = 0, 0, 0, 0
    seen = set()
    for row in reversed(rows):
        if not row["usable"] or row["root"] in seen:
            continue
        seen.add(row["root"])
        cases += 1
        suggestions = methods.select([row["context"]["gap"]], row["roles"])
        for role, uses in row["actual"].items():
            if role not in suggestions or not uses:
                continue
            picks = suggestions[role][:1 + row["policy"]["extras"]]
            observed += 1
            proposed += bool(picks)
            overlap += any(p["name"] in uses for p in picks)
        if cases == limit:
            break
    return dict(roots=cases, observedRoles=observed, proposed=proposed, overlap=overlap,
                abstained=observed-proposed, historical=True, applied=False)


def output_accuracy(rows):
    predicted = known = matches = 0
    for row in rows:
        actual = row.get("assessment", {}).get("methodOutputs", {})
        for role, by_name in row.get("chosen", {}).get("methodPredictions", {}).items():
            for name, expected in by_name.items():
                predicted += 1
                value = actual.get(role, {}).get(name)
                if value is not None:
                    known += 1
                    matches += value == expected
    return dict(predicted=predicted, known=known, matches=matches)


def reporting(rows):
    from lts_research.evaluation.strategy_log import progress_samples
    from lts_research.research.proof_progress import metrics as progress_metrics
    calls = [call for r in rows for call in r.get("calls", [])]
    verdicts = Counter(r["official"].get("verdict", "unknown") for r in rows)
    gross = [r["tokens"] if r.get("costComparable", True) else None for r in rows]
    accepted = verdicts["accepted"] + verdicts["merged"]
    tokens = sum(gross) if rows and None not in gross else None
    diagnostics = {}
    for key in ("repeated", "overclaim"):
        known = [r["assessment"][key] for r in rows if r.get("assessment", {}).get(key) is not None]
        diagnostics[key] = dict(known=len(known), flagged=sum(known), rate=sum(known)/len(known) if known else None)
    return dict(verdicts=verdicts, accepted=accepted, diagnostics=diagnostics,
                methodPredictions=output_accuracy(rows),
                proofProgress=progress_metrics(progress_samples(rows)),
                acceptedPerMillion=accepted*1_000_000/tokens if tokens and
                sum(verdicts[k] for k in ("accepted", "merged", "rejected")) == len(rows) else None,
                results=Counter(r["result"] for r in rows if r["reviewed"]),
                calls=len(calls), adviceSeconds=sum(c["seconds"] for c in calls),
                adviceTokens=sum(c["tokens"] for c in calls) if all(c["tokens"] is not None for c in calls) else None,
                predictionMatches=sum(r["result"] != "unknown" and r["chosen"]["prediction"] == r["result"]
                                      for r in rows),
                predictionKnown=sum(r["result"] != "unknown" for r in rows),
                changed=sum(r["initial"] != r["chosen"] for r in rows),
                unused=sum(any(set(names) - set(r["actual"].get(role, {}))
                               for role, names in r["chosen"]["methods"].items()) for r in rows))


def route_summary(shadow, eligible):
    pairs = [r for r in shadow if r.get("routeComparable", False)]
    assessments = [r["routeAssessment"] for r in pairs if "routeAssessment" in r]
    return dict(eligible=eligible, withoutAdvice=eligible-len(shadow), pairs=len(pairs),
                missing=len(shadow)-len(pairs), assessed=len(assessments),
                pending=len(pairs)-len(assessments),
                **{key: Counter(a[key] for a in assessments)
                   for key in ("relation", "rationale", "testOutcome")})


def dashboard(rows):
    modes = defaultdict(list)
    for row in rows:
        if row["usable"] and not row.get("experiment"):
            modes[row["mode"]].append(row)
    candidates = [r for r in rows if r["mode"] == "shadow" and not r.get("experiment")]
    shadow = [r for r in candidates if r["agreement"] is not None]
    choices = [r for r in shadow if r["usable"] and r.get("isolation") == "verified"]
    return dict(comparisons=summary(rows), selections=len(rows), usable=sum(r["usable"] for r in rows),
                modes={m: dict(reporting(rs), attempts=len(rs), reviewed=sum(r["reviewed"] for r in rs))
                       for m, rs in modes.items()}, shadow=len(choices),
                agreements=sum(r["agreement"] for r in choices),
                shadowCosts=dict(seconds=sum(r["advisor"]["seconds"] for r in shadow),
                                 tokens=sum(r["advisor"]["tokens"] for r in shadow)
                                 if all(r["advisor"]["tokens"] is not None for r in shadow) else None),
                comparable={key: sum(bool(r.get(key)) for r in candidates) for key in
                            ("routeComparable", "teamComparable", "costComparable", "outcomeComparable")},
                proofRoutes=route_summary(shadow, len(candidates)), promoted=False)
