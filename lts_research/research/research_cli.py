from pathlib import Path

from lts_research.config import check, parse
from lts_research.editor import positive
from lts_research.research.research import Review, draft, experiment, select
from lts_research.research.scheduler import simulate
from lts_research.store import Store, config_home
from lts_research.lts.target_cli import read_snapshot, require_snapshot


def commands(groups):
    tasks = groups.add_parser("research").add_subparsers(dest="action", required=True)
    lint = tasks.add_parser("preflight", help="static file triage without Lean or network")
    lint.add_argument("file", type=Path)
    lint.add_argument("--reduction", action="store_true")
    for name in ("next", "draft", "review", "simulate", "prepare"):
        cmd = tasks.add_parser(name)
        cmd.add_argument("snapshot", type=Path)
        cmd.add_argument("id")
        if name != "prepare":
            cmd.add_argument("--profile", dest="profileId")
        if name == "prepare":
            from lts_research.research.prepare import options
            options(cmd)
        if name == "next":
            cmd.add_argument("case", type=Path)
            cmd.add_argument("--skill")
            cmd.add_argument("--source-role")
            cmd.add_argument("--role", default="researcher")
        if name == "draft":
            cmd.add_argument("body", type=Path)
        if name == "review":
            cmd.add_argument("--reviewer", required=True)
            cmd.add_argument("--author", required=True)
            cmd.add_argument("--requirements", type=Path)
            cmd.add_argument("--proposal", type=Path)
        if name == "simulate":
            cmd.add_argument("--team", dest="teamId")
            cmd.add_argument("--tokens", required=True, type=positive)
            cmd.add_argument("--seconds", required=True, type=positive)
            cmd.add_argument("--cap", type=positive, default=5)
            cmd.add_argument("--cancel")
            cmd.add_argument("--lost")


def execute(args):
    if args.action == "preflight":
        from lts_research.lts.preflight import inspect
        check(args.file.is_file() and args.file.stat().st_size <= 524288, "Unsupported draft.")
        return inspect(args.file.read_bytes(), args.reduction)
    with Store(args.config_dir or config_home()) as settings:
        run = settings.bind({k: vars(args)[k] for k in ("profileId", "teamId") if vars(args).get(k)},
                            limit=getattr(args, "cap", 5))
    if args.action == "prepare":
        from lts_research.research.prepare import prepare
        return prepare(args, run)
    permissions = run["permissions"]
    recipient = {"review": "reviewer", "draft": "formalizer"}.get(args.action)
    reader = None
    if args.action == "next":
        recipient = args.role
        reader = args.source_role or recipient
        select(permissions, recipient, args.skill)
    if recipient is not None:
        check(recipient in permissions["roles"], "Missing research role.")
    require_snapshot(permissions, reader)
    graph, pin = read_snapshot(args.snapshot)
    row = graph.open(args.id)
    if args.action == "next":
        return dict(experiment(graph, args.id, parse(args.case.read_bytes()), permissions,
                               args.role, args.skill), snapshot=pin)
    if args.action == "simulate":
        return simulate(graph, run, args.id, args.tokens, args.seconds, cancel=args.cancel, lost=args.lost)
    if args.action == "draft":
        return draft(row, args.body.read_text(encoding="utf-8"))
    review = Review(row, args.reviewer, args.author)
    if args.proposal is None:
        return review.original
    check(args.requirements, "Derive requirements before inspecting the proposal.")
    review.derive(args.requirements.read_text(encoding="utf-8"))
    return review.show(parse(args.proposal.read_bytes()))
