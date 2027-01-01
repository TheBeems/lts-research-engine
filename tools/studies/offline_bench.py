"""Local research tools, evidence and simulations. No live model dispatch."""
import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from lts_research.ledger import canonical, digest, require
from lts_research.config import ConfigError, parse


def main(argv=None):
    root = argparse.ArgumentParser()
    groups = root.add_subparsers(dest="group", required=True)
    from tools.studies.trials import SUITES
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
    try:
        result = run(root.parse_args(argv))
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get("result", result).get("passed") is False else 0
    except (ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


def run(args):
    from tools.studies.suite import check_report, generate, verify
    if args.action == "compare":
        require(args.revision is None or re.fullmatch("[a-f0-9]{40}", args.revision),
                "expected full revision")
    from tools.studies import trials
    if args.suite in trials.SUITES:
        require(args.action == "report" or args.directory is None, "Use generated fixtures.")
        return trials.run(args, write_report)
    if args.suite == "S03":
        from tools.studies import target_bench
        if args.action == "report":
            return target_bench.report(parse(args.input.read_bytes()))
        require(args.directory is None, "S03 uses generated targets")
        if args.action == "verify":
            return target_bench.verify_targets()
        return write_report(args, target_bench.compare(args.revision))
    if args.suite == "S02":
        from tools.studies.config_bench import check_settings_report, compare_settings, verify_settings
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
        from tools.studies.benchmark import compare
        return write_report(args, compare(directory, args.revision))


def write_report(args, report):
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(json.dumps(report, sort_keys=True, indent=2).encode() + b"\n")
    return report


if __name__ == "__main__":
    raise SystemExit(main())
