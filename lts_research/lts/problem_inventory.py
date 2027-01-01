"""Best-effort problem discovery. Never cache a negative search or a PR's current state."""
from contextlib import closing
import re
import sqlite3

from lts_research.config import check, parse
from lts_research.lts.inventory_cache import DETAILS, changed_files, identity
from lts_research.ledger import canonical, digest
from lts_research.lts.verification import UPSTREAM, positive

PAGE = 100
MAX_HITS = 300
REVIEW_BYTES = 16000


def history_matches(inventory):
    path = inventory["path"]
    return sorted((dict(number=r["number"], head=r["head"]) for r in inventory["pulls"]
                   if r["state"] != "open" and any(path in (f["filename"], f.get("previous_filename"))
                                                    for f in r["files"])), key=lambda hit: hit["number"])


def prior_work(client, path, matches):
    """Read pinned public files and all three discussion streams for attribution."""
    from lts_research.lts.targets import text
    coverage(path)
    work = []
    for hit in matches:
        number, head = hit["number"], hit["head"]
        check(positive(number), "Invalid prior PR.")
        pull = f"pulls/{number}"
        row = client.read(pull)
        check(row["number"] == number and row["state"] == "closed" and row["head"]["sha"] == head
              and row["base"]["repo"]["full_name"] == UPSTREAM, "Changed historical PR.")
        item = dict(number=number, head=head, author=text(row["user"]["login"]), path=path,
                    proposedFile=text(getattr(client, "historical_source", client.source)(head, path)), description=row["body"], discussion=[])
        work.append(item)
        check(len(canonical(work)) <= REVIEW_BYTES, "Historical files exceed the review window.")
        for route in (f"issues/{number}/comments", pull+"/reviews", pull+"/comments"):
            rows = client.read(route+"?per_page=100")
            check(isinstance(rows, list) and len(rows) < 100, "Incomplete historical discussion.")
            for comment in rows:
                item["discussion"].append(dict(stream=route, author=text(comment["user"]["login"]),
                                               body=comment["body"], state=comment.get("state")))
            check(len(canonical(work)) <= REVIEW_BYTES, "Historical discussion exceeds the review window.")
    return work


def coverage(path):
    # A reduction is a contribution to the parent leaf, not a new proof target.
    # Search that full leaf ID (including its existing suffixes); inspect the
    # exact proposed reduction filename in all returned PRs, including batches.
    pattern = (r"reductions/([A-Za-z0-9_][A-Za-z0-9_.-]{0,199})\.R[1-9][0-9]*\.lean"
               if isinstance(path, str) and path.startswith("reductions/") else
               r"(?:proofs|statements)/([A-Za-z0-9_][A-Za-z0-9_.-]{0,199})\.lean")
    match = re.fullmatch(pattern, path) if isinstance(path, str) else None
    check(match and ".." not in path, "Invalid problem search path.")
    return dict(scope="problem-v1", node=match[1], states="all", batches="indexed-mentions",
                completeSearch=True, exhaustive=False)


def search(client, node):
    # Include closed and merged PRs and batch file lists in descriptions and verdict comments.
    query = f'repo:{UPSTREAM} is:pr in:title,body,comments "{node}"'
    numbers = set()
    total = None
    while total is None or len(numbers) < total:
        client.authorize()
        result = client.metadata("--method", "GET", "search/issues", "-f", "q="+query,
                                 "-F", f"per_page={PAGE}", "-F", f"page={len(numbers)//PAGE+1}",
                                 "-f", "sort=created", "-f", "order=asc")
        count, items = result["total_count"], result["items"]
        check(result["incomplete_results"] is False and type(count) is int and 0 <= count <= MAX_HITS
              and (total is None or count == total) and isinstance(items, list)
              and len(items) == min(PAGE, count-len(numbers)), "Incomplete or excessive problem PR search.")
        total = count
        for item in items:
            n = item["number"]
            check(positive(n) and n not in numbers and
                  item["pull_request"]["url"] == f"https://api.github.com/repos/{UPSTREAM}/pulls/{n}",
                  "Duplicate or foreign problem PR.")
            numbers.add(n)
    return sorted(numbers)


def _rows(client, numbers, *, paths=False):
    rows = []
    for offset in range(0, len(numbers), DETAILS):
        group = numbers[offset:offset+DETAILS]
        client.authorize()
        details = getattr(client, "scoped_details", changed_files)
        batch = details(group, client.metadata, paths=paths)
        check(len(batch) == len(group), "Missing problem PRs.")
        for n, row in zip(group, batch):
            check(row and row["number"] == n and positive(row["changedFiles"])
                  and row["changedFiles"] <= 3000, "Incomplete problem PR details.")
            info = dict(identity(row), changedFiles=row["changedFiles"],
                        author=(row.get("author") or {}).get("login"))
            if paths and "files" in row:
                info["files"] = row["files"]
            rows.append(info)
    return rows


def scoped_pairs(client, path, *, additional=()):
    node = coverage(path)["node"]
    check(len(additional) <= DETAILS and all(positive(n) for n in additional), "Invalid extra PR numbers.")
    numbers = sorted(set(search(client, node)).union(additional))
    if not numbers:
        return []
    rows = _rows(client, numbers, paths=True)
    pairs = []
    # Use a separate table in the existing public cache. Commit only stable comparisons.
    with closing(sqlite3.connect(client.cache_path or ":memory:")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS comparisons (key TEXT PRIMARY KEY, body BLOB, sha TEXT)")
        pending = []
        for row in rows:
            key = digest(canonical([UPSTREAM, row["number"], row["baseRefOid"], row["headRefOid"],
                                    row["changedFiles"]]))
            hit = db.execute("SELECT body,sha FROM comparisons WHERE key=?", (key,)).fetchone()
            if hit:
                raw, checksum = hit
                check(digest(key.encode()+raw) == checksum, "Damaged PR comparison cache.")
                files = parse(raw)
            else:
                files = client.files(row)
                raw = canonical(files)
                pending.append((key, raw, digest(key.encode()+raw)))
            check(isinstance(files, list) and len(files) == row["changedFiles"], "Missing changed paths.")
            pairs.append((row, files))
        identities = [{k: v for k, v in row.items() if k != "files"} for row in rows]
        check(_rows(client, numbers) == identities, "Problem PR changed during screening.")
        db.executemany("INSERT OR REPLACE INTO comparisons VALUES(?,?,?)", pending)
    return pairs
