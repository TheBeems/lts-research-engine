"""Local method advice. The visible lead remains responsible for all dispatch."""
from pathlib import Path

from . import methods, project
from .store import Store


def commands(groups):
    actions = groups.add_parser("strategy", help="local method selection").add_subparsers(
        dest="action", required=True)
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
    roles = ["lead", *team["specialists"]]
    if args.role:
        roles = [args.role] if args.role in roles else []
    return dict(target=args.target, advice=methods.select(args.gap, roles, failed=args.failed),
                applied=False, reviewRequired=True)
