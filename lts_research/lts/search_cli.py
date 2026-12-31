"""CLI and read-only newline-delimited MCP facade over the same search service."""
from contextlib import ExitStack
from pathlib import Path
import sqlite3
import sys

from lts_research.lts.catalogue import SQLite, build, from_snapshot
from lts_research.config import ConfigError, check, parse
from lts_research.editor import positive
from lts_research.ledger import canonical
from lts_research.lts.reads import Reads
from lts_research.lts.search import Search, authorize
from lts_research.store import Store, config_home


def commands(groups):
    group = groups.add_parser("catalogue", help="offline index and read-only providers")
    tasks = group.add_subparsers(dest="action", required=True)
    for name in ("build", "index-public", "search", "detail", "serve"):
        cmd = tasks.add_parser(name)
        cmd.add_argument("file", type=Path)
        cmd.add_argument("--profile", dest="profileId")
        cmd.add_argument("--role", default="researcher")
        cmd.add_argument("--pin")
        if name in ("build", "index-public"):
            cmd.add_argument("--output", type=Path, required=True)
        else:
            cmd.add_argument("--provider", choices=("sqlite", "snapshot", "hawktalk"),
                             help="local sqlite or snapshot. Hawktalk search moved to native chat")
        if name == "search":
            cmd.add_argument("query")
            cmd.add_argument("--size", type=positive, default=5)
            cmd.add_argument("--offset", type=int, default=0)
            cmd.add_argument("--details", type=int, default=0, help="expected expansions for adaptive mode")
        if name == "detail":
            cmd.add_argument("id")


def tools(detail):
    integer = {"type": "integer", "minimum": 0}
    schemas = {"search": {"query": {"type": "string"}, "size": dict(integer, minimum=1, maximum=100),
                          "offset": integer, "details": integer}}
    if detail:
        schemas["detail"] = {"id": {"type": "string"}}
    return [dict(name="problem_" + name, description="Read local catalogue " + name,
                 annotations={"readOnlyHint": True},
                 inputSchema=dict(type="object", properties=props, required=[next(iter(props))],
                                  additionalProperties=False)) for name, props in schemas.items()]


def serve(service, permitted, stdin, stdout):
    listed = tools(service.provider.detail_available)
    initialized = False
    for line in stdin:
        key = None
        try:
            msg = parse(line)
            check(isinstance(msg, dict) and msg.get("jsonrpc") == "2.0", "Invalid request.")
            if "id" not in msg:
                continue
            key = msg["id"]
            method, params = msg["method"], msg.get("params", {})
            check(isinstance(params, dict), "Invalid arguments.")
            if method == "initialize":
                version = params.get("protocolVersion")
                if version not in ("2024-11-05", "2025-03-26", "2025-06-18"):
                    version = "2025-06-18"
                result = dict(protocolVersion=version, capabilities={"tools": {}},
                              serverInfo={"name": "lts-research", "version": "1"})
                initialized = True
            elif method == "ping":
                result = {}
            else:
                check(initialized and permitted(), "Permissions changed or session uninitialized.")
                if method == "tools/list":
                    result = dict(tools=listed)
                elif method == "tools/call":
                    check(params["name"] in [t["name"] for t in listed], "Unavailable operation.")
                    op = params["name"].removeprefix("problem_")
                    payload = service.call(op, params.get("arguments", {}))
                    result = dict(content=[dict(type="text", text=canonical(payload).decode())])
                else:
                    raise ConfigError("Unsupported method.")
            reply = dict(jsonrpc="2.0", id=key, result=result)
        except (ValueError, KeyError, TypeError, OSError, sqlite3.Error) as exc:
            message = str(exc) if isinstance(exc, ConfigError) else "Request rejected."
            reply = dict(jsonrpc="2.0", id=key, error=dict(code=-32602, message=message))
        stdout.write(canonical(reply) + b"\n")
        stdout.flush()


def execute(args):
    with ExitStack() as stack:
        db = stack.enter_context(Store(args.config_dir or config_home()))
        overrides = {"profileId": args.profileId} if args.profileId else {}
        run = db.bind(overrides)
        if args.action == "index-public":
            from lts_research.lts.public import listing
            authorize(run, args.role, "sqlite")
            check(args.pin is None, "A listing cannot supply a research snapshot pin.")
            check(not args.output.exists() and not args.output.is_symlink(), "Choose a new public database.")
            source = listing(args.file)
            with args.output.open("xb"):
                pass
            return dict(build(args.output, source), scope="discovery-only",
                        adjusted=sum(r["previewAdjusted"] for r in source.rows))
        if args.action == "build":
            prefs = authorize(run, args.role, "sqlite")
            return build(args.output, from_snapshot(args.file, args.pin), prefs["incrementalSync"])
        grants = run["permissions"]["roles"].get(args.role, {}).get("operations", {})
        name = args.provider or grants.get("problem.search", {}).get("primary")
        check(name in ("sqlite", "snapshot", "hawktalk"), "No local provider for this role.")
        authorize(run, args.role, name)
        check(name != "hawktalk", "Use official lts_find_problems in chat or explicitly select sqlite or snapshot.")
        if name == "sqlite":
            source = SQLite(args.file)
        else:
            source = from_snapshot(args.file)
        check(args.pin is None or args.pin == source.pin, "Wrong catalogue pin.")
        session = Search(source, run, args.role, "local", stack.enter_context(Reads()))
        if args.action == "serve":
            return serve(session, lambda: db.bind(overrides)["digest"] == run["digest"],
                         sys.stdin.buffer, sys.stdout.buffer)
        if args.action == "detail":
            return session.call("detail", dict(id=args.id))
        return session.call("search", {k: vars(args)[k] for k in ("query", "size", "offset", "details")})
