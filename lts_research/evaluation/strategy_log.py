"""Private selection receipts. Only the lead invokes native workers, outside this module."""
import os
import re
import secrets
import time

from lts_research.research import agent_models, proof_progress
from lts_research.skills import desk_skills, strategy_policy
from lts_research.evaluation import observer_store
from lts_research import project
from lts_research.memory import shared
from lts_research.config import ConfigError, check, fields, fingerprint, parse
from lts_research.ledger import canonical


RESULTS = ("lemma", "proof", "reduction", "counterexample", "bound", "statement", "obstruction", "unknown")
ABSENT = object()
ROUTE_FIELDS = ("obstacle", "method", "reason", "lemma", "test", "remaining")


def validate_note(value):
    check(isinstance(value, str) and 1 <= len(value) <= 240 and value == value.strip()
          and value.isprintable() and any(c.isalnum() for c in value)
          and not re.search(r"(?i)://|[@\\]|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", value),
          "Use a short single-line public mathematical statement without links or identifiers.")


def validate_route(route):
    fields(route, ROUTE_FIELDS)
    for value in route.values():
        validate_note(value)
    return route


def assess_route(plan, payload):
    fields(payload, ("relation", "rationale", "testOutcome", "evidence"))
    check(payload["relation"] in ("same-mechanism", "complementary", "alternative", "unclear")
          and payload["rationale"] in ("convincing", "partial", "unsupported", "unknown")
          and payload["testOutcome"] in ("survived", "refuted", "inconclusive", "untested"),
          "Invalid proof route assessment.")
    validate_note(payload["evidence"])
    plan["routeAssessment"] = payload


def enabled(access):
    return access["storage"] == "vault" and access["learning"] in ("observe", "evolve")


def session(key, number):
    check(re.fullmatch(r"[0-9]{8}-[a-z0-9]{1,24}", key) and type(number) is int and number > 0,
          "Use a chat round and positive assignment number.")
    return f"chat/{key}/{number}"


def current(root, key):
    path = project.local(root, f"vault/chat/{key}.json")
    return parse(path.read_bytes()) if path.is_file() else dict(items=[], closed=False)


def method_outputs(outputs, selected):
    from lts_research.skills.methods import registry
    fields(outputs, (), selected)
    for role, by_name in outputs.items():
        fields(by_name, (), selected[role])
        for name, label in by_name.items():
            check(name in registry() and label in registry()[name]["outcomes"], "Unknown method output.")


def selection(value, roles, extras):
    fields(value, ("methods", "prediction"), ("explore", "methodPredictions"))
    fields(value["methods"], (), roles)
    for names in value["methods"].values():
        check(isinstance(names, list) and len(names) <= 1+extras and
              all(n in desk_skills.NAMES for n in names) and len(set(names)) == len(names),
              "Supply distinct, available methods within the configured limit.")
    method_outputs(value.get("methodPredictions", {}), value["methods"])
    if "explore" in value:
        name = value["explore"]
        check(name in desk_skills.OPTIONAL and any(name in names[1:] for names in value["methods"].values()),
              "Explore only a supporting optional method.")
    check(value["prediction"] in RESULTS, "Unknown predicted result.")
    return value


def table(db):
    return db is not None and db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='method_plans'").fetchone()


def get(db, sid):
    if table(db):
        row = db.execute("SELECT data FROM method_plans WHERE id=?", (sid,)).fetchone()
        if row:
            return parse(row[0])


def plans(db):
    return [parse(row[0]) for row in db.execute("SELECT data FROM method_plans ORDER BY rowid")] if table(db) else []


def save(db, plan):
    db.execute("UPDATE method_plans SET data=? WHERE id=?", (canonical(plan), plan["session"]))


