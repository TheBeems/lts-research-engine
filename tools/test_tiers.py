"""Bounded offline checks. Only selected LTS risks and exact regressions run."""
import argparse
import ast
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
CORE = (
    "test_automatic.Delivery.test_auto_through_verified_individual_receipt",
    "test_automatic.Delivery.test_incomplete_review_never_claims",
    "test_automatic.Delivery.test_stop_releases_without_publishing",
    "test_automatic.Transport.test_errors_and_redirects_do_not_replay_or_disclose_lease",
    "test_delivery.Recovery.test_manual_desk_only_requires_matching_marker_and_public_permission",
    "test_delivery_route.Route.test_github_uncertain_post_is_not_fallback",
    "test_api_delivery_gate.LiveGate.test_live_gate_refuses_multi_file_mode_rename_pagination_and_stale",
    "test_automatic.Delivery.test_inventory_changed_before_pr",
    "test_meter.Meter.test_identity_monotonicity_and_budget",
    "test_verification.Adapter.test_wrong_workflow_stale_or_tampered",
    "test_verification.Replay.test_batch_and_separate_outcomes",
)
REGRESSIONS = {
    "lts_research/chat.py": "test_chat.Chat.test_archive_allows_next_round_but_excludes_duplicate_flush",
    "lts_research/archive_cli.py": "test_chat.Chat.test_busy_archive_leaves_closed_round_retryable",
    "lts_research/archive_merge.py": "test_archive_merge.RoundMerge.test_no_false_success_or_duplicate_when_sync_fails",
    "lts_research/shared.py": "test_shared.Shared.test_reader_sees_last_commit_during_large_refresh",
    "lts_research/dot_vault.py": "test_dot_vault.DotVaultTests.test_native_archive_sync_recall_and_corruption",
    "lts_research/delivery_route.py": "test_delivery_route.Route.test_pending_receipt_stop_and_changed_file_do_not_dispatch",
    "lts_research/network.py": "test_network.Admission.test_desk_stop_and_refusal_preserved_no_replay",
    "tools/desk_receipt.py": "test_desk_receipt.Guard.test_zero_exit_without_matching_lease_blocks_next",
    "tools/check-pr.sh": "test_ci.DeliveryChecks.test_pr_scope",
    "tools/check_distribution.py": "test_ci.DeliveryChecks.test_detector_source_and_private_values",
}
NODE = {"policy.mjs": "policy.test.mjs", "shadow.mjs": "shadow.test.mjs",
        "tools/dot-vault-broker.mjs": "dot-vault-broker.test.mjs"}


def selection(paths, extra):
    if not CORE or len(CORE) > 11 or len(set(CORE)) != len(CORE):
        raise SystemExit("Review the LTS core policy before changing its size or duplicating checks.")
    incident = [test for path, test in REGRESSIONS.items() if path in paths]
    js = [test for src, test in NODE.items() if src in paths or test in paths]
    return list(dict.fromkeys([*CORE, *incident, *extra])), js


def methods(path, source):
    module = Path(path).with_suffix("").relative_to("tests").as_posix().replace("/", ".")
    return {f"{module}.{cls.name}.{fn.name}": ast.get_docstring(fn) or ""
            for cls in ast.parse(source, filename=path).body if isinstance(cls, ast.ClassDef)
            for fn in cls.body if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
            and fn.name.startswith("test_")}


def check_additions(base, head, paths, names):
    files = [p for p in paths if p.startswith("tests/") and Path(p).match("test*.py")
             and Path(p).is_file()]
    if not files:
        return
    ancestor = output("git", "merge-base", base, head)
    tracked = set(output("git", "ls-tree", "-r", "--name-only", ancestor, "--", "tests").splitlines())
    for path in files:
        before = methods(path, subprocess.check_output(["git", "show", f"{ancestor}:{path}"])) if path in tracked else {}
        after = methods(path, Path(path).read_bytes())
        for name in sorted(after.keys() - before.keys()):
            if not re.match(r"LTS risk:\s*\S", after[name]) or name not in names:
                raise SystemExit(f"{name}: document 'LTS risk: ...' and select the regression with --test.")


