"""Offline commands for imported, content-addressed snapshots."""
import sys

from lts_research.config import check, fields, fingerprint, parse
from lts_research.ledger import canonical
from lts_research.research.planning import plan, rank
from lts_research.store import Store, config_home
from lts_research.lts.targets import Graph


def read_snapshot(path, expected=None):
    envelope = parse(path.read_bytes())
    fields(envelope, ("snapshot", "sha256"))
    pin = fingerprint(envelope["snapshot"])
    check(envelope["sha256"] == pin and (expected is None or pin == expected),
          "Snapshot digest mismatch.")
    return Graph(envelope["snapshot"]), pin


def require_snapshot(access, reader=None):
    roles = access["roles"]
    if reader is not None:
        check(reader in roles, "Unknown snapshot reader.")
        roles = {reader: roles[reader]}
    routes = [role["operations"]["problem.search"] for role in roles.values()
              if "problem.search" in role["operations"]]
    check(access["providers"].get("snapshot") == "eligible"
          and any(route["primary"] == "snapshot" or "snapshot" in route["fallbacks"]
                  for route in routes), "Select a profile with a snapshot search route.")


def execute(args):
    with Store(args.config_dir or config_home()) as db:
        choices = {k: vars(args)[k] for k in ("profileId", "teamId", "researchMode", "searchStrategy")
                   if vars(args).get(k) is not None}
        run = db.bind(choices)
    access = run["permissions"]
    require_snapshot(access)
    if args.group == "snapshot":
        if args.action == "sample":
            from lts_research.evaluation.target_fixture import demo
            data = demo()
        else:
            data = parse(args.file.read_bytes())
        graph = Graph(data)
        pin = fingerprint(data)
        rows = graph.all()
        payload = canonical(dict(snapshot=data, sha256=pin))
        with args.output.open("xb") as stream:
            stream.write(payload)
        return dict(sha256=pin, revision=graph.revision, completePages=graph.complete,
                    discovered=len(rows), eligible=sum(r["eligible"] for r in rows),
                    invalid=sum(r["progress"] is None for r in rows))
    graph, pin = read_snapshot(args.file, args.pin)
    if args.action == "open":
        row = graph.open(args.id)
        if args.raw:
            sys.stdout.buffer.write(row["statement"].encode())
            return None
        return row
    if args.action == "explain":
        return dict(graph.explain(args.id), snapshot=pin)
    if args.action == "plan":
        return dict(plan(graph, run, args.id, args.tokens, args.seconds, args.blocker, args.opening),
                    snapshot=pin)
    context = {}
    if args.context and args.assigned is None:
        context = parse(args.context.read_bytes())
        fields(context, ("snapshot",), ("owner", "priority"))
        check(context.pop("snapshot") == pin, "Wrong ranking context.")
    result = rank(graph, run, args.assigned, **context)
    result["total"] = len(result["candidates"])
    result["candidates"] = result["candidates"][:args.limit]
    return dict(result, snapshot=pin, revision=graph.revision, completePages=graph.complete)
