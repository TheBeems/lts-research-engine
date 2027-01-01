"""Resumable public PR pages. Prove coverage from fresh identities, never from a cursor."""
from lts_research.lts.network import Pool as ThreadPoolExecutor
from contextlib import closing
import sqlite3

from lts_research.config import check, parse
from lts_research.ledger import canonical, digest
from lts_research.lts.verification import UPSTREAM, positive

BATCH = 20
PAGE = 25
DETAILS = 50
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


def changed_files(numbers, request, *, paths=True):
    """Fetch only changed comparisons, including identities in the same response."""
    check(0 < len(numbers) <= DETAILS and all(positive(n) for n in numbers), "Invalid PR detail batch.")
    fields = " ".join(f"p{i}:pullRequest(number:{n}){{...Comparison}}" for i, n in enumerate(numbers))
    selection = " files(first:10){totalCount nodes{path changeType}}" if paths else ""
    query = ('query{repository(owner:"lefttosolve2",name:"open-math-agents"){nameWithOwner '
             + fields + "}} fragment Comparison on PullRequest{" + FIELDS
             + " changedFiles author{login}" + selection + "}")
    result = request("graphql", "-f", "query=" + query)
    check(not result.get("errors"), "Incomplete PR detail response.")
    repo = result["data"]["repository"]
    check(repo["nameWithOwner"] == UPSTREAM, "Wrong repository.")
    return [repo.get(f"p{i}") for i in range(len(numbers))]


def fallback(row):
    nodes = row["files"]["nodes"]
    return len(nodes) != row["changedFiles"] or any(f["changeType"] == "RENAMED" for f in nodes)


def save(db, index, record):
    raw = canonical(record)
    db.execute("INSERT OR REPLACE INTO pages VALUES(?,?,?)", (index, raw, digest(raw)))


def capture(client, db, index, cursor, pool):
    client.authorize()
    page = client.page(cursor, True)
    nodes = page["nodes"]
    check(isinstance(nodes, list) and len(nodes) <= PAGE and all(positive(row["changedFiles"]) for row in nodes),
          "Invalid inventory page.")
    ids = [identity(row) for row in nodes]
    files = list(pool.map(client.files, nodes))
    # REST fallback pages are fetched separately from their identities.
    if any(map(fallback, nodes)):
        client.authorize()
        check([identity(row) for row in client.page(cursor, False)["nodes"]] == ids,
              "PR changed during file collection.")
    info = page["pageInfo"]
    check(type(info["hasNextPage"]) is bool and (not info["hasNextPage"] or
          (nodes and info["endCursor"] and cursor != info["endCursor"])), "Broken page cursor.")
    record = dict(cursor=cursor, info=info, ids=ids, files=files, counts=[r["changedFiles"] for r in nodes])
    with db:
        save(db, index, record)
    return record


def refresh_paths(client, db, pool, changed):
    # Each entry carries the page and slot to update only after exact comparison checks.
    def fetch(group):
        client.authorize()
        rows = client.details([row["number"] for _, _, row in group], client.metadata)
        check(len(rows) == len(group), "Missing changed PR details.")
        for row, (_, _, expected) in zip(rows, group):
            check(isinstance(row, dict) and identity(row) == expected and positive(row.get("changedFiles")),
                  "PR changed during detail collection.")
        return rows

    entries = [(page, slot, row) for _, page, ids in changed
               for slot, row in enumerate(ids) if page["ids"][slot] != row]
    groups = [entries[i:i+DETAILS] for i in range(0, len(entries), DETAILS)]
    for group, rows in zip(groups, pool.map(fetch, groups)):
        files = list(pool.map(client.files, rows))
        # A separate REST read for renames or long lists needs a second identity check.
        extra = [entry for entry, row in zip(group, rows) if fallback(row)]
        if extra:
            check([r["changedFiles"] for r in fetch(extra)] ==
                  [r["changedFiles"] for r in rows if fallback(r)], "PR file count changed during refresh.")
        for (page, slot, expected), row, paths in zip(group, rows, files, strict=True):
            page["ids"][slot] = expected
            page["counts"][slot] = row["changedFiles"]
            page["files"][slot] = paths
    with db:
        for index, page, ids in changed:
            check(page["ids"] == ids, "Unverified PR identity.")
            save(db, index, page)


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
            verified, changed = [], []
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
                check(page["cursor"] == cursor and page["info"] == info and
                      [r["number"] for r in ids] == [r["number"] for r in page["ids"]],
                      "PR changed during refresh.")
                if ids != page["ids"]:
                    changed.append((i, page, ids))
                verified.append((page, ids))
                i += 1
            if changed:
                refresh_paths(client, db, pool, changed)
            for page, ids in verified:
                for row, files, count in zip(ids, page["files"], page["counts"], strict=True):
                    check(row["number"] not in rows and positive(count) and len(files) == count,
                          "Duplicate PR or incomplete changed paths.")
                    rows[row["number"]] = (dict(row, changedFiles=count), files)
        check(i == len(cursors) and len(rows) == total, "Incomplete PR history.")
        return rows.values()