class TimedResult(unittest.TextTestResult):
    def startTest(self, test):
        self.started = time.monotonic()
        super().startTest(test)

    def stopTest(self, test):
        self.stream.writeln(f" {time.monotonic()-self.started:.3f}s {test.id()}")
        super().stopTest(test)


def run_tests(names):
    sys.path.insert(0, str(ROOT / "tests"))
    suite = unittest.TestSuite()
    for name in names:
        if not re.fullmatch(r"(?:\w+\.)*test\w*\.\w+\.test_\w+", name):
            raise SystemExit(f"Expected module.Class.test_method, got {name}")
        case, = unittest.defaultTestLoader.loadTestsFromName(name)
        if case.id() != name:
            raise SystemExit(f"Cannot load exact regression {name}")
        suite.addTest(case)
    result = unittest.TextTestRunner(resultclass=TimedResult, failfast=True).run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun != len(names):
        raise SystemExit("Required LTS checks failed or incomplete.")


def output(*cmd):
    return subprocess.check_output(cmd, text=True).strip()


def checkout(head):
    if output("git", "status", "--porcelain") or output("git", "rev-parse", "HEAD") != head:
        raise SystemExit("A clean checkout of the same head is required.")


def verify():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("core", "merge"))
    parser.add_argument("title", nargs="?")
    parser.add_argument("base", nargs="?", default="origin/main")
    parser.add_argument("--test", action="append", default=[])
    args = parser.parse_args()
    paths = set()
    if args.mode == "merge":
        if not args.title:
            parser.error("Expected the current PR title.")
        head = output("git", "rev-parse", "HEAD")
        base = output("git", "rev-parse", "--verify", args.base+"^{commit}")
        checkout(head)
        scope = output("sh", "tools/check-pr.sh", args.title, base, head)
        if scope not in ("full=false", "full=true"):
            raise SystemExit("Unknown PR scope.")
        if scope == "full=false" and not args.test:
            checkout(head)
            print(f"Documentation checks passed. base={base} head={head}")
            return
        paths = set(output("git", "diff", "--no-renames", "--name-only", base+"..."+head).splitlines())
        for ref, expected in (("topic", 0), ("main", 1)):
            guard = subprocess.run(["sh", "tools/hooks/pre-push"], capture_output=True,
                                   input=f"HEAD a refs/heads/{ref} b\n", text=True)
            if guard.returncode != expected:
                raise SystemExit("Push guard failed.")
    names, js = selection(paths, args.test)
    if args.mode == "merge":
        check_additions(base, head, paths, names)
    print(f"LTS core={len(CORE)} targeted={len(names)-len(CORE)} node={len(js)}", flush=True)
    run_tests(names)
    if js:
        if output("node", "-p", "process.versions.node.split('.')[0]") != "24":
            raise SystemExit("Use Node 24 for JavaScript changes.")
        subprocess.run(["node", "--test", *js], check=True)
    if args.mode == "merge":
        checkout(head)
        print(f"Verified base={base} head={head} tree={output('git','rev-parse','HEAD^{tree}')}")


def bounded(command, seconds=120):
    """Reserve two seconds for terminating the entire verification process tree."""
    start = time.monotonic()
    windows = os.name == "nt"
    proc = subprocess.Popen(command, cwd=ROOT, start_new_session=not windows)
    try:
        code = proc.wait(timeout=max(0, seconds-2-(time.monotonic()-start)))
    except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
        if windows:
            subprocess.run(["taskkill.exe", "/PID", str(proc.pid), "/T", "/F"], timeout=1, check=True)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
        if isinstance(exc, KeyboardInterrupt):
            raise
        print("Time budget exhausted. Verification incomplete.", file=sys.stderr)
        return 124
    elapsed = time.monotonic()-start
    print(f"Elapsed {elapsed:.2f}s / {seconds}s")
    return code if elapsed < seconds else 124


if __name__ == "__main__":
    sys.exit(bounded([sys.executable, "-B", "-c", "from tools.test_tiers import verify; verify()",
                      *sys.argv[1:]]))
