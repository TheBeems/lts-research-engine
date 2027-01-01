"""Explicit public reads and offline project previews. No automatic dispatch."""
from pathlib import Path
import sys

from lts_research.config import check
from lts_research.editor import positive
from lts_research.store import Store, config_home


def commands(groups):
    wiki = groups.add_parser("wiki", help="read public evidence through an authorized route")
    wiki.add_argument("operation", choices=("problem.brief", "problem.failures", "lemma.search",
                                            "lemma.read", "atlas.target", "atlas.list",
                                            "preview.frontier", "preview.search"))
    wiki.add_argument("subject", nargs="?", default="")
    wiki.add_argument("--role", required=True)
    wiki.add_argument("--profile", dest="profileId")
    wiki.add_argument("--provider", choices=("wiki-mcp", "wiki-http", "lts-cli"))
    wiki.add_argument("--limit", type=positive, default=10)
    wiki.add_argument("--pages", type=positive, default=1)
    wiki.add_argument("--offset", type=int, default=0)
    wiki.add_argument("--state", choices=("ready", "next"), default="next")
    wiki.add_argument("--full", action="store_true")
    wiki.add_argument("--evidence", type=Path, help="new directory for raw public responses")
    wiki.add_argument("--cli-python", type=Path)
    wiki.add_argument("--revision", help="expected Wiki commit@build")
    codex = groups.add_parser("codex", help="preview a team, never dispatch")
    codex.add_argument("action", choices=("preview", "probe"))
    codex.add_argument("--team", required=True)
    codex.add_argument("--compare", type=Path)
    codex.add_argument("--stage", type=Path)


def execute(args):
    with Store(args.config_dir or config_home()) as db:
        if args.group == "codex":
            from lts_research.codex_preview import changes, generate, probe, stage
            team = db.get("team", args.team)["settings"]
            files = generate(team)
            result = dict(team=args.team, files=sorted(files), diff=changes(files, args.compare),
                          launch=False)
            if args.stage:
                stage(files, args.stage)
            if args.action == "probe":
                result["host"] = probe(files, team)
            return result
        run = db.bind({"profileId": args.profileId} if args.profileId else {})
    from lts_research.lts.discovery import Discovery
    from lts_research.lts.reads import Reads
    with Reads() as reads:
        service = Discovery(run, reads, python=args.cli_python or sys.executable)
        if args.operation == "atlas.list":
            check(args.provider in (None, "wiki-http") and not args.offset and not args.subject,
                  "Paged public atlas starts at zero over Wiki HTTP.")
            evidence = service.atlas(args.role, limit=args.limit, pages=args.pages, state=args.state,
                                     revision=args.revision, provider=args.provider)
        else:
            check(args.pages == 1, "Use offset for a single scoped request.")
            evidence = [service.read(args.role, args.operation, args.subject, provider=args.provider,
                                     limit=args.limit, offset=args.offset, state=args.state,
                                     revision=args.revision)]
        if args.evidence:
            args.evidence.mkdir(mode=0o700, parents=True, exist_ok=False)
            for i, record in enumerate(evidence):
                with (args.evidence / f"{i}.json").open("xb") as file:
                    file.write(record.raw)
        return dict(pages=[record.view(args.full) for record in evidence])
