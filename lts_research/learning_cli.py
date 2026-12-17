"""Explicit private export to the local observation policy. No automatic scoring."""
from pathlib import Path

from .config import check, parse
from .learning import enabled, export
from .store import Store, config_home
from .vault import archive


def commands(groups):
    cmd = groups.add_parser("learning").add_subparsers(dest="action", required=True).add_parser("export")
    cmd.add_argument("directory", type=Path)
    cmd.add_argument("study", type=Path)
    cmd.add_argument("receipts", type=Path)
    cmd.add_argument("--profile", dest="profileId")
    cmd.add_argument("--team", dest="teamId")


def execute(args):
    with Store(args.config_dir or config_home()) as settings:
        run = settings.bind({k: vars(args)[k] for k in ("profileId", "teamId") if vars(args).get(k)})
    check(enabled(run), "Learning disabled.")
    with archive(args.directory, run["permissions"]["storage"]) as db:
        return export(run, db, parse(args.study.read_bytes()), parse(args.receipts.read_bytes()))
