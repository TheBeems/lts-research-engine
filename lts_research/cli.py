"""The offline command line. Only explicitly named destinations are written."""
import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from .ledger import canonical, digest, require
from .suite import check_report, generate, verify


def parser():
    root = argparse.ArgumentParser(prog="lts-research", description=__doc__)
    root.add_argument("--version", action="version", version="%(prog)s 0.1.0.dev1")
    bench = root.add_subparsers(required=True).add_parser("bench")
    tasks = bench.add_subparsers(dest="action", required=True)
    for name in ("fixtures", "verify", "compare", "report"):
        command = tasks.add_parser(name)
        command.add_argument("--suite", choices=["S01"], default="S01")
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
        require(args.revision is None or re.fullmatch("[a-f0-9]{40}", args.revision),
                "expected full revision")
        report = compare(directory, args.revision)
        if args.output:
            with args.output.open("xb") as stream:
                stream.write(json.dumps(report, sort_keys=True, indent=2).encode() + b"\n")
        return report


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = run(args)
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get("result", result).get("passed") is False else 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        # External filenames, raw payloads and malformed input may contain private data.
        print(f"Benchmark rejected ({type(exc).__name__}). Check inputs and destination.",
              file=sys.stderr)
        return 1
