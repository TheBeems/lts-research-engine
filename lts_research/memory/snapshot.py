"""Index a private problem tree transactionally. Derived pages are never inputs."""
from contextlib import closing
from . import assessments, dossier, findings, knowledge, problems as fmt, reviews, shared
from .archive_remote import MAIN, blob_id
from lts_research.ledger import canonical, digest
from lts_research.config import check, parse


def sync(root, cfg, source):
    head = source.head(MAIN)
    heads = {MAIN: head}
    with closing(shared.cache(root, cfg, True)) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS refs(branch TEXT PRIMARY KEY, sha TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS objects(path TEXT PRIMARY KEY, sha TEXT, data BLOB)")
        for t in ("records", "research", "supplements"):
            branch = ",branch TEXT" if t == "records" else ""
            db.execute(f"CREATE TABLE IF NOT EXISTS {t}(path TEXT PRIMARY KEY, sha TEXT{branch},data BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS targets(root TEXT, path TEXT, PRIMARY KEY(root,path))")
        knowledge.schema(db)
        old = dict(db.execute("SELECT * FROM refs"))
        changed = removed = 0
        tree = None
        offline = getattr(source,"offline",False)
        incomplete = offline and dossier.current(db) and db.execute(
            "SELECT 1 FROM assets WHERE state IN ('pending','unavailable') LIMIT 1").fetchone()
        if heads != old or not dossier.current(db) or incomplete:
            tree = source.tree(head)
            fmt.changes(tree, {})
            wanted = {p: h for p,h in tree.items() if any(m.fullmatch(p) for m in
                      (fmt.NOTE, fmt.SESSION, fmt.REVIEW, fmt.EVENT, findings.PATH,
                       fmt.DESCRIPTOR, fmt.HEADER_PATH, assessments.PATH))}
            prior = dict(db.execute("SELECT path,sha FROM objects"))
            gone = prior.keys()-wanted.keys()
            removed = len(gone)
            db.executemany("DELETE FROM objects WHERE path=?", [(p,) for p in gone])
            folders = fmt.layout(tree)
            for path, sha in wanted.items():
                if prior.get(path) == sha:
                    continue
                raw = source.blob(sha, limit=4194304)
                check(blob_id(raw) == sha, "Object changed during sync.")
                if assessments.PATH.fullmatch(path):
                    doc = assessments.read(path, raw)
                    check(fmt.folder(doc["family"], folders) == fmt.base(path), "Wrong assessment target.")
                db.execute("INSERT OR REPLACE INTO objects VALUES(?,?,?)", (path, sha, raw))
                changed += 1
            modified = gone | {p for p,sha in wanted.items() if prior.get(p) != sha}
            rebuild_all = not dossier.current(db) or any(
                fmt.SESSION.fullmatch(p) or fmt.HEADER_PATH.fullmatch(p) for p in modified)
            if not rebuild_all:
                # A packet can be unchanged while its referenced bytes disappear.
                assets = dict(db.execute("SELECT path,sha FROM assets"))
                modified.update(p for p,h in assets.items() if tree.get(p)!=h)
                modified.update(p for p in tree if "/artifacts/" in p and p not in assets)
            modified = {p for p in modified if not assessments.PATH.fullmatch(p)}
            if rebuild_all or any(not findings.PATH.fullmatch(p) for p in modified):
                rebuild(db, tree)
            db.execute("DELETE FROM refs")
            db.execute("INSERT INTO refs VALUES(?,?)", (MAIN, head))
            from . import evidence
            evidence.sync(db, source, tree)
            if rebuild_all:
                dossier.build(db)
            else:
                dirty = {fmt.base(p) for p in modified if not findings.PATH.fullmatch(p)}
                families = {shared.problem(parse(raw)["id"]) for p,raw in db.execute(
                    "SELECT path,data FROM objects WHERE path LIKE '%/problem.json'")
                    if p.removesuffix("/problem.json") in dirty}
                if families or any(not findings.PATH.fullmatch(p) for p in gone):
                    dossier.build(db, None if gone else families)
                else:
                    from .backfill import snapshot
                    db.execute("INSERT OR REPLACE INTO generations VALUES(?,?)", (knowledge.VERSION,snapshot(db)))
            findings.sync(db, tree)
            from lts_research.research import structural_recall
            structural_recall.sync_cached(db)
        pulled = reviews.receive(root, db, source, tree)
        count = db.execute("SELECT count(*) FROM records").fetchone()[0]
        return dict(heads=heads, fetched=changed, removed=removed, records=count, annotationsFetched=pulled)


def rebuild(db, tree):
    for table in ("targets", "records", "research", "supplements"):
        db.execute(f"DELETE FROM {table}")
    folders = fmt.layout(tree)
    seen = set()
    for path, sha, raw in db.execute("SELECT * FROM objects ORDER BY path"):
        if fmt.HEADER_PATH.fullmatch(path):
            parent = path.removesuffix("/dossier.json")
            meta = parse(raw)
            check(len([p for p in folders.values()
                  if p.startswith(parent+"/members/")]) >= 2 and isinstance(meta.get("title"),str)
                  and meta["title"].strip(), "Invalid umbrella dossier.")
            continue
        if fmt.DESCRIPTOR.fullmatch(path):
            meta = parse(raw)
            check(fmt.folder(meta["id"], folders)+"/problem.json" == path
                  and meta.get("subject", path.split("/")[1]) == path.split("/")[1], "Wrong dossier identity.")
            if "/members/" in path:
                check(fmt.umbrella(path)+"/dossier.json" in tree, "Missing umbrella dossier.")
            continue
        if findings.PATH.fullmatch(path) or assessments.PATH.fullmatch(path):
            continue
        if fmt.EVENT.fullmatch(path):
            for line in raw.splitlines():
                event = parse(line)
                check(isinstance(event,dict) and "pr" in event and "target" in event, "Incomplete event.")
                dossier.validate_event(event)
                check(fmt.timeline(event, folders) == path, "Wrong event scope.")
                data = canonical(event)+b"\n"
                db.execute("INSERT INTO supplements VALUES(?,?,?)",
                           (path+"#"+digest(data), blob_id(data), data))
            continue
        if fmt.REVIEW.fullmatch(path):
            row = parse(raw)
            target = row["path"]
            code, meta = fmt.contribution(target, row["sha256"], folders)
            check(path == meta and code in tree, "Missing reviewed bytes.")
        else:
            row = fmt.decode(raw) if fmt.NOTE.fullmatch(path) else parse(raw)
            target = row["target"]
            check(row["id"] not in seen and path in fmt.files(row, folders), "Conflicting attempt identity.")
            seen.add(row["id"])
            if row.get("checkpoint"):
                cp = row["checkpoint"]
                asset = fmt.resolve(cp["path"], folders)
                check(asset in tree and tree[asset] == cp["blob"] and asset == fmt.asset(target, cp["artifact"], cp["artifactSha256"], folders),
                      "Missing Dot artifact.")
            if "research" in row:
                note = row.pop("research")
                check(note["record"] == blob_id(canonical(row)+b"\n") and shared.within(note["target"], target),
                      "Research note belongs to another attempt.")
                data = canonical(note)+b"\n"
                db.execute("INSERT INTO research VALUES(?,?,?)", (path, blob_id(data), data))
            raw = canonical(row)+b"\n"
        db.execute("INSERT INTO records VALUES(?,?,?,?)", (path, blob_id(raw), MAIN, raw))
        if not fmt.SESSION.fullmatch(path):
            db.execute("INSERT INTO targets VALUES(?,?)", (shared.problem(target),path))
