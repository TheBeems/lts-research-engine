"""Rank open obligations on explicitly evidenced, merged reduction paths."""
from contextlib import closing
import re

from lts_research.memory.archive_remote import MAIN, blob_id, oid
from lts_research.config import check, fields, parse
from lts_research.memory.shared import cache
from lts_research.memory.problems import contribution, layout
from lts_research.lts.targets import text
from lts_research.lts.verification import Scope


def followups(root, cfg, graph, pin, evidence, owner):
    fields(evidence, ("snapshot", "revision", "merges"))
    check(evidence["snapshot"] == pin and evidence["revision"] == graph.revision
          and graph.complete and isinstance(evidence["merges"], list), "Incomplete or stale inventory.")
    candidates, seen = {}, set()
    with closing(cache(root, cfg)) as db:
        db.execute("BEGIN")
        folders = layout(p for p, in db.execute("SELECT path FROM objects WHERE path LIKE '%/problem.json'"))
        for item in evidence["merges"]:
            fields(item, ("target", "owner", "repository", "pr", "head", "path", "merge",
                          "mainSha256", "base", "state"))
            Scope(item["pr"], item["head"], item["path"], item["repository"])
            parent = item["target"]
            expected = "reductions/" + ".".join(parent.split("/")[1:]) + ".lean"
            check(item["owner"] == text(owner) and item["state"] == "merged" and item["base"] == MAIN
                  and oid(item["merge"]) and item["path"] == expected and parent not in seen
                  and re.search(r"/R[1-9][0-9]*$", parent), "Wrong owner or unconfirmed merge path.")
            seen.add(parent)
            row = db.execute("SELECT sha,data FROM records WHERE branch=? AND path=?",
                             (MAIN, contribution(expected,item["mainSha256"],folders)[1])).fetchone()
            check(row and blob_id(row[1]) == row[0], "Missing or corrupt private evidence.")
            meta = parse(row[1])
            check(meta["sha256"] == item["mainSha256"] and meta["path"] == expected,
                  "Archived bytes differ from upstream evidence.")
            if not graph.explain(parent)["eligible"] or graph.rows[parent]["status"] != "reduced":
                continue
            queue = list(graph.rows[parent]["children"])
            for key in queue:
                leaf = graph.rows.get(key)
                if not leaf:
                    continue
                queue.extend(leaf["children"])
                if leaf["status"] != "open" or leaf["children"]:
                    continue
                route = graph.explain(key)
                if not route["eligible"] or not re.search(r"/H[1-9][0-9]*$", key):
                    continue
                siblings = []
                for ancestor, others in graph.lineage(key):
                    # R nodes below a problem are alternative proofs, not joint obligations.
                    if re.search(r"/R[1-9][0-9]*$", ancestor):
                        siblings.extend(others)
                pending = []
                for other in siblings:
                    info = graph.explain(other)
                    if info["progress"] == "proved" and set(info["blockedBy"]) == {"proved"}:
                        continue
                    pending.append(other)
                if key not in candidates or len(candidates[key]["parent"]) < len(parent):
                    candidates[key] = dict(target=key, parent=parent, pr=item["pr"], pin=leaf["pin"],
                                           remainingSiblings=pending, status="revalidate")
    candidates = sorted(candidates.values(), key=lambda c: (len(c["remainingSiblings"]), c["target"]))
    return dict(snapshot=pin, candidates=candidates[:5], total=len(candidates),
                verified=False, publicAuthorized=False)
