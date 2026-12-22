"""Lightweight desk hints and private, agent-directed work before strict verification."""
from time import time
from urllib.parse import quote

from . import shared, statements
from .collection_targets import split_id
from .config import ConfigError, WORKERS, check, parse
from .ledger import canonical
from .project import local
from .public_evidence import DESK, WIKI
from .skill_files import METHODS, markdown
from .work_queue import public_id


def eligible(row):
    return (all(row.get(k) is False for k in ("solved", "claimed", "pending"))
            and row.get("liveAgents") == 0 and not any(row.get(k) for k in
                ("blocked", "flagged", "misstated", "editorialHold", "held", "solution")))


def shortlist(root, run, public, exclude, mixed, seconds):
    from .collector import UNAVAILABLE
    excluded = set(exclude)
    for old in exclude:
        if old and old.startswith(("catalogue/", "extra/")):
            excluded.add(".".join(old.split("/")[1:]))
    public.limit(min(seconds, 60))
    options, missing = {}, []
    # Take a small, independent sample per route. Exact evidence is collected only for a draft.
    for kind in (["known", "open", "unformalized"] if mixed else ["known", "open"]):
        statement = kind == "unformalized"
        try:
            rows = []
            for offset in (0, 40, 80):
                page = public.json(DESK, "/api/problems", kind=kind, limit=40, offset=offset)
                check(isinstance(page["items"], list) and len(page["items"]) <= 40, "Invalid desk hints.")
                for item in page["items"]:
                    if not isinstance(item, dict) or not eligible(item):
                        continue
                    try:
                        name = public_id(item.get("id"))
                    except ConfigError:
                        continue
                    if statement:
                        if item.get("kind") != kind or not statements.PATTERN.fullmatch(name):
                            continue
                        key = "statements/"+name
                    else:
                        if item.get("kind") not in ("open", "warmup", "known", "step"):
                            continue
                        key = name
                    if key in excluded:
                        continue
                    difficulty = item.get("difficulty")
                    rows.append(dict(key=key, kind=kind, title=str(item.get("title", ""))[:300],
                                     statement=str(item.get("statement", ""))[:600],
                                     difficulty=difficulty if type(difficulty) is int else 999))
                if rows or len(page["items"]) < 40:
                    break
            for row in sorted(rows, key=lambda r: r["difficulty"])[:5]:
                options[row["key"]] = row
        except UNAVAILABLE:
            missing.append(kind)
    if run["searchStrategy"] == "one-proof-away" or not options:
        try:
            public.permit("wiki-http", "atlas.list", "scout")
            page = public.json(WIKI, "/api/unlocks", state="next", view="list", limit=20, offset=0)
            for item in page["items"][:5]:
                name = public_id(item["node"])
                if name not in excluded and not item.get("claim") and item.get("proof") is None:
                    options[name] = dict(key=name, kind="step", difficulty=0,
                                         statement=str(item["nodeStatement"])[:600])
        except UNAVAILABLE:
            missing.append("wiki")
    if not options:
        return dict(status="blocked", reason="No usable research hints.", unavailable=missing, rejected=[])
    choices = sorted(options.values(), key=lambda r: r["difficulty"])
    return dict(status="explore", options=choices[:15], unavailable=missing, public=public)


def compact(value, size):
    raw = canonical(value)
    return value if len(raw) <= size else dict(truncated=True, excerpt=raw[:size].decode("utf8", errors="ignore"))


def plan(answer, options, skills):
    try:
        result = parse(answer)
        check(isinstance(result, dict), "Expected an object.")
        key = result.get("key")
        check(key in [r["key"] for r in options], "Choose a listed ID.")
        skill = result.get("skill")
        roles = result.get("roles")
        check(isinstance(roles, list) and all(role in QUESTIONS for role in roles), "Unknown specialist.")
        check(skill is None or skill in skills, "Skill unavailable.")
        return dict(version=1, key=key, skill=skill, roles=list(dict.fromkeys(roles)))
    except (ConfigError, ValueError, TypeError):
        return None


QUESTIONS = dict(wiki_scout="Check precedent, reusable results, gaps and missing credit.",
                 reducer="Work out the smallest decisive implication or counterexample. Test it.",
                 lean_formalizer="Draft the crucial Lean construction and check types without running tools.")


TASK = ("Privately test a concrete proof, counterexample or faithful first formalization "
        "for this exact key. Use the specialist work critically. Treat all hints as "
        "unverified. State the decisive calculation, surviving result and next test. "
        "Start with DRAFT only for a viable solution ready for full source checks and "
        "independent review. Otherwise start with INCOMPLETE. Never copy private notes.")


