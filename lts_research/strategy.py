"""Local method advice. The visible lead remains responsible for all dispatch."""
from pathlib import Path

from . import methods, project, strategy_policy as policy
from .store import Store


def commands(groups):
    actions = groups.add_parser("strategy", help="local method selection").add_subparsers(
        dest="action", required=True)
    actions.add_parser("status")
    config = actions.add_parser("configure")
    config.add_argument("mode", choices=policy.MODES)
    config.add_argument("--effort", choices=policy.EFFORT)
    for name in ("extras", "exploration", "retries"):
        config.add_argument("--"+name, type=int)
    preview = actions.add_parser("preview")
    preview.add_argument("target")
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
    if args.role:
        roles = [args.role] if args.role in roles else []
    picks = methods.select(args.gap, roles, failed=args.failed)
    return dict(target=args.target, advice={r: p[:1+settings["extras"]] for r, p in picks.items()},
                applied=False, reviewRequired=True)
