"""Private pre-dispatch screening. Public reads require a separate explicit request."""
from pathlib import Path
import re

from lts_research.config import check, choice, fields, fingerprint, parse
from lts_research.ledger import canonical, digest
from lts_research.lts.problem_inventory import coverage as problem_coverage
from lts_research.lts.targets import text
from lts_research.lts.verification import UPSTREAM, positive, valid_path


def overlap(path, inventory):
    """Compare a lead's shortlist. Neither a new search nor a clearance to publish."""
    from lts_research.memory.shared import problem
    fields(inventory, ("repository", "complete", "pulls"))
    check(valid_path(path) and ".." not in path and inventory["repository"] == UPSTREAM
          and isinstance(inventory["pulls"], list), "Expected an upstream contribution path and PR list.")
    complete = inventory["complete"] is True
    related = False
    for row in inventory["pulls"]:
        fields(row, ("number", "base", "head", "filesHead", "state", "changed", "files"))
        check(positive(row["number"]) and row["state"] in ("open", "closed", "merged"), "Invalid PR.")
        if row["state"] != "open" or text(row["base"]) != "main":
            continue
        files = row["files"]
        if sha(row["head"]) != sha(row["filesHead"]) or not isinstance(files, list):
            complete = False
            continue
        seen = set()
        matched = False
        for file in files:
            name = text(file["filename"])
            if name in seen or file["status"] not in ("added", "modified", "renamed", "copied", "changed", "removed"):
                complete = False
                continue
            seen.add(name)
            if file["status"] == "removed":
                continue
            if name == path:
                matched = True
            if valid_path(name) and problem(name) == problem(path):
                related = True
        if not positive(row["changed"]) or len(seen) != row["changed"] or len(files) != row["changed"]:
            complete = False
        elif matched:
            return dict(kind="exact", path=path, pr=row["number"], head=row["head"])
    return dict(kind=("related" if related else "no-match") if complete else "unknown", path=path)


def sha(value):
    check(re.fullmatch("[0-9a-f]{40}", text(value)), "Invalid Git revision.")
    return value


def proof_path(key):
    return "proofs/" + ".".join(key.split("/")[1:]) + ".lean"


def contribution_path(key):
    from lts_research.lts.statements import requested, node
    return f"statements/{node(key)}.lean" if requested(key) else proof_path(key)


def compare(source, target, revision):
    """Match exact exported contexts only. A match still needs proof review."""
    keys = ("signature", "namespace", "definitions", "imports", "dependencies", "assumptions")
    for record in (source, target):
        fields(record, ("revision", "id", "status", *keys))
        text(record["id"])
        for k in ("signature", "namespace", "definitions"):
            text(record[k])
        for k in ("imports", "dependencies", "assumptions"):
            check(isinstance(record[k], list), "Expected explicit context lists.")
            for item in record[k]:
                text(item)
    check(source["id"] != target["id"], "Circular reuse.")
    differences = [k for k in keys if source[k] != target[k]]
    if any(not r["id"].startswith(r["namespace"]+".") for r in (source, target)):
        differences.append("qualification")
    if source["revision"] != revision or target["revision"] != revision:
        differences.append("revision")
    if source["status"] not in ("proved", "solved") or target["status"] != "open":
        differences.append("status")
    return differences


