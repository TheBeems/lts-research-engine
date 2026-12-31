from pathlib import Path

from lts_research.config import check, parse
from lts_research.editor import positive
from lts_research.lts.github_evidence import GitHub
from lts_research.store import Store, config_home
from lts_research.lts.verification import Outcomes, Scope, replay


def commands(groups):
    actions = groups.add_parser("verification").add_subparsers(dest="action", required=True)
    site = actions.add_parser("site", help="read an existing official live receipt, no upload")
    site.add_argument("--submission", required=True)
    site.add_argument("--seq", type=positive, required=True)
    site.add_argument("--path", required=True)
    site.add_argument("--sha256", required=True)
    for name in ("freeze", "check"):
        cmd = actions.add_parser(name)
        cmd.add_argument("snapshot", type=Path)
        if name == "freeze":
            cmd.add_argument("target")
            cmd.add_argument("requirements", type=Path)
            cmd.add_argument("--output", type=Path, required=True)
        else:
            cmd.add_argument("plan", type=Path)
            cmd.add_argument("certificate", type=Path)
            cmd.add_argument("--digest", required=True)
            cmd.add_argument("--author", required=True)
    cmd = actions.add_parser("explain")
    mode = cmd.add_mutually_exclusive_group(required=True)
    mode.add_argument("--replay", type=Path)
    mode.add_argument("--pr", type=positive)
    cmd.add_argument("--profile", dest="profileId")
    cmd.add_argument("--team", dest="teamId")
    cmd.add_argument("--head")
    cmd.add_argument("--path")
    cmd.add_argument("--run", type=positive)
    cmd.add_argument("--attempt", type=positive)
    cmd.add_argument("--brief", action="store_true")


def certificate_command(args):
    from lts_research.lts.certificates import freeze, verify
    from lts_research.config import fingerprint
    from lts_research.ledger import canonical
    from lts_research.lts.target_cli import read_snapshot, require_snapshot
    with Store(args.config_dir or config_home()) as settings:
        require_snapshot(settings.bind({})["permissions"])
    graph, pin = read_snapshot(args.snapshot)
    if args.action == "freeze":
        plan = freeze(graph, pin, args.target, parse(args.requirements.read_bytes()))
        with args.output.open("xb") as stream:
            stream.write(canonical(plan))
        return dict(plan=fingerprint(plan), total=plan["total"], target=plan["target"])
    return verify(graph, pin, parse(args.plan.read_bytes()), args.digest, args.author,
                  parse(args.certificate.read_bytes()))


def execute(args):
    if args.action in ("freeze", "check"):
        return certificate_command(args)
    with Store(args.config_dir or config_home()) as settings:
        run = settings.bind({k: vars(args)[k] for k in ("profileId", "teamId") if vars(args).get(k)})
    if args.action == "site":
        from lts_research.lts.site_evidence import inspect
        return inspect(run["permissions"], args.submission, args.seq, args.path, args.sha256)
    worker = run["team"]["workers"].get("ci_reader", {})
    roles = {}
    if args.brief and worker.get("status") == "eligible":
        roles = dict(reader="ci_reader", author="author", reviewer="proof_reviewer")
    if args.replay:
        check(not any((args.head, args.path, args.run, args.attempt)), "Separate replay from live reads.")
        return replay(parse(args.replay.read_bytes()), **roles)
    scope = Scope(args.pr, args.head, args.path)
    def current_permissions():
        with Store(args.config_dir or config_home()) as settings:
            return settings.bind({"profileId": run["profileId"], "teamId": run["teamId"]})["permissions"]

    adapter = GitHub(current_permissions, scope, args.run, args.attempt)
    ledger = Outcomes(scope, **roles)
    event, delay = adapter.poll()
    brief = ledger.observe(event)
    return dict(ledger.explain(), provenance="github", requests=adapter.requests,
                nextPollSeconds=delay, artifactDigest=event.get("artifactDigest"),
                briefs=[brief] if brief else [])
