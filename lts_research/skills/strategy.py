"""Local method advice. The visible lead remains responsible for all dispatch."""
from pathlib import Path
import sys
import re

from lts_research.config import check, fields, parse
from lts_research.research import agent_models
from lts_research.skills import methods, strategy_policy as policy
from lts_research import project
from lts_research.evaluation import strategy_log as log
from lts_research.store import Store


def commands(groups):
    actions = groups.add_parser("strategy", help="local method selection").add_subparsers(
        dest="action", required=True)
    actions.add_parser("status")
    actions.add_parser("evaluate").add_argument("--limit", type=int, default=100)
    for name in ("start", "choose", "monitor", "signal", "result", "assess", "replay", "advise"):
        action = actions.add_parser(name)
        if name == "start":
            action.add_argument("--extended", action="store_true")
            action.add_argument("--trigger", choices=policy.TRIGGERS)
            action.add_argument("--test", choices=("AB", "BC"))
        action.add_argument("round")
        action.add_argument("number", type=int)
    actions.add_parser("history").add_argument("target")
    actions.add_parser("compare").add_argument("round")
    config = actions.add_parser("configure")
    config.add_argument("mode", choices=policy.MODES)
    config.add_argument("--effort", choices=policy.EFFORT)
    for name in ("extras", "exploration", "retries"):
        config.add_argument("--"+name, type=int)
    preview = actions.add_parser("preview")
    preview.add_argument("target")
    preview.add_argument("--domain")
    preview.add_argument("--evidence", action="store_true", help="bounded public theorem packet")
    preview.add_argument("--gap", nargs="+", default=[])
    preview.add_argument("--failed", nargs="*", default=[])
    preview.add_argument("--role", choices=methods.ROLES)
    preview.add_argument("--source-query", help="optional local OpenAI Math literature query")
    preview.add_argument("--source-revision", help="use an exact cached public snapshot")
    preview.add_argument("--wst-query", help="optional local pinned WST Collatz lab query")
    preview.add_argument("--principle-query", help="general witness preservation principles")
    preview.add_argument("--structural-query", help="optional local pinned structural atlas query")
    preview.add_argument("--cfsg-query", help="optional local pinned CFSG and applications reference query")
    preview.add_argument("--witness-query", help="private local structural recall search")
    preview.add_argument("--witness-contract", help="optional current project experiment JSON contract")
    preview.add_argument("--obstruction-atlas", action="store_true", help="only locally indexed obstruction declarations")
    preview.add_argument("--proof-progress", metavar="REVISION", help="optional private proof-progress advice for an exact public revision")