def evaluate(graph, key, pin, evidence, *, strategy=None, reduction_path=None):
    fields(evidence, ("repository", "revision", "snapshot", "target", "path", "mainPresent",
                      "coverage", "total", "pulls"), ("reuse",))
    path = contribution_path(key)
    if reduction_path is not None:
        check(not path.startswith("statements/"), "A new statement has no reduction target.")
        stem = ".".join(key.split("/")[1:])
        check(re.fullmatch("reductions/" + re.escape(stem) + r"\.R[1-9][0-9]*\.lean", reduction_path),
              "Wrong reduction path.")
        path = reduction_path
    check(evidence["repository"] == UPSTREAM and evidence["revision"] == graph.revision
          and evidence["snapshot"] == pin and evidence["target"] == key and evidence["path"] == path,
          "Wrong repository, snapshot, revision or proof path.")
    reasons = list(graph.explain(key)["blockedBy"])
    coverage = evidence["coverage"]
    scoped = isinstance(coverage, dict) and "scope" in coverage
    if scoped:
        check(coverage == problem_coverage(path)
              and coverage["completeSearch"] is True and coverage["exhaustive"] is False,
              "Wrong problem search coverage.")
    else:
        fields(coverage, ("open", "closed", "merged", "batches"))
    rows = evidence["pulls"]
    check(isinstance(rows, list) and type(evidence["total"]) is int, "Expected PR inventory.")
    if (not scoped and not all(v is True for v in coverage.values())) or len(rows) != evidence["total"]:
        reasons.append("incomplete-inventory")
    if evidence["mainPresent"] is not False:
        reasons.append("present-on-main" if evidence["mainPresent"] is True else "unknown-main")
    numbers, matches = set(), []
    for row in rows:
        fields(row, ("number", "base", "baseSha", "filesBase", "head", "filesHead", "state", "changed", "files"))
        number = row["number"]
        check(positive(number) and number not in numbers, "Duplicate or invalid PR.")
        numbers.add(number)
        choice(row["state"], ("open", "closed", "merged"), "PR state")
        text(row["base"])
        files = row["files"]
        check(isinstance(files, list), "Expected file list.")
        if (sha(row["head"]) != sha(row["filesHead"]) or sha(row["baseSha"]) != sha(row["filesBase"])
                or (not scoped and row["base"] == "main" and row["state"] == "open" and row["baseSha"] != graph.revision)
                or not positive(row["changed"]) or len(files) != row["changed"]):
            reasons.append("stale-or-incomplete-files")
        names = set()
        for file in files:
            fields(file, ("filename", "status"), ("previous_filename",))
            name, status = text(file["filename"]), file["status"]
            choice(status, ("added", "removed", "renamed", "modified", "changed", "copied"), "change")
            check(name not in names, "Duplicate file in PR.")
            names.add(name)
            if status == "renamed":
                text(file["previous_filename"])
                if scoped and file["previous_filename"] == path:
                    matches.append(number)
                    if row["state"] == "open":
                        reasons.append("review-history")
            if name == path and status != "removed":
                matches.append(number)
                if row["base"] == "main" and row["state"] == "open":
                    reasons.append("duplicate")
                elif not scoped:
                    reasons.append("review-history")
    differences = []
    row = graph.rows[key]
    if "reuse" in evidence:
        pair = evidence["reuse"]
        fields(pair, ("source", "target"))
        target = pair["target"]
        differences = compare(pair["source"], target, graph.revision)
        if (target["id"], target["signature"], target["definitions"]) != (
                row["declaration"], row["statement"], row["definitions"]):
            differences.append("target")
        if differences:
            reasons.append("reuse-mismatch")
    elif strategy == "reuse-close" or row["origin"] == "wiki-reuse" or "reuse" in row["signals"]:
        reasons.append("missing-reuse-context")
    return dict(eligible=not reasons, path=path, reasons=sorted(set(reasons)), matches=sorted(matches),
                **({"searchScope": coverage} if scoped else {}),
                differences=differences, evidence=fingerprint(evidence), verified=False)


def record(root, run, graph, key, pin, result):
    from lts_research.project import local
    from lts_research.memory.vault import actor, archive, target
    check(not result["eligible"], "Only screen failures can be recorded.")
    # A missing page invalidates research, but the inspected row still identifies the rejection.
    current = target(graph.rows[key], pin, "Screening only. Recheck all current evidence.")
    raw = canonical(result)
    facts = dict(mechanism="preflight screening", scope=result["path"],
                 falsifier="Conflicting path, scope or unavailable evidence",
                 observedBreak=", ".join(result["reasons"] + result["differences"]),
                 survives="No mathematical conclusion.", nextTest="Refresh inventory and compare definitions.",
                 evidence=result["evidence"], level="none", brief="Blocked during screening.",
                 unresolved=["Recheck the screening evidence."])
    person = actor(run, "screen", "lead", "screen-"+result["evidence"])
    item = dict(v=1, target=current, actor=person, artifact=digest(raw), facts=facts,
                usage=dict(input=None, cached=None, output=None))
    with archive(local(root, "vault/history"), run["permissions"]["storage"], write=True) as db:
        ref = fingerprint(item)
        if ref not in db.recent(key, -1):
            db.append(item, raw)
        db.blob(item["artifact"])
    return ref


def commands(groups):
    cmd = groups.add_parser("screen", help="check the exact proof path before selection")
    cmd.add_argument("snapshot", type=Path)
    cmd.add_argument("target")
    cmd.add_argument("inventory", type=Path)
    cmd.add_argument("--record", action="store_true", help="save a rejection to the project Vault")
    cmd.add_argument("--refresh", type=Path, help="read GitHub for the listed PRs and save a new inventory")


def execute(args):
    from lts_research.project import settings
    from lts_research.store import Store
    from lts_research.lts.target_cli import read_snapshot, require_snapshot
    with Store(settings(args.project)) as db:
        run = db.bind({})
    require_snapshot(run["permissions"])
    graph, pin = read_snapshot(args.snapshot)
    evidence = parse(args.inventory.read_bytes())
    result = evaluate(graph, args.target, pin, evidence, strategy=run["searchStrategy"])
    if args.refresh:
        from lts_research.lts.github_evidence import refresh_inventory
        if "scope" in evidence["coverage"]:
            from lts_research.lts.public_github import PublicGitHub
            rows = PublicGitHub.for_project(run["permissions"], args.project.resolve()).pulls(graph.revision, path=evidence["path"])
            evidence.update(total=len(rows), pulls=rows)
        else:
            refresh_inventory(run["permissions"], evidence)
        result = evaluate(graph, args.target, pin, evidence, strategy=run["searchStrategy"])
        with args.refresh.open("xb") as stream:
            stream.write(canonical(evidence))
    if args.record and not result["eligible"]:
        result["attempt"] = record(args.project, run, graph, args.target, pin, result)
    return result