def start(root, access, sid, context, proposal, roles, *, proof_route=ABSENT,
          model=None, test=None, trigger=None, capacity=5, extended=False):
    from lts_research.research.chat import DESK
    policy = strategy_policy.settings(root)
    check(enabled(access) and policy["mode"] != "off", "Enable selection and private observation first.")
    _, key, number = sid.split("/")
    check(session(key, int(number)) == sid, "Invalid selection ID.")
    fields(context, ("route", "kind", "target", "revision", "domain", "gap", "phase", "budget", "mix"),
           ("theoremDigest",))
    if "theoremDigest" in context:
        value = context["theoremDigest"]
        check(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value),
              "Use the original theorem packet digest.")
    check(context["route"] in DESK and context["phase"] in ("opening", "blocker")
          and context["mix"] in ("fixed", "adaptive") and type(context["budget"]) is int
          and 0 < context["budget"] <= 31536000, "Invalid assignment context.")
    for field, pattern in (("target", r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}"), ("revision", "[0-9a-f]{40}"),
                           ("kind", "[a-z0-9_-]{1,48}"), ("domain", "[a-z0-9-]{1,48}"),
                           ("gap", "[a-z0-9-]{1,48}")):
        check(isinstance(context[field], str) and re.fullmatch(pattern, context[field]), "Invalid "+field)
    check(trigger is None or trigger in strategy_policy.TRIGGERS, "Invalid consultation trigger.")
    check(not extended or test, "Choose a trial to extend.")
    initial = selection(proposal, roles, policy["extras"])
    plan = dict(session=sid, context=context, trigger=trigger, capacity=capacity, extended=extended,
                policy=policy, roles=roles, initial=initial,
                mode=policy["mode"], model=model, root=shared.problem(context["target"]),
                created=time.time_ns()//1_000_000)
    if plan["mode"] == "shadow":
        plan["leadBinding"] = fingerprint(os.environ.get("CODEX_THREAD_ID"))
    if proof_route is not ABSENT:
        check(plan["mode"] == "shadow", "Proof routes require shadow mode.")
        plan["leadRoute"] = validate_route(proof_route)
    plan["scope"] = selection_scope(root, plan)
    with observer_store.database(root, write=True) as db:
        data = current(root, key)
        check(not data["closed"] and len(data["items"])+1 == int(number) and not get(db, sid),
              "Freeze once, before the assignment result.")
        if test:
            check(access["learning"] == "evolve", "Evolve required for selection trials.")
            schedule(db, root, plan, test, plans(db))
        if strategy_policy.eligible(plan) and plan.get("arm") in (None, "C"):
            plan["pending"] = plan["created"]
        db.execute("CREATE TABLE IF NOT EXISTS method_plans(id TEXT PRIMARY KEY, data BLOB)")
        db.execute("INSERT INTO method_plans VALUES(?,?)", (sid, canonical(plan)))
    return dict(session=sid, mode=plan["mode"], arm=plan.get("arm"),
                since=plan.get("pending"), seconds=strategy_policy.allowance(context["budget"])
                if plan.get("pending") else 0, frozen=fingerprint(context), applied=False)


def replay(root, team, db, plan, capacity):
    selected = agent_models.roster(root, team, unavailable=[])
    check("strategist" in selected, "Strategist unavailable.")
    if plan["model"]:
        check(all(plan["model"][key] == value for key, value in selected["strategist"].items()),
              "Strategist settings differ from the frozen team.")
    parent = os.environ.get("CODEX_THREAD_ID", "")
    check(agent_models.THREAD.fullmatch(parent), "Missing host binding.")
    owner = fingerprint(parent)
    if "instance" not in plan:
        active = sum(p.get("owner") == owner and "pending" in p for p in plans(db))
        check(active < min(5, capacity, plan["capacity"], team["maxActiveAgents"])-1, "No free replay slots.")
        plan.update(instance="strategist_s"+secrets.token_hex(10), owner=owner,
                    pending=time.time_ns()//1_000_000, requested=selected["strategist"])
        save(db, plan)
    check(plan["owner"] == owner and plan["requested"] == selected["strategist"],
          "Resume with the issuing lead and original model.")
    agent = agent_models.dispatch(selected)["strategist"]
    if "strategist" not in team["specialists"]:
        agent["roleFile"] = strategy_policy.GUIDE
    agent["spawn"]["task_name"] = plan["instance"]
    return dict(context=plan["context"], roles=plan["roles"], since=plan["pending"],
                role="strategist", instance=plan["instance"], **agent)


def verify_replay(plan, selected, ref):
    check(plan.get("owner") == fingerprint(os.environ.get("CODEX_THREAD_ID", ""))
          and selected.get("strategist") == plan.get("requested") and "instance" in plan,
          "Missing or stale replay issuance.")
    try:
        actual, isolation = agent_models.observed("strategist", ref["id"], ref["since"],
                                                 instance=plan["instance"])
    except agent_models.UNAVAILABLE:
        raise ConfigError("Unverified replay context.") from None
    check(actual == plan["requested"], "Mismatched strategist.")
    plan["isolation"] = isolation
    plan.pop("owner")
    return dict(actual=actual, status="matched")


def update(root, access, team, sid, action, payload=None, *, capacity=5):
    check(enabled(access), "Private observation unavailable.")
    _, key, number = sid.split("/")
    check(session(key, int(number)) == sid, "Invalid selection ID.")
    with observer_store.database(root, write=True) as db:
        plan = get(db, sid)
        check(plan and plan["policy"] == strategy_policy.settings(root), "Missing or stale method plan.")
        data = current(root, key)
        before = not data["closed"] and len(data["items"])+1 == int(number)
        shadow = plan["mode"] == "shadow"
        if action == "assess":
            check(shadow and data["closed"] and "strategistRoute" in plan and "leadRoute" in plan
                  and "routeAssessment" not in plan, "Assess one blind pair once after close.")
            sample = db.execute("SELECT data FROM samples WHERE id=?", (sid,)).fetchone()
            row = parse(sample[0]) if sample else {}
            check(comparability(plan, row, {})["routeComparable"], "A verified blind pair is required.")
            assess_route(plan, payload)
            save(db, plan)
            return dict(recorded=action)
        if action == "result":
            fields(payload, ("result", "overclaim", "repeated"), ("methodOutputs",))
            check(data["closed"] and "assessment" not in plan and payload["result"] in RESULTS
                  and all(payload[k] is None or type(payload[k]) is bool for k in ("repeated", "overclaim")),
                  "Record a categorical assessment once after close.")
            sample = db.execute("SELECT data FROM samples WHERE id=?", (sid,)).fetchone()
            check(sample and parse(sample[0]).get("methodPlan") == fingerprint(plan["context"]),
                  "Missing method observation.")
            if "methodOutputs" in payload:
                observed = parse(sample[0]).get("skillUses", {})
                method_outputs(payload["methodOutputs"], observed)
            plan["assessment"] = payload
            save(db, plan)
            return dict(recorded=action)
        if action == "monitor":
            check(before and not shadow and "chosen" in plan, "Monitor only an ongoing selection.")
            decision = strategy_policy.monitor(plan, payload, time.time_ns()//1_000_000)
            save(db, plan)
            return decision
        if action == "choose":
            check(before and "chosen" not in plan, "Freeze the decision once before recording.")
            plan.pop("pending", None)
            plan["chosen"] = selection(payload, plan["roles"], plan["policy"]["extras"])
            if "explore" in payload:
                check(access["learning"] == "evolve" and not plan.get("test") and not shadow,
                      "Exploration requires independent Evolve assignments.")
                previous = [r["chosen"] for r in plans(db) if r["scope"] == plan["scope"]
                            and "chosen" in r and not r.get("test")]
                used = 1 + sum("explore" in p for p in previous)
                slots = 1 + sum(any(n in desk_skills.OPTIONAL for names in p["methods"].values()
                                    for n in names[1:]) for p in previous)
                check(100 * used <= plan["policy"]["exploration"] * slots, "Exploration quota exhausted.")
        else:
            if shadow:
                sample = db.execute("SELECT data FROM samples WHERE id=?", (sid,)).fetchone()
                check(data["closed"] and "chosen" in plan and sample and "advice" not in plan
                      and parse(sample[0]).get("methodPlan") == fingerprint(plan["context"]),
                      "Shadow replay requires a recorded assignment in a closed round.")
                if action == "replay":
                    return replay(root, team, db, plan, capacity)
            else:
                check(before and plan["mode"] == "adaptive", "No live consultation available.")
            check(action == "advise" and "pending" in plan, "Invalid advice stage.")
            fields(payload, ("selection", "thread", "seconds", "tokens"),
                   ("proofRoute",) if shadow else ("revised",))
            if "proofRoute" in payload:
                plan["strategistRoute"] = validate_route(payload["proofRoute"])
            ref = payload["thread"]
            fields(ref, ("id", "since"))
            check(type(ref["since"]) is int and ref["since"] >= plan.pop("pending"), "Stale handoff.")
            selected = agent_models.roster(root, team, unavailable=[])
            runtime = verify_replay(plan, selected, ref) if shadow else agent_models.verify(selected, "strategist", ref)
            check(runtime["status"] == "matched", "Unverified strategist.")
            check(type(payload["seconds"]) is int and 0 <= payload["seconds"] <= 31536000 and
                  (payload["tokens"] is None or type(payload["tokens"]) is int and payload["tokens"] >= 0),
                  "Invalid advice cost.")
            cost = dict(runtime=runtime["actual"], seconds=payload["seconds"], tokens=payload["tokens"])
            pick = selection(payload["selection"], plan["roles"], plan["policy"]["extras"])
            call = dict(cost, independent=pick)
            if "revised" in payload:
                call["revised"] = selection(payload["revised"], plan["roles"], plan["policy"]["extras"])
            plan.setdefault("calls", []).append(call)
            check(shadow or sum(c["seconds"] for c in plan["calls"]) <=
                  strategy_policy.allowance(plan["context"]["budget"]), "Consultation budget exceeded.")
            plan.setdefault("advice", pick)
            plan.setdefault("advisor", cost)
        save(db, plan)
        return dict(session=sid, recorded=action)


def bind(root, access, item, row):
    """Join only a matching pre-work receipt to the ordinary local observer sample."""
    if root is None or not enabled(access) or strategy_policy.settings(root)["mode"] == "off":
        return
    with observer_store.database(root) as db:
        plan = get(db, row["session"])
    if not plan:
        return
    ctx = plan["context"]
    check(plan["policy"] == strategy_policy.settings(root) and "chosen" in plan
          and all(ctx[k] == item.get(k) for k in ("target", "route", "kind", "revision")),
          "Selection drift. Exclude this attempt from method comparisons.")
    if plan["mode"] == "shadow":
        row["leadMatched"] = (row.get("leadMatched") is True
                              and plan.get("leadBinding") == fingerprint(os.environ.get("CODEX_THREAD_ID")))
    row["methodPlan"] = fingerprint(ctx)
    row["methodResult"] = item["observation"].get("contribution", "unknown")
    lead = item["observation"]["roles"].get("lead", {}).get("runtime", {}).get("actual")
    row["methodScopeMatched"] = bool(lead and selection_scope(root, plan, lead) == plan["scope"])
    if "explore" in plan["chosen"]:
        check(not row["version"], "Cannot explore during another experiment.")
    if plan.get("test"):
        check(access["learning"] == "evolve" and lead, "Evolve and a verified lead required.")
        bind_trial(plan, row, item["observation"]["roles"])


def pending(root, route, kind, target):
    """Do not stack an optional skill comparison on an assigned policy arm."""
    if strategy_policy.settings(root)["mode"] not in ("lead", "adaptive"):
        return None
    with observer_store.database(root) as db:
        for plan in reversed(plans(db)):
            ctx = plan["context"]
            if (ctx["route"], ctx["kind"], ctx["target"]) != (route, kind, target) or not plan.get("test"):
                continue
            _, key, number = plan["session"].split("/")
            data = current(root, key)
            if not data["closed"] and len(data["items"])+1 == int(number):
                return dict(selectionTest=plan["test"], arm=plan["arm"])
    return None


def usable_sample(row):
    """The ordinary observer accepts lead overrides. Method evidence also needs the frozen scope."""
    return row.get("usable") is True and row.get("methodScopeMatched") is True


def comparability(plan, row, official):
    if plan["mode"] != "shadow":
        return {}
    matched = row.get("methodPlan") == fingerprint(plan["context"]) and row.get("methodScopeMatched") is True
    lead = matched and row.get("leadMatched") is True
    team = lead and row.get("teamMatched") is True
    advisor = plan.get("advisor", {})
    reasons = [name for name, ok in (
        ("context", matched), ("lead", lead), ("leadRoute", "leadRoute" in plan),
        ("experiment", not row.get("version")), ("repeat", not row.get("repeatedProblem")),
        ("strategist", bool(advisor)), ("strategistRoute", "strategistRoute" in plan),
        ("isolation", plan.get("isolation") == "verified")) if not ok]
    return dict(routeComparable=not reasons, routeExclusions=reasons, teamComparable=team,
                excludedRoles=row.get("excludedRoles", {}),
                costComparable=team and bool(row.get("costMeasured")) and advisor.get("tokens") is not None
                and advisor.get("seconds", 0) > 0,
                outcomeComparable=lead and bool(row.get("reviewMatched"))
                and official.get("verdict") in ("accepted", "merged", "rejected"))


def reports(root, access, *, key=None, target=None):
    check(enabled(access), "Private observation unavailable.")
    with observer_store.database(root) as db:
        samples = {r["session"]: r for r in observer_store.load(db, "samples")}
        frozen = plans(db)
    out, round_records = [], {}
    for plan in frozen:
        ctx = plan["context"]
        if (key and plan["session"].split("/")[1] != key) or (target and ctx["target"] != target):
            continue
        row = samples.get(plan["session"], {})
        if row.get("methodPlan") != fingerprint(ctx):
            row = {}
        _, round_id, number = plan["session"].split("/")
        if round_id not in round_records:
            round_records[round_id] = current(root, round_id)
        round_data = round_records[round_id]
        official = round_data.get("outcomes", {}).get(number, {}) if row else {}
        items = round_data["items"]
        recorded = items[int(number)-1] if row and len(items) >= int(number) else {}
        end = recorded.get("end")
        elapsed = recorded.get("seconds")
        started = end-elapsed if type(end) is int and type(elapsed) is int else None
        plan.pop("owner", None)
        plan.pop("leadBinding", None)
        plan.update(comparability(plan, row, official))
        out.append(dict(plan, official={k: v for k, v in official.items() if k != "evidence"}, actual=row.get("skillUses"),
                        result=plan.get("assessment", {}).get("result", row.get("methodResult", "unknown")),
                        reviewed=row.get("lesson") == "reviewed" if row else None,
                        experiment=bool(row.get("version")),
                        usable=usable_sample(row), seconds=row.get("seconds"), tokens=row.get("gross"),
                        exit=row.get("routeExit"), proofProgress=row.get("proofProgress"),
                        proofProgressReviewed=row.get("proofProgressReviewed", False),
                        proofProgressComparable=row.get("proofProgressComparable"), roundClosed=round_data["closed"],
                        progressStarted=started, progressEnded=end,
                        agreement=plan["initial"] == plan["advice"]
                        if "advice" in plan else None))
    return out


def progress_samples(reports):
    samples = []
    for r in reports:
        if not r.get("roundClosed"):
            continue
        progress = r.get("proofProgress")
        ctx = r["context"]
        comparable = r.get("proofProgressComparable")
        if comparable is not None:
            # The frozen selection scope includes budget, phase, policy and
            # validated assignment inputs. A changed budget breaks the streak
            # even when the actual roles and methods have not changed.
            comparable = fingerprint([comparable, r["scope"], r["chosen"]["methods"],
                                      sorted((role, sorted(uses)) for role, uses in r["actual"].items())])
        samples.append(proof_progress.sample(round_id=r["session"].split("/")[1], target=ctx["target"],
            revision=ctx["revision"], comparable=comparable, progress=progress,
            seconds=progress.get("researchSeconds") if progress else None,
            reviewed=r.get("proofProgressReviewed", False), started=r.get("progressStarted"), ended=r.get("progressEnded")))
    return samples


def progress_advice(root, reports, target, revision):
    """Include observed native assignments without usable method plans as gaps.

    An earlier bounded streak must not conceal newer measured native work.
    """
    selected = {r["session"]: p for r in reports if r.get("roundClosed")
                for p in progress_samples([r])}
    with observer_store.database(root) as db:
        rows = observer_store.load(db, "samples")
    samples, rounds = [], {}
    for row in rows:
        if row["family"] != "desk":
            continue
        sid = row["session"]
        if sid in selected:
            samples.append(selected[sid])
            continue
        _, key, number = sid.split("/")
        if key not in rounds:
            rounds[key] = current(root, key)
        data = rounds[key]
        if not data["closed"] or len(data["items"]) < int(number):
            continue
        item = data["items"][int(number)-1]
        if item.get("target") and item.get("revision"):
            # An observed assignment without the matched frozen plan is not a
            # comparable measurement, even if a progress report was present.
            samples.append(proof_progress.sample(round_id=key, target=item["target"],
                revision=item["revision"], comparable=None, progress=None, seconds=None))
    return proof_progress.switch_advice(samples, target, revision)


def selection_scope(root, plan, lead=None):
    from lts_research.evaluation import desk_observer
    from lts_research.skills import methods
    ctx = plan["context"]
    desk = desk_observer.context(root, ctx["route"], ctx["kind"], None, lead=lead)
    return fingerprint(["selection-v1", desk, methods.registry(), plan["policy"], plan["model"], plan["trigger"],
                        plan["capacity"], plan["roles"],
                        {k: v for k, v in ctx.items() if k not in ("target", "revision")}])


def schedule(db, root, plan, test, frozen):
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


def bind_trial(plan, row, roles):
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