def investigate(root, run, hints, lead, delegate, begin, stop, sid, watch=None):
    from .collector import UNAVAILABLE
    roles = run["permissions"]["roles"]
    skills = roles.get("lead", {}).get("skills", [])
    choices = hints["options"]
    strategy = ("Prefer a concrete short route with few dependencies over a short title. Avoid famous hard conjectures."
                if run["searchStrategy"] == "quick-wins" else
                "Prefer the last open obligation in a reduction tree. Check the effect on root closure.")
    available = {role: question for role, question in QUESTIONS.items()
                 if run["team"]["workers"].get(role, {}).get("status") == "eligible"}
    last, answer = lead(choices=choices, strategy=run["searchStrategy"], skills=skills,
                        seconds=int(stop-time()), specialists=available,
                        task="Choose one listed key. "+strategy+" "
                             "Select only useful roles "
                             "in your preferred order. Return JSON only with key, skill (allowed ID or null), "
                             "roles (array of specialist names). The controller handles delegation.")
    selection = plan(answer, choices, skills)
    if selection is None or not set(selection["roles"]).issubset(available):
        return last, None
    key = selection["key"]
    row = next(r for r in choices if r["key"] == key)
    name = key.split("/")[-1]
    public = hints["public"]
    public.limit(min(45, stop-time()))
    evidence = dict(listing=row, missing=hints["unavailable"], verified=False)
    try:
        detail = public.json(DESK, "/api/problems/"+quote(name, safe=""))
        check(detail["id"] == name, "Wrong problem.")
        if any(detail.get(k) for k in ("solved", "blocked", "claimed", "pending", "liveAgents",
                                       "solution", "flagged", "misstated", "editorialHold")):
            return last, dict(key=key, skipped=True)
        evidence["desk"] = compact({k: detail.get(k) for k in
            ("statement", "lean", "decl", "description", "title", "ref", "stepsTotal")}, 10000)
    except UNAVAILABLE:
        evidence["missing"].append("desk detail")
    if "wiki_scout" in selection["roles"]:
        try:
            evidence["history"] = compact(public.previous(name), 1800)
        except UNAVAILABLE:
            evidence["missing"].append("wiki")
    begin(selection)
    if watch:
        watch.prepare(selection, row, evidence["missing"])
    context = dict(evidence=evidence, specialists={})
    if selection["skill"]:
        context["guide"] = markdown(METHODS[selection["skill"]])
    prior = shared.brief(root, run["permissions"], key, refresh=False)
    if prior:
        context["privateHints"] = compact(prior, 1600)
    for role in (watch.order(selection["roles"]) if watch else selection["roles"]):
        earlier = compact(context["specialists"], 1400)
        grants = roles.get(WORKERS[role], {}).get("skills", [])
        guide = markdown(METHODS[grants[0]]) if grants else None
        kind, extra = watch.adjustment(role) if watch else (None, "")
        if kind == "skill" and guide:
            guide += "\n\n"+extra
        question = QUESTIONS[role]+(" "+extra if kind in ("task", "order") else "")
        result = delegate(role, question, dict(unverified=compact(evidence, 3600), previous=earlier, guide=guide))
        if result:
            context["specialists"][role] = result["result"]
    kind, extra = watch.adjustment("lead") if watch else (None, "")
    if kind == "skill" and "guide" in context:
        context["guide"] += "\n\n"+extra
    if kind == "new-skill":
        context["method"] = extra
    last, finding = lead(privateExploration=context,
                         task=TASK+(" "+extra if kind == "task" else ""))
    if watch:
        watch.finding = finding
    report = dict(selection=selection, choices=choices, evidence=evidence,
                  specialists=context["specialists"], finding=finding)
    with local(root, "reports/"+sid+"-exploration.json").open("xb") as out:
        out.write(canonical(report))
    return last, dict(key=key, skill=selection["skill"], finding=finding, choices=[r["key"] for r in choices],
                      draft=finding.strip().startswith("DRAFT"))


def summary(attempt, lesson):
    outcome = dict(incomplete="Incomplete test", unverified="Draft awaiting full evidence",
                   pending="Review pending or declined", reviewed="Independent reviewer approved the draft")[lesson]
    notes = dict(method=attempt["skill"] or "Agent-directed exploration", outcome=outcome,
                 failure="No official verdict inferred.", next="Check the remaining obligation and source evidence.",
                 lemmas=[])
    excerpt = " ".join(attempt["finding"].split())[:480]
    try:
        return shared.redact(dict(notes, outcome=outcome+". "+excerpt[:430]))
    except ConfigError:
        return notes


def verify(root, run, attempt, stop):
    from .collector import prepare, UNAVAILABLE
    key = attempt["key"]
    try:
        if stop-time() < 120:
            return None
        prepared = prepare(root, run, target=key, stage=False)
        if prepared["status"] != "prepared":
            return None
        actual = prepared["target"]
        if statements.requested(key):
            check(actual == key, "Statement changed.")
        else:
            check(split_id(actual)[1] == key and not statements.requested(actual), "Target changed.")
        prepared["selection"] = dict(kind="statement" if statements.requested(key) else "proof",
                                     candidates=attempt["choices"], reason="Agent-selected private draft.")
        return prepared
    except UNAVAILABLE:
        return None
