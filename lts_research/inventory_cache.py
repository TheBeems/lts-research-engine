"""Resumable public PR pages. Prove coverage from fresh identities, never from a cursor."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import sqlite3

from .config import check, parse
from .ledger import canonical, digest
from .verification import UPSTREAM, positive

BATCH = 20
PAGE = 25
FIELDS = "number state baseRefName baseRefOid headRefOid"


def identities(cursors, request):
    # Pass opaque cursors as variables. Query file counts only on the pinned file read.
    check(0 < len(cursors) <= BATCH, "Invalid inventory batch.")
    variables, fields, args = [], [], []
    for i, cursor in enumerate(cursors):
        variables.append(f"$c{i}:String")
        args += ["-f", f"c{i}={cursor}"] if cursor else []
        fields.append(f"p{i}:pullRequests(first:{PAGE},after:$c{i},orderBy:{{field:CREATED_AT,direction:ASC}})"
                      f"{{totalCount pageInfo{{endCursor hasNextPage}} nodes{{{FIELDS}}}}}")
    query = ("query(" + ",".join(variables) + '){repository(owner:"lefttosolve2",name:"open-math-agents")'
             + "{nameWithOwner " + " ".join(fields) + "}}")
    result = request("graphql", "-f", "query=" + query, *args)
    check(not result.get("errors"), "Incomplete inventory refresh.")
    repo = result["data"]["repository"]
    check(repo["nameWithOwner"] == UPSTREAM, "Wrong repository.")
    return [repo[f"p{i}"] for i in range(len(cursors))]


def identity(row):
    check(positive(row["number"]) and
          row["state"] in ("OPEN", "CLOSED", "MERGED"), "Incomplete PR identity.")
    return {key: row[key] for key in FIELDS.split()}


def capture(client, db, index, cursor, pool):
    client.authorize()
    page = client.page(cursor, True)
    nodes = page["nodes"]
    check(isinstance(nodes, list) and len(nodes) <= PAGE and all(positive(row["changedFiles"]) for row in nodes),
          "Invalid inventory page.")
    ids = [identity(row) for row in nodes]
    files = list(pool.map(client.files, nodes))
    # REST fallback pages are fetched separately from their identities.
    if any(len(row["files"]["nodes"]) != row["changedFiles"] or
           any(f["changeType"] == "RENAMED" for f in row["files"]["nodes"]) for row in nodes):
        client.authorize()
        check([identity(row) for row in client.page(cursor, False)["nodes"]] == ids,
              "PR changed during file collection.")
    info = page["pageInfo"]
    check(type(info["hasNextPage"]) is bool and (not info["hasNextPage"] or
          (nodes and info["endCursor"] and cursor != info["endCursor"])), "Broken page cursor.")
    record = dict(cursor=cursor, info=info, ids=ids, files=files, counts=[r["changedFiles"] for r in nodes])
    raw = canonical(record)
    with db:
        db.execute("INSERT OR REPLACE INTO pages VALUES(?,?,?)", (index, raw, digest(raw)))
    return record


def cached_inventory(client, path):
    with closing(sqlite3.connect(path)) as db, ThreadPoolExecutor(max_workers=4) as pool:
        db.execute("CREATE TABLE IF NOT EXISTS pages (n INTEGER PRIMARY KEY, body BLOB, sha TEXT)")
        cursors = []
        cursor = None
        for n, raw, checksum in db.execute("SELECT n,body,sha FROM pages ORDER BY n"):
            check(n == len(cursors) and digest(raw) == checksum, "Damaged public page cache.")
            page = parse(raw)
            check(page["cursor"] == cursor, "Disconnected inventory cursor.")
            cursors.append(cursor)
            if not page["info"]["hasNextPage"]:
                # Always read the last page again to include newly opened PRs.
                cursors.pop()
                break
            cursor = page["info"]["endCursor"]

        seen = set(cursors)
        while True:
            check(cursor not in seen, "Repeated PR cursor.")
            seen.add(cursor)
            page = capture(client, db, len(cursors), cursor, pool)
            cursors.append(cursor)
            if not page["info"]["hasNextPage"]:
                break
            cursor = page["info"]["endCursor"]

        def refresh(group):
            client.authorize()
            pages = client.batch(group, client.metadata)
            check(len(pages) == len(group), "Missing inventory response.")
            return pages

        rows, total, i = {}, None, 0
        groups = [cursors[j:j+BATCH] for j in range(0, len(cursors), BATCH)]
        batches = (pages for start in range(0, len(groups), 4)
                   for pages in pool.map(refresh, groups[start:start+4]))
        for pages in batches:
            for current in pages:
                client.authorize()
                cursor = cursors[i]
                info = current["pageInfo"]
                more = i+1 < len(cursors)
                check(info["hasNextPage"] is more and (not more or info["endCursor"] == cursors[i+1]),
                      "Changed inventory boundaries. Refresh before screening.")
                total = current["totalCount"] if total is None else total
                check(type(total) is int and total == current["totalCount"], "Changing inventory count.")
                raw, checksum = db.execute("SELECT body,sha FROM pages WHERE n=?", (i,)).fetchone()
                check(digest(raw) == checksum, "Damaged public page cache.")
                page = parse(raw)
                ids = [identity(row) for row in current["nodes"]]
                if ids != page["ids"]:
                    page = capture(client, db, i, cursor, pool)
                check(page["cursor"] == cursor and ids == page["ids"] and page["info"] == info,
                      "PR changed during refresh.")
                for row, files, count in zip(ids, page["files"], page["counts"], strict=True):
                    check(row["number"] not in rows and positive(count) and len(files) == count,
                          "Duplicate PR or incomplete changed paths.")
                    rows[row["number"]] = (dict(row, changedFiles=count), files)
                i += 1
        check(i == len(cursors) and len(rows) == total, "Incomplete PR history.")
        return rows.values()
