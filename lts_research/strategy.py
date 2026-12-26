"""Local method advice. The visible lead remains responsible for all dispatch."""
from pathlib import Path
import sys

from .config import check, fields, parse
from . import strategy_log as log, strategy_trials

from . import methods, project, strategy_policy as policy
from .store import Store


def commands(groups):
    actions = groups.add_parser("strategy", help="local method selection").add_subparsers(
        dest="action", required=True)
    actions.add_parser("status")
    for name in ("start", "choose", "monitor", "signal", "replay", "advise"):
        action = actions.add_parser(name)
        if name == "start":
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
    preview.add_argument("--gap", nargs="+", required=True)
    preview.add_argument("--failed", nargs="*", default=[])
    preview.add_argument("--role", choices=methods.ROLES)


def execute(args):
    root = project.project_root(args.project or Path.cwd())
    with Store(project.settings(root), readonly=True) as db:
        run = db.bind({})
        team = db.get("team", run["teamId"])["settings"]
    if args.action == "configure":
        return policy.configure(root, {k: v for k, v in vars(args).items() if k in policy.DEFAULT and v is not None})
    settings = policy.settings(root)
    roles = ["lead", *team["specialists"]]
    extra = policy.specialist(root, team)
    if extra and "strategist" not in roles:
        roles.append("strategist")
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
            from .strategy_discovery import signal
            return signal(root, access, sid, payload)
        if args.action == "start":
            fields(payload, ("context", "initial"))
            return log.start(root, access, sid, payload["context"], payload["initial"], roles, model=extra,
                             test=args.test, trigger=args.trigger, capacity=run["team"]["effectiveLimit"])
        return log.update(root, access, team, sid, args.action, payload)
    if args.role:
        roles = [args.role] if args.role in roles else []
    evidence = {}
    if settings["mode"] in ("lead", "adaptive") and log.enabled(access):
        evidence = strategy_trials.evidence(log.reports(root, access), args.gap[0], args.domain)
    picks = methods.select(args.gap, roles, failed=args.failed, evidence=evidence)
    return dict(target=args.target, advice={r: p[:1+settings["extras"]] for r, p in picks.items()},
                applied=False, reviewRequired=True)
