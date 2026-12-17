from pathlib import Path

from .config import check, parse
from .editor import positive
from .github_evidence import GitHub
from .store import Store, config_home
from .verification import Outcomes, Scope, replay


def commands(groups):
    cmd = groups.add_parser("verification").add_subparsers(dest="action", required=True).add_parser("explain")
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


def execute(args):
    with Store(args.config_dir or config_home()) as settings:
        run = settings.bind({k: vars(args)[k] for k in ("profileId", "teamId") if vars(args).get(k)})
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
