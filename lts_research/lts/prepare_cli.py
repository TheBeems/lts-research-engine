"""Agent entry for pinned evidence collection."""
from pathlib import Path
import re
from lts_research.lts import scope, desk_only_mode
from lts_research import onboarding, project
from lts_research.skills.subjects import SUBJECTS
from lts_research.config import check
from lts_research.lts.public_evidence import PublicEvidence
from lts_research.lts.evidence import prepare


def commands(groups):
    cmd = groups.add_parser("prepare", help="collect pinned public research evidence without starting a session")
    choice = cmd.add_mutually_exclusive_group()
    choice.add_argument("--target", help="exact upstream ID or target path")
    choice.add_argument("--from-queue", action="store_true", help="recheck the short live-discovered list first")
    cmd.add_argument("--desk-only", action="store_true",
                     help="explicit exact registered leaf; unpinned Wiki advisory, private research while reporting is reviewed")
    cmd.add_argument("--github-connector", help="private workspace mailbox for the Dot GitHub connector")
    cmd.add_argument("--git-source-cache", action="store_true",
                     help="fetch the connector-pinned public revision with Git, without checkout")
    cmd.add_argument("--compare-source-cache", action="store_true",
                     help="reconstruct an exact public tree through bounded authenticated connector comparisons")
    cmd.add_argument("--connector-check-prs", action="store_true",
                     help="verify matching PR identities and all changed paths only; do not stage")
    cmd.add_argument("--subject", choices=SUBJECTS)
    cmd.add_argument("--origin", choices=("original", "wiki-frontier", "wiki-reuse"), default="original",
                     help="provenance of an assigned target")


def execute(args):
    from lts_research.guided import subject_for
    from lts_research.store import Store

    check(args.config_dir is None, "Use a private project instead of global settings.")
    check(args.target or args.origin == "original", "Specify the exact Wiki assignment.")
    desk_only = getattr(args, "desk_only", False)
    subject = subject_for(args.subject, args.target)
    desk_only_mode.selection(desk_only, args.target, subject=subject, origin=args.origin,
                             discovery=args.from_queue or getattr(args, "connector_check_prs", False))
    root = project.project_root(args.project or Path.cwd())
    with Store(project.settings(root)) as db:
        run = db.bind({})
    github = None
    use_git_cache = getattr(args, "git_source_cache", False)
    use_compare_cache = getattr(args, "compare_source_cache", False)
    check(not use_compare_cache or (getattr(args, "github_connector", None) and not use_git_cache
          and not getattr(args, "connector_check_prs", False)), "Choose one exact connector source route.")
    check(not use_git_cache or (getattr(args, "github_connector", None)
          and not getattr(args, "connector_check_prs", False)), "Choose connector preparation for the Git source cache.")
    if getattr(args, "github_connector", None):
        from lts_research.lts.dot_github import client
        check(args.subject in (None, "math") and args.origin == "original" and (args.target or args.from_queue),
              "Select an original mathematics target or an existing shortlist.")
        check(re.fullmatch(r"workspace/github-connector-[a-z0-9]{8,40}", args.github_connector),
              "Select a new private connector mailbox inside the project workspace.")
        github = client(root, run["permissions"], project.local(root, args.github_connector),
                        use_git_cache=use_git_cache, use_compare_cache=use_compare_cache)
    if getattr(args, "connector_check_prs", False):
        from lts_research.lts.problem_inventory import coverage, scoped_pairs
        check(github is not None and args.target and not args.from_queue,
              "Use an exact proof path and the active GitHub connector.")
        path = "proofs/" + args.target + ".lean"
        scope = coverage(path)
        before = github.revision()
        pairs = scoped_pairs(github, path)
        after = github.revision()
        return dict(status="inspected", revision=before, observedRevision=after, stableMain=before == after,
                    advisoryOnly=True, coverage=scope, inspected=[dict(number=r["number"], state=r["state"],
                    files=len(files), matches=any(path in (f["filename"], f.get("previous_filename")) for f in files))
                    for r, files in pairs], evidenceStaged=False)
    transport = {"github": github} if github is not None else {}
    if args.from_queue:
        from lts_research.research.work_queue import next_candidate
        check(args.origin == "original" and args.subject in (None, "math"), "Use the queue for mathematics only.")
        onboarding.require_closed(root)
        public = PublicEvidence(run["permissions"])
        choice = next_candidate(root, public)
        if choice["status"] != "candidate":
            return dict(status="blocked", reason="No available shortlisted candidate.", queue=choice)
        return prepare(root, run, target=choice["candidate"]["id"], public=public, **transport)
    return prepare(root, run, target=args.target, subject=subject, origin=args.origin, desk_only=desk_only, **transport)
