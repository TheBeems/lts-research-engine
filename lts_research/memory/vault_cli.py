"""Explicit paths only. No implicit archive creation or background indexing."""
from pathlib import Path
import sys

from lts_research.config import parse
from lts_research.ledger import digest
from lts_research.store import Store, config_home
from lts_research.lts.target_cli import read_snapshot, require_snapshot
from lts_research.memory.vault import access, actor, archive, target, transfer


def commands(groups):
    tasks = groups.add_parser("vault").add_subparsers(dest="action", required=True)
    for name in ("init", "record", "import", "rebuild", "search", "resume", "artifact"):
        cmd = tasks.add_parser(name)
        cmd.add_argument("directory", type=Path)
        cmd.add_argument("--profile", dest="profileId")
        if name == "import":
            cmd.add_argument("destination", type=Path)
            cmd.add_argument("--dry-run", action="store_true")
        if name == "search":
            cmd.add_argument("phrase")
        if name in ("resume", "artifact"):
            cmd.add_argument("attempt")
        if name in ("record", "resume"):
            cmd.add_argument("snapshot", type=Path)
            cmd.add_argument("target")
            cmd.add_argument("--assumptions", required=True)
        if name == "record":
            cmd.add_argument("entry", type=Path)
            cmd.add_argument("artifact", type=Path)
            cmd.add_argument("--decision", type=Path)
            cmd.add_argument("--team", dest="teamId")


def execute(args):
    with Store(args.config_dir or config_home()) as settings:
        run = settings.bind({k: vars(args)[k] for k in ("profileId", "teamId") if vars(args).get(k)})
    mode = run["permissions"]["storage"]
    action = args.action
    if action == "import":
        return transfer(args.directory, args.destination, mode, args.dry_run)
    write = action in ("init", "record", "rebuild")
    access(mode, write)
    if action in ("record", "resume"):
        require_snapshot(run["permissions"])
        graph, pin = read_snapshot(args.snapshot)
        current = target(graph.open(args.target), pin, args.assumptions)
    with archive(args.directory, mode, create=action == "init", write=write) as db:
        if action == "init":
            return dict(created=True)
        if action == "record":
            entry = parse(args.entry.read_bytes())
            person = actor(run, entry["worker"], entry["role"], entry["task"])
            data = args.artifact.read_bytes()
            item = dict(v=1, target=current, actor=person, artifact=digest(data),
                        facts=entry["facts"], usage=entry["usage"])
            if args.decision:
                from lts_research.evaluation.decisions import capture, enabled
                from lts_research.config import check
                check(enabled(run), "Learning disabled.")
                item["observation"] = capture(run, item, parse(args.decision.read_bytes()))
            return dict(attempt=db.append(item, data), artifact=item["artifact"])
        if action == "rebuild":
            return dict(indexed=db.rebuild())
        if action == "search":
            return dict(hits=db.search(args.phrase))
        if action == "artifact":
            sys.stdout.buffer.write(db.blob(db.read(args.attempt)["artifact"]))
            return None
        return db.resume(args.attempt, current)
