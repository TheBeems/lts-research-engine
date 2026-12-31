"""Read-only browser projections. Files are fixed by the local operator at startup."""
from collections import Counter
import sqlite3

from .config import ConfigError, check, fingerprint, parse
from .ledger import Usage
from lts_research.research.planning import rank
from lts_research.research.scheduler import simulate
from lts_research.lts.target_cli import read_snapshot, require_snapshot
from lts_research.evaluation.target_fixture import demo
from lts_research.lts.targets import Graph
from lts_research.memory.vault import archive, target
from lts_research.lts.verification import replay


def shortlist(path, run, query="", limit=30, expected=None):
    require_snapshot(run["permissions"])
    if path:
        graph, pin = read_snapshot(path, expected)
    else:
        data = demo()
        graph, pin = Graph(data), fingerprint(data)
    check(expected is None or pin == expected, "Snapshot changed. Refresh the selection.")
    ranked = rank(graph, run)
    check(isinstance(query, str) and len(query)<=256, "Shorten the query.")
    query = query.strip().casefold()
    rows = []
    for item in ranked["candidates"]:
        key = item["id"]
        row = graph.rows[key]
        if query and not any(query in row[k].casefold() for k in ("id", "statement", "declaration")):
            continue
        rows.append(dict(id=key, progress=item["progress"], declaration=row["declaration"],
                         siblings=item["siblingCount"]))
        if len(rows) == limit:
            break
    return graph, dict(pin=pin, revision=graph.revision, total=len(graph.rows), sample=not path,
                       eligible=len(ranked["candidates"]), rows=rows, missing=ranked["missing"])


def inspect_target(graph, key):
    row = graph.open(key)
    info = graph.explain(key)
    check(info["eligible"], "Choose an eligible target.")
    return dict(info, statement=row["statement"], definitions=row["definitions"],
                declaration=row["declaration"], signals=row["signals"])


def research(path, run, data):
    if data.get("action") == "search":
        _, summary = shortlist(path, run, data.get("query", ""), expected=data.get("expected"))
        return summary
    check(isinstance(data.get("pin"), str), "Refresh the snapshot selection.")
    graph, info = shortlist(path, run, expected=data["pin"])
    check(not info["missing"], "Resolve the missing strategy inputs.")
    key = data["target"]
    target_info = inspect_target(graph, key)
    if data["action"] == "target":
        return target_info
    check(data["action"] == "simulate", "Unknown operation.")
    return simulate(graph, run, key, data["tokens"], data["seconds"])


def recent(db, limit, offset=0):
    return [ref for ref, in db.db.execute(
        "SELECT ref FROM records ORDER BY seq DESC LIMIT ? OFFSET ?", (limit, offset))]


def summary(db, ref):
    item = db.read(ref)
    return dict(attempt=ref, target=item["target"]["id"], revision=item["target"]["revision"],
                mechanism=item["facts"]["mechanism"], role=item["actor"]["role"],
                level=item["facts"]["level"], remaining=len(item["facts"]["unresolved"]))


def history(directory, path, run, data):
    mode = run["permissions"]["storage"]
    check(mode != "none", "History disabled.")
    check(directory is not None, "Attach a Vault with --vault when opening the editor.")
    with archive(directory, mode) as db:
        if "attempt" in data:
            ref = data["attempt"]
            item = db.read(ref)
            original = item["target"]
            # The operator must supply current assumptions to revalidate, never infer them from history.
            if "assumptions" not in data:
                return dict(summary=summary(db, ref), facts=item["facts"], assumptions=original["assumptions"],
                            usage=item["usage"], actor=item["actor"], artifact=item["artifact"])
            require_snapshot(run["permissions"])
            check(path is not None, "Attach the current snapshot before resuming.")
            graph, pin = read_snapshot(path)
            check(original["id"] in graph.rows, "Target absent from the current snapshot. Revalidate.")
            row = graph.open(original["id"])
            check(graph.explain(original["id"])["eligible"], "Target is no longer eligible. Revalidate.")
            return db.resume(ref, target(row, pin, data["assumptions"]))
        offset = data.get("offset",0)
        query = data.get("query","")
        check(type(offset) is int and 0 <= offset < 2**31 and isinstance(query,str)
              and len(query)<=256, "Invalid page.")
        if query.strip():
            refs = [hit["attempt"] for hit in db.search(query, 100)]
            found = refs[offset:offset+21]
        else:
            found = recent(db,21,offset)
        return dict(rows=[summary(db,ref) for ref in found[:20]], more=len(found)>20, offset=offset)


def usage(db):
    roles, levels, mechanisms = Counter(), Counter(), Counter()
    tokens = known = observed = 0
    refs = recent(db, 1000)
    for ref in refs:
        item = db.read(ref)
        roles[item["actor"]["role"]] += 1
        levels[item["facts"]["level"]] += 1
        mechanisms[item["facts"]["mechanism"]] += 1
        observed += int("observation" in item)
        cost = Usage(**item["usage"]).totals()
        if cost is not None:
            known += 1
            tokens += cost[0] + cost[2]
    return dict(sample=len(refs), roles=roles, levels=levels, observations=observed, known=known,
                tokens=tokens if known else None, methods=mechanisms.most_common(5))


def overview(workspace, run, insights=False):
    result = {}
    if not insights:
        try:
            graph, result["catalogue"] = shortlist(workspace.snapshot, run, limit=5)
            if result["catalogue"]["rows"]:
                result["first"] = inspect_target(graph,result["catalogue"]["rows"][0]["id"])
        except (ConfigError, OSError, ValueError, TypeError, KeyError):
            result["catalogueIssue"] = "No authorized, valid snapshot. Check the source and grants."
    mode = run["permissions"]["storage"]
    if mode == "none":
        result["historyIssue"] = "History disabled"
    elif workspace.vault is None:
        result["historyIssue"] = "No Vault attached"
    else:
        try:
            with archive(workspace.vault,mode) as db:
                result["attempts"] = db.checkpoint()[0]
                if insights:
                    result["usage"] = usage(db)
                else:
                    result["recent"] = [summary(db,ref) for ref in recent(db,4)]
        except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
            result["historyIssue"] = "Archive unavailable. Check integrity before resuming."
    if insights and workspace.evidence and mode != "none":
        grants = run["permissions"]["roles"].get("lead",{}).get("operations",{})
        if "verification.read" in grants:
            result["evidence"] = replay(parse(workspace.evidence.read_bytes()))
    return result
