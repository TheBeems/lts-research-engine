"""Offline-only projection. Return bytes and hashes, never dispatch a proposal."""
from . import problems, findings, reviews, evidence, vault_catalog, backfill, knowledge
from .archive_remote import MAIN, blob_id
from lts_research.config import check, parse
from lts_research.ledger import canonical, digest


def plan(db, root, source, selected, annotations=None, *, indexes=False):
    check(getattr(source, "offline", False), "Preview requires a local source.")
    head = source.head(MAIN)
    check(dict(db.execute("SELECT * FROM refs")) == {MAIN:head} and
          db.execute("SELECT refs FROM generations WHERE version=?", (knowledge.VERSION,)).fetchone()
          == (backfill.snapshot(db),), "Refresh the private index first.")
    tree = source.tree(head)
    folders = {parse(raw)["id"]:p.removesuffix("/problem.json") for p,raw in
               db.execute("SELECT path,data FROM objects WHERE path LIKE '%/problem.json'")}
    parents = {problems.umbrella(p).split("/")[-1]:problems.umbrella(p)
               for p in folders.values() if "/members/" in p}
    locations = parents | folders
    check(selected and set(selected)<=locations.keys(), "Select known problems.")
    scoped = {folders[key] for key in selected if key in folders}
    bases = {problems.umbrella(locations[key]) for key in selected}
    extra = problems.changes(tree,annotations or {})
    from . import assessments
    for path, raw in (annotations or {}).items():
        check(problems.base(path) in scoped, "Unselected editorial target.")
        if assessments.PATH.fullmatch(path):
            doc = assessments.read(path, raw)
            check(folders.get(doc["family"]) == problems.base(path)
                  and assessments.coverage(db, doc["family"]) == doc["coverage"]
                  and all(assessments.verify(db, path, row, tree) for row in doc["claims"]),
                  "Refresh the evidence before preview.")
        else:
            check(findings.PATH.fullmatch(path), "Only scoped editorial files may be added.")
    db.execute("SAVEPOINT preview")
    try:
        for path, raw in extra.items():
            tree[path] = blob_id(raw)
            db.execute("INSERT INTO objects VALUES(?,?,?)", (path,tree[path],raw))
        findings.sync(db,tree)
        check(not any(db.execute("SELECT 1 FROM editorial WHERE path=? AND state<>'current'",
                                 (p,)).fetchone() for p in extra), "Stale proposed annotation.")
        pages = vault_catalog.render(root,db,tree,selected)
        changes = dict(extra)
        for path, raw in pages.items():
            if problems.umbrella(path) not in bases:
                if not indexes:
                    continue
                check(path in ("README.md","indexes/problems.md","indexes/knowledge.md",
                               "indexes/submissions.md","indexes/coverage.md"), "Unexpected index.")
            if tree.get(path) != blob_id(raw):
                changes[path] = raw
        visible = {i for i, in db.execute("SELECT id FROM annotations")}
        return changes, dict(head=head, extractor=knowledge.VERSION,
            selected=sorted(selected), inventory=digest(canonical(tree)),
            evidence=evidence.coverage(db), events=db.execute("SELECT count(*) FROM supplements").fetchone()[0],
            decisions=len(reviews.latest(root,db,visible)), annotations=len(extra), pages=len(pages),
            changes={path:dict(before=None if path in extra else tree.get(path), after=blob_id(raw))
                     for path,raw in sorted(changes.items())})
    finally:
        db.execute("ROLLBACK TO preview")
        db.execute("RELEASE preview")
