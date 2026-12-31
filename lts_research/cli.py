"""Local research tools, evidence and simulations. No live model dispatch."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory

from .ledger import canonical, digest, require
from .config import ConfigError, parse


COMMANDS = {
    "project": "init doctor",
    "guided": "observer settings confirm trial campaign-status campaign-recover next local-only install upgrade configure ready start",
    "subjects": "subjects",
    "chat": "chat",
    "strategy": "strategy",
    "proof_map": "proof-map proof-study",
    "dot_mode": "dot",
    "dot_observer": "dot-observer",
    "work_queue": "queue",
    "source_cache": "source-cache",
    "math_sources": "math-sources",
    "lean_patterns": "lean-patterns",
    "collector": "prepare",
    "native": "setup session",
    "screen": "screen",
    "editor": "profile team run",
    "ui_cli": "ui",
    "search_cli": "catalogue",
    "discovery_cli": "wiki codex",
    "vault_cli": "vault",
    "archive_cli": "archive",
    "research_cli": "research",
    "local_lean": "lean",
    "verification_cli": "verification",
    "delivery_cli": "delivery",
    "network": "network",
    "learning_cli": "learning",
}


def options(*, probe=False):
    root = argparse.ArgumentParser(prog="lts-research", description=__doc__, add_help=not probe)
    if not probe:
        root.add_argument("--version", action="version", version="%(prog)s 0.1.0b1")
    root.add_argument("--network-round", help="opaque actual local round ID for optional transport metrics")
    access = root.add_mutually_exclusive_group()
    access.add_argument("--config-dir", type=Path)
    access.add_argument("--project", type=Path, help="use only this research workspace")
    return root


def selected_group(argv):
    # Leave every argument after the command untouched, including nested --help.
    probe = options(probe=True)
    probe.add_argument("rest", nargs=argparse.REMAINDER)
    args, extra = probe.parse_known_args(argv)
    return args.rest[0] if args.rest and not extra else None


def parser(group=None):
    from importlib import import_module

    root = options()
    groups = root.add_subparsers(dest="group", required=True)
    for module, names in COMMANDS.items():
        if group is None or group in names.split():
            import_module("." + module, __package__).commands(groups)
    if group in (None, "telemetry"):
        history = groups.add_parser("telemetry", help="replay private perRole reports offline")
        history.add_argument("reports", type=Path, nargs="+")
        history.add_argument("--details", action="store_true")
        history.add_argument("--standard-correct", type=int, metavar="N",
                             help="confirmed correct results across Standard-speed reports")
        history.add_argument("--weekly-drop", type=int, help="observed weekly percentage points spent")
        history.add_argument("--awarded-points", type=float, help="verified unique LTS points")
    if group in (None, "snapshot", "target"):
        from . import editor
        snapshots = groups.add_parser("snapshot").add_subparsers(dest="action", required=True)
        sample = snapshots.add_parser("sample", help="write the synthetic demo to a new file")
        sample.add_argument("--profile", dest="profileId")
        sample.add_argument("--output", type=Path, required=True)
        incoming = snapshots.add_parser("import", help="validate and pin a local JSON snapshot")
        incoming.add_argument("file", type=Path)
        incoming.add_argument("--output", type=Path, required=True)
        incoming.add_argument("--profile", dest="profileId")
        targets = groups.add_parser("target").add_subparsers(dest="action", required=True)
        for action in ("explain", "open", "rank", "plan"):
            cmd = targets.add_parser(action)
            cmd.add_argument("file", type=Path)
            cmd.add_argument("--pin", help="expected snapshot SHA-256")
            cmd.add_argument("--profile", dest="profileId")
            if action != "rank":
                cmd.add_argument("id")
            if action == "open":
                cmd.add_argument("--raw", action="store_true", help="emit only exact UTF-8 declaration bytes")
            if action in ("rank", "plan"):
                cmd.add_argument("--team", dest="teamId")
                cmd.add_argument("--mode", dest="researchMode")
                cmd.add_argument("--strategy", dest="searchStrategy")
            if action == "rank":
                cmd.add_argument("--assigned")
                cmd.add_argument("--context", type=Path)
                cmd.add_argument("--limit", type=editor.positive, default=5)
            if action == "plan":
                cmd.add_argument("--tokens", type=editor.positive, required=True)
                cmd.add_argument("--seconds", type=editor.positive, required=True)
                cmd.add_argument("--blocker")
                cmd.add_argument("--opening", action="store_true")
    if group in (None, "bench"):
        from .trials import SUITES
        bench = groups.add_parser("bench")
        tasks = bench.add_subparsers(dest="action", required=True)
        for name in ("fixtures", "verify", "compare", "report"):
            command = tasks.add_parser(name)
            command.add_argument("--suite", choices=["S01"] if name == "fixtures" else ["S01", "S02", "S03", *SUITES],
                                 default="S01")
            command.add_argument("--offline", action="store_true", help="always offline")
            if name == "report":
                command.add_argument("--input", type=Path, required=True)
            else:
                command.add_argument("--directory", type=Path, required=name == "fixtures")
            if name == "compare":
                command.add_argument("--baseline", choices=["reference"], default="reference")
                command.add_argument("--candidate", choices=["current"], default="current")
                command.add_argument("--revision", help="optional code revision, full Git SHA")
                command.add_argument("--output", type=Path)
    return root


def run(args):
    from .suite import check_report, generate, verify
    if args.action == "compare":
        require(args.revision is None or re.fullmatch("[a-f0-9]{40}", args.revision),
                "expected full revision")
    from . import trials
    if args.suite in trials.SUITES:
        require(args.action == "report" or args.directory is None, "Use generated fixtures.")
        return trials.run(args, write_report)
    if args.suite == "S03":
        from . import target_bench
        if args.action == "report":
            return target_bench.report(parse(args.input.read_bytes()))
        require(args.directory is None, "S03 uses generated targets")
        if args.action == "verify":
            return target_bench.verify_targets()
        return write_report(args, target_bench.compare(args.revision))
    if args.suite == "S02":
        from .config_bench import check_settings_report, compare_settings, verify_settings
        if args.action == "report":
            return check_settings_report(json.loads(args.input.read_bytes()))
        require(args.directory is None, "S02 always uses temporary settings")
        if args.action == "verify":
            return verify_settings()
        return write_report(args, compare_settings(args.revision))
    if args.action == "fixtures":
        return generate(args.directory)
    if args.action == "report":
        return check_report(json.loads(args.input.read_bytes()))
    with TemporaryDirectory() as tmp:
        directory = args.directory or Path(tmp)
        if args.directory is None:
            generate(directory)
        if args.action == "verify":
            answer = verify(directory)
            return {"verified": True, "reference": digest(canonical(answer)),
                    "session": answer["session"], "controls": answer["controls"]}
        from .benchmark import compare
        return write_report(args, compare(directory, args.revision))


def write_report(args, report):
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(json.dumps(report, sort_keys=True, indent=2).encode() + b"\n")
    return report


def mcp(argv=None):
    """Dedicated stdio entry. Reuse the catalogue parser and permission checks."""
    options = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    options.add_argument("--config-dir")
    settings, remaining = options.parse_known_args(argv)
    prefix = ["--config-dir", settings.config_dir] if settings.config_dir is not None else []
    return main([*prefix, "catalogue", "serve", *remaining])


def main(argv=None):
    if argv is None:
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = parser(selected_group(argv)).parse_args(argv)
    try:
        from . import network
        if args.group == "network":
            print(json.dumps(network.execute(args),ensure_ascii=False))
            return 0
        purpose = ("background" if args.group == "delivery" and args.action in ("follow-up","outcomes","attempts")
                   else "delivery" if args.group == "delivery" else "inspection" if args.group == "ready" else "research")
        selected=args.project
        if selected is None and args.config_dir is not None:
            cfg=Path(args.config_dir).absolute()
            if cfg.name=="settings" and cfg.parent.name==".lts" and (cfg.parent.parent/".lts/project.json").is_file():
                selected=cfg.parent.parent  # exact engine MCP project config, not arbitrary settings
        with network.project_scope(selected,purpose,args.network_round):
            return dispatch(args)
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (ValueError, KeyError, IndexError, TypeError, OSError, sqlite3.Error) as exc:
        print(f"Command rejected ({type(exc).__name__}). Check inputs and destination.",file=sys.stderr)
        return 1


def dispatch(args):
    try:
        from . import project
        if args.group in ("install", "upgrade", "configure", "ready", "start", "next", "local-only", "trial", "settings", "confirm", "observer", "campaign-status", "campaign-recover"):
            from .guided import execute
            return execute(args)
        if args.group in ("proof-map", "proof-study"):
            from .proof_map import execute
            print(json.dumps(execute(args), ensure_ascii=False))
            return 0
        if args.group == "strategy":
            from .strategy import execute
            print(json.dumps(execute(args), ensure_ascii=False))
            return 0
        if args.group == "subjects":
            from .subjects import execute
            print(json.dumps(execute(args), ensure_ascii=False))
            return 0
        if args.group == "chat":
            from .chat import execute
            print(json.dumps(execute(args), ensure_ascii=False))
            return 0
        if args.group == "dot":
            from .dot_mode import execute
            print(json.dumps(execute(args), sort_keys=True))
            return 0
        if args.group == "dot-observer":
            from .dot_observer import execute
            print(json.dumps(execute(args), sort_keys=True))
            return 0
        if args.group == "lean-patterns":
            from .lean_patterns import read
            sys.stdout.buffer.write(canonical(read(args.name)) + b"\n")
            return 0
        if args.group == "math-sources":
            from .math_sources import execute
            sys.stdout.buffer.write(canonical(execute(args)) + b"\n")
            return 0
        if args.group in ("queue", "source-cache"):
            if args.group == "source-cache":
                from .source_cache import execute
            else:
                from .work_queue import execute
            sys.stdout.buffer.write(canonical(execute(args)) + b"\n")
            return 0
        if args.group == "prepare":
            from .collector import execute
            result = execute(args)
            sys.stdout.buffer.write(canonical(result) + b"\n")
            return 0 if result["status"] in ("prepared", "inspected") else 2
        if args.group == "init":
            require(args.project is None and args.config_dir is None, "Use a new directory.")
            print(json.dumps(project.initialize(args.directory, args.pilot)))
            return 0
        if args.group == "doctor":
            print(json.dumps(project.doctor(args.project)))
            return 0
        if args.project is not None:
            args.config_dir = project.settings(args.project)
            args.project = args.project.resolve()
        if args.group == "lean":
            from .local_lean import execute
            output = execute(args)
            print(json.dumps(output, ensure_ascii=False))
            return 2 if output.get("passed") is False else 0
        if args.group == "screen":
            from .screen import execute
            output = execute(args)
            print(json.dumps(output))
            return 0 if output["eligible"] else 2
        if args.group == "telemetry":
            from .telemetry import replay
            if args.standard_correct is None:
                require(args.weekly_drop is None and args.awarded_points is None,
                        "Supply --standard-correct for efficiency metrics.")
                result = replay(args.reports, args.details)
            else:
                from .review_cost import efficiency
                result = replay(args.reports, True)
                result["efficiency"] = efficiency(result["rows"], args.standard_correct,
                                                  args.weekly_drop, args.awarded_points)
                if not args.details:
                    del result["rows"]
            print(json.dumps(result))
            return 0
        if args.group in ("setup", "session"):
            from .native import execute
            output = execute(args)
            if output is not None:
                print(json.dumps(output))
            return 0
        if args.group == "ui":
            from .ui_cli import execute
            execute(args)
            return 0
        if args.group in ("vault", "archive", "research", "verification", "delivery", "learning", "catalogue", "wiki", "codex"):
            from importlib import import_module
            module = {"catalogue": "search", "wiki": "discovery", "codex": "discovery"}.get(args.group, args.group)
            output = import_module("." + module + "_cli", __package__).execute(args)
            if output is not None:
                sys.stdout.buffer.write(canonical(output) + b"\n")
                if (args.group, getattr(args, "action", None)) in {("verification", "check"), ("research", "preflight")} and not output["passed"]:
                    return 2
            return 0
        if args.group in ("snapshot", "target"):
            from .target_cli import execute
            result = execute(args)
            if result is None:
                return 0
        else:
            if args.group == "bench":
                result = run(args)
            else:
                from .editor import execute
                result = execute(args)
        print(json.dumps(result, sort_keys=True, separators=(",", ":") if args.group == "target" else None))
        return 2 if result.get("result", result).get("passed") is False else 0
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (ValueError, KeyError, IndexError, TypeError, OSError, sqlite3.Error) as exc:
        # External filenames, raw payloads and malformed input may contain private data.
        print(f"Command rejected ({type(exc).__name__}). Check inputs and destination.",
              file=sys.stderr)
        return 1
