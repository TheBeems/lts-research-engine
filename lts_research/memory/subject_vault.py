"""Additive, immutable subject observations in a private Vault. No network reads."""
from collections import defaultdict
from os import link
from tempfile import NamedTemporaryFile
from pathlib import Path

from lts_research import project
from lts_research.config import check, parse
from lts_research.ledger import canonical
from lts_research.skills.procedures import PROCEDURES, identifier
from lts_research.store import Store
from lts_research.skills.subject_planner import SHARES, natural

SOURCES = ("desk", "notes", "open", "closed", "merged", "batches")
FLAGS = ("verified", "submitted", "accepted", "merged", "credited", "original", "duplicate",
         "pending", "reuse", "progress")
DIR = "vault/subjects-v1"


def validate(row):
    key = row["subject"]
    check(key in PROCEDURES and row["route"] in PROCEDURES[key].routes, "Invalid subject route.")
    check(row["bucket"] in SHARES and row["verifier"] in PROCEDURES[key].checks, "Unknown check.")
    for field in ("id", "target", "revision", "round"):
        identifier(row[field])
    for field in ("method", "result", "source", "subfield", "path"):
        check(isinstance(row[field], str) and row[field].strip(), "Incomplete evidence.")
    for field in ("agentSeconds", "wallSeconds"):
        natural(row[field])
    if row.get("cost") is not None:
        natural(row["cost"])
    for name in FLAGS:
        check(type(row.get(name)) is bool, "Record outcomes separately.")
    for name in ("tags", "related"):
        check(isinstance(row[name], list) and all(isinstance(t, str) and t for t in row[name]),
              "Use string lists.")
    check(not (row["accepted"] or row["merged"] or row["credited"]) or row["submitted"],
          "A public outcome requires a submission.")
    return row


def record(root, row):
    validate(row)
    folder = project.local(root, DIR)
    folder.mkdir(mode=0o700, exist_ok=True)
    dest = project.local(root, f"{DIR}/{row['id']}.json")
    with NamedTemporaryFile(dir=folder, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(canonical(dict(version=1, observation=row)))
            out.close()
            link(tmp, dest)
        finally:
            out.close()
            tmp.unlink(missing_ok=True)
    return dict(recorded=row["id"])


def read(root):
    rows = []
    for p in sorted(project.local(root, DIR).glob("*.json")):
        entry = parse(project.local(root, DIR + "/" + p.name).read_bytes())
        check(entry["version"] == 1 and entry["observation"]["id"] == p.stem, "Invalid receipt.")
        rows.append(validate(entry["observation"]))
    return rows


def legacy(root):
    """Read old chat history in place. Preserve ambiguity and leave originals untouched."""
    for p in sorted(project.local(root, "vault/chat").glob("*.json")):
        data = parse(project.local(root, "vault/chat/" + p.name).read_bytes())
        for item in data.get("items", []):
            yield dict(subject=item.get("subject"), target=item["target"], source=p.name,
                       route=item.get("route"), stage=item.get("stage"))


def screen(data, rows, old=()):
    key, target = data["subject"], identifier(data["target"])
    check(key in PROCEDURES and isinstance(data["result"], str) and data["result"].strip(), "Missing proposed result.")
    matches = [r for r in rows if (r["subject"], r["target"]) == (key, target)]
    check(isinstance(data["sources"], dict), "Expected source evidence.")
    incomplete = []
    for source in SOURCES:
        evidence = data["sources"].get(source, {})
        if (not isinstance(evidence, dict) or evidence.get("subject") != key or evidence.get("target") != target
                or evidence.get("complete") is not True or not isinstance(evidence.get("reference"), str)
                or not evidence["reference"].strip()
                or not isinstance(evidence.get("results"), list)
                or not all(isinstance(r, str) and r.strip() for r in evidence["results"])):
            incomplete.append(source)
            continue
        matches.extend(dict(result=r, source=evidence["reference"]) for r in evidence["results"])
    history = [r for r in old if r["target"] == target and r["subject"] in (None, key)]
    duplicate = any(r["result"].strip() == data["result"].strip() for r in matches)
    check(isinstance(data.get("difference", ""), str), "Describe the difference.")
    status = ("duplicate" if duplicate else "incomplete" if incomplete else
              "compare" if (matches or history) and not data.get("difference", "").strip() else "review")
    return dict(status=status, missing=incomplete, prior=matches, legacy=history,
                claimAuthorized=False, publicationAuthorized=False)


def report(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["subject"]].append(row)
    result = {}
    for key, items in groups.items():
        counts = {k: sum(r[k] for r in items) for k in FLAGS}
        cost = None if any(r.get("cost") is None for r in items) else sum(r["cost"] for r in items)
        seconds = sum(r["agentSeconds"] for r in items)
        result[key] = dict(counts, attempts=len(items), agentSeconds=seconds, cost=cost,
                           workUnitSeconds=sum(r["wallSeconds"] for r in items),
                           verifiedPerHour=counts["verified"]*3600/seconds if seconds else None,
                           originalPerHour=counts["original"]*3600/seconds if seconds else None,
                           costPerVerified=cost/counts["verified"] if cost is not None and counts["verified"] else None,
                           acceptanceRate=counts["accepted"]/counts["submitted"] if counts["submitted"] else None,
                           mergeRate=counts["merged"]/counts["submitted"] if counts["submitted"] else None,
                           duplicateRate=counts["duplicate"]/len(items),
                           insights=[r["result"] for r in items if r["progress"]],
                           recommendations=[r["next"] for r in items if r.get("next")],
                           unused=[r["unused"] for r in items if r.get("unused")])
    return result


def execute(args, data):
    root = project.project_root(args.project or Path.cwd())
    with Store(project.settings(root), readonly=True) as db:
        access = db.bind({})["permissions"]
    check(access["storage"] == "vault", "Private Vault required.")
    if args.action == "record":
        return record(root, data)
    rows = read(root)
    if args.action == "cycle":
        from lts_research.skills.subject_cycle import decide
        return decide(data, rows, legacy(root), evolve=access["learning"] == "evolve")
    if args.action == "screen":
        return screen(data, rows, legacy(root))
    if args.action == "search":
        return [r for r in rows if args.tag in r["tags"]]
    if args.action == "report":
        return dict(subjects=report(rows), historical=list(legacy(root)))
    if args.action == "evaluate" or (args.action == "plan" and "experiment" in data):
        from lts_research.evaluation.subject_evolve import evaluate
        check(access["learning"] == "evolve", "Evolve required.")
        advice = evaluate(rows, data["experiment"])
        if args.action == "evaluate":
            return advice
        from lts_research.skills.subject_planner import plan
        return dict(plan(dict(data, history=rows), changes=advice["changes"]), evaluation=advice)
    if args.action == "plan":
        from lts_research.skills.subject_planner import plan
        return plan(dict(data, history=rows))
    raise ValueError("Unknown Vault action")
