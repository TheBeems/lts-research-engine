"""Explicit private export to the local observation policy. No automatic scoring."""
from pathlib import Path

from lts_research.config import check, parse
from lts_research.evaluation.learning import enabled, export
from lts_research.store import Store, config_home
from lts_research.memory.vault import archive


def commands(groups):
    actions = groups.add_parser("learning").add_subparsers(dest="action", required=True)
    actions.add_parser("progress")
    actions.add_parser("outcomes").add_argument("observations", type=Path)
    cmd = actions.add_parser("register")
    cmd.add_argument("study", type=Path)
    cmd.add_argument("--output", type=Path, required=True)
    cmd = actions.add_parser("compare")
    cmd.add_argument("plan", type=Path)
    cmd.add_argument("observations", type=Path)
    cmd.add_argument("--digest", required=True)
    cmd = actions.add_parser("export")
    cmd.add_argument("directory", type=Path)
    cmd.add_argument("study", type=Path)
    cmd.add_argument("receipts", type=Path)
    cmd.add_argument("--profile", dest="profileId")
    cmd.add_argument("--team", dest="teamId")


def execute(args):
    with Store(args.config_dir or config_home()) as settings:
        if args.action == "progress":
            from lts_research.evaluation.progress import progress
            check(args.project, "Use a private project.")
            run = settings.bind({})
            check(enabled(run), "Learning disabled.")
            return progress(args.project) | dict(mode=run["permissions"]["learning"])
        if args.action in ("register", "compare", "outcomes"):
            from time import time
            from lts_research.evaluation.comparison import compare, observer, register
            from lts_research.config import fingerprint
            from lts_research.ledger import canonical
            observer(settings)
            if args.action == "outcomes":
                from lts_research.lts.outcomes import outcomes
                return outcomes(parse(args.observations.read_bytes()), int(time()))
            if args.action == "register":
                plan = register(settings, parse(args.study.read_bytes()), int(time()))
                with args.output.open("xb") as stream:
                    stream.write(canonical(plan))
                return dict(plan=fingerprint(plan), arms=plan["arms"], roots=len(plan["assignments"]))
            return compare(settings, parse(args.plan.read_bytes()), args.digest,
                           parse(args.observations.read_bytes()), int(time()))
        run = settings.bind({k: vars(args)[k] for k in ("profileId", "teamId") if vars(args).get(k)})
    check(enabled(run), "Learning disabled.")
    with archive(args.directory, run["permissions"]["storage"]) as db:
        return export(run, db, parse(args.study.read_bytes()), parse(args.receipts.read_bytes()))