def execute(args):
    root = project.project_root(args.project or Path.cwd())
    with Store(project.settings(root), readonly=True) as db:
        run = db.bind({})
        team = db.get("team", run["teamId"])["settings"]
    if args.action == "configure":
        return policy.configure(root, {k: v for k, v in vars(args).items() if k in policy.DEFAULT and v is not None})
    settings = policy.settings(root)
    if args.action == "evaluate":
        from lts_research.evaluation import strategy_trials
        return strategy_trials.evaluate(log.reports(root, run["permissions"]), args.limit)
    try:
        roles = [r for r in agent_models.roster(root, team, unavailable=[]) if r in methods.ROLES]
    except agent_models.UNAVAILABLE:
        roles = ["lead"]
    if run["team"]["effectiveLimit"] <= 1:
        roles = ["lead"]
    extra = policy.specialist(root, team) if "strategist" in roles else None
    if args.action == "status":
        return dict(settings=settings, capacity=run["team"]["effectiveLimit"], available=roles,
                    strategist=extra, started=False)
    access = run["permissions"]
    if args.action in ("history", "compare"):
        return dict(selections=log.reports(root, access, key=getattr(args, "round", None),
                                            target=getattr(args, "target", None)))
    if args.action != "preview":
        sid = log.session(args.round, args.number)
        payload = None
        if args.action != "replay":
            raw = sys.stdin.buffer.read(16385)
            check(len(raw) <= 16384, "Selection input too large.")
            payload = parse(raw)
        if args.action == "signal":
            from lts_research.evaluation.strategy_discovery import signal
            return signal(root, access, sid, payload)
        if args.action == "start":
            fields(payload, ("context", "initial"), ("proofRoute",))
            result = log.start(root, access, sid, payload["context"], payload["initial"], roles, model=extra,
                               proof_route=payload.get("proofRoute", log.ABSENT),
                               test=args.test, extended=args.extended, trigger=args.trigger, capacity=run["team"]["effectiveLimit"])
            # Shadow must retain the original pre-work evidence, never introduce
            # a fresh reference at replay/start after the independent choice.
            if settings["mode"] in ("lead", "adaptive") and not args.test:
                from lts_research.skills import cfsg_sources, structural_sources
                c = payload["context"]
                result.update(cfsg_sources.optional(c["target"], [c["gap"]], domain=c["domain"]))
                result.update(structural_sources.optional([c["gap"]]))
                from lts_research.research import structural_recall
                try:
                    result["privateStructure"] = structural_recall.preview(root, access, c["target"], c["gap"])
                except structural_recall.SAFE:
                    result["privateStructure"] = dict(status="unavailable", applied=False, verified=False)
            return result
        if args.action == "replay":
            check("strategist" in roles, "No strategist slot.")
        return log.update(root, access, team, sid, args.action, payload,
                          capacity=run["team"]["effectiveLimit"])
    if args.role:
        roles = [args.role] if args.role in roles else []
    evidence = {}
    rows = None
    if settings["mode"] in ("lead", "adaptive") and log.enabled(access):
        rows = log.reports(root, access)
        if not args.gap:
            previous = next((r["context"] for r in reversed(rows)
                             if r["usable"] and r["context"]["target"] == args.target), None)
            if previous:
                args.gap = [previous["gap"]]
                args.domain = args.domain or previous["domain"]
        if args.gap and access["learning"] == "evolve":
            from lts_research.evaluation import strategy_trials
            evidence = strategy_trials.evidence(rows, args.gap[0], args.domain)
    sources = {}
    query = getattr(args, "source_query", None)
    pin = getattr(args, "source_revision", None)
    check(query is not None or pin is None, "A source revision requires an explicit local source query.")
    if query is not None:
        from lts_research.skills.math_sources import search
        sources["sourceDiscovery"] = search(root, query, pin=pin)
    if getattr(args, "principle_query", None) is not None:
        from lts_research.skills import witness_principles
        sources["principleDiscovery"] = witness_principles.search(args.principle_query)
    from lts_research.skills import wst_sources
    wst_query = getattr(args, "wst_query", None)
    if wst_query is not None or (args.gap and wst_sources.COLLATZ.fullmatch(args.target)):
        wst = wst_sources.search(args.target, args.gap, query=wst_query)
        if wst_query is not None or wst["entries"]:
            sources["wstDiscovery"] = wst
    from lts_research.skills import cfsg_sources
    sources.update(cfsg_sources.optional(args.target, args.gap, domain=args.domain,
                                         query=getattr(args, "cfsg_query", None)))
    from lts_research.skills import structural_sources
    sources.update(structural_sources.optional(args.gap, query=getattr(args, "structural_query", None)))
    if getattr(args, "evidence", False):
        from lts_research.skills.strategy_evidence import packet
        sources["theoremEvidence"] = packet(sources)
    # This private result is intentionally never part of the public theorem
    # packet, the frozen selection record, or a native shadow replay.
    witness_query = getattr(args, "witness_query", None)
    witness_path = getattr(args, "witness_contract", None)
    atlas_only = getattr(args, "obstruction_atlas", False)
    if witness_query is not None or witness_path is not None or atlas_only:
        from lts_research.research import structural_recall
        current = None
        if witness_path is not None and access.get("storage") in ("vault", "vault-read") and settings["mode"] != "off":
            current = structural_recall.load_query(root, witness_path)
        allowed = access if settings["mode"] != "off" else {"storage":"none"}
        sources["privateStructure"] = structural_recall.preview(root, allowed, args.target,
            witness_query or "", current=current, atlas_only=atlas_only)
        sources["privateStructure"]["evaluationOnly"] = settings["mode"] == "shadow"
    progress_revision = getattr(args, "proof_progress", None)
    if progress_revision is not None:
        check(re.fullmatch("[a-f0-9]{40}", progress_revision), "Pin the exact proof-progress revision.")
        # Explicit request only. Neither advice nor missing data changes picks.
        from lts_research.memory import dot_observer
        native = dot = None
        if log.enabled(access) and settings["mode"] != "off":
            native = log.progress_advice(root, rows if rows is not None else log.reports(root, access), args.target, progress_revision)
            dot = dot_observer.progress_advice(root, access, args.target, progress_revision)
        sources["proofProgress"] = dict(native=native, dot=dot, applied=False)
    if not args.gap:
        return dict(target=args.target, advice={}, need="Confirm the current gap with --gap.", applied=False) | sources
    picks = methods.select(args.gap, roles, failed=args.failed, evidence=evidence)
    return dict(target=args.target, advice={r: p[:1+settings["extras"]] for r, p in picks.items()},
                applied=False, reviewRequired=True) | sources
