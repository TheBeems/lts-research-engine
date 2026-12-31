"""Local read providers over one ordered, normalized catalogue."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3

from lts_research.config import check, fingerprint, parse
from lts_research.ledger import canonical
from lts_research.lts.target_cli import read_snapshot
from lts_research.lts.targets import text

APP = 0x4C545304


def from_snapshot(path, expected=None):
    graph, pin = read_snapshot(path, expected)
    check(graph.complete, "Incomplete snapshot. Restore missing pages before catalogue search.")
    rows = []
    for key, row in graph.rows.items():
        info = graph.explain(key)
        rows.append(dict(id=key, decl=row["declaration"], source=row["evidence"],
                         status=info["progress"] or "unknown", blockers=info["blockedBy"],
                         text=row["declaration"] + "\n" + row["statement"], record=row))
    return Catalogue(graph.revision, rows, pin)


class Catalogue:
    name = "snapshot"
    detail_available = True

    def __init__(self, revision, rows, snapshot=None):
        self.revision = text(revision)
        self.rows = deepcopy(rows)
        self.index = {}
        for row in self.rows:
            check(isinstance(row, dict), "Invalid catalogue row.")
            for field in ("id", "decl", "source", "text", "status"):
                check("\0" not in text(row.get(field)), "Invalid catalogue field.")
            check(row["id"] not in self.index, "Duplicate catalogue ID.")
            self.index[row["id"]] = row
        self.pin = fingerprint(dict(v=1, revision=revision, snapshot=snapshot, rows=self.rows))

    def current(self):
        return self.pin

    def search(self, query, offset, size):
        return deepcopy(scan(self.rows, query, offset, size))

    def detail(self, key):
        check(key in self.index, "Unknown catalogue ID.")
        return deepcopy(self.index[key])


def build(path, catalogue, incremental=False):
    """Update an engine-owned database in one transaction. Never adopt a foreign database."""
    with closing(sqlite3.connect(path, isolation_level=None)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        app = db.execute("PRAGMA application_id").fetchone()[0]
        if app == 0:
            check(not db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone(),
                  "Choose an empty database.")
            db.execute(f"PRAGMA application_id={APP}")
            db.execute("CREATE TABLE meta(revision TEXT, pin TEXT)")
            db.execute("CREATE TABLE docs(rid INTEGER PRIMARY KEY, id TEXT UNIQUE, data BLOB, hash TEXT)")
            db.execute("CREATE TABLE listing(rid INTEGER PRIMARY KEY, pos INTEGER, body TEXT)")
            db.execute("""CREATE VIRTUAL TABLE terms USING fts5(body, tokenize='trigram case_sensitive 1')""")
        check(app in (0, APP), "Wrong catalogue format.")
        old = {}
        if incremental:
            old = {key: (rid, h) for key, rid, h in db.execute("SELECT id,rowid,hash FROM docs")}
        else:
            db.execute("DELETE FROM terms")
            db.execute("DELETE FROM docs")
            db.execute("DELETE FROM listing")
        written = 0
        for pos, row in enumerate(catalogue.rows):
            key = row["id"]
            stamp = fingerprint([pos, row])
            existing = old.pop(key, None)
            if existing and existing[1] == stamp:
                continue
            if existing:
                db.execute("DELETE FROM terms WHERE rowid=?", (existing[0],))
                db.execute("DELETE FROM docs WHERE rowid=?", (existing[0],))
                db.execute("DELETE FROM listing WHERE rid=?", (existing[0],))
            cur = db.execute("INSERT INTO docs(id,data,hash) VALUES(?,?,?)", (key, canonical(row), stamp))
            db.execute("INSERT INTO listing VALUES(?,?,?)", (cur.lastrowid, pos, row["text"]))
            db.execute("INSERT INTO terms(rowid,body) VALUES(?,?)", (cur.lastrowid, row["text"]))
            written += 1
        for rid, _ in old.values():
            db.execute("DELETE FROM terms WHERE rowid=?", (rid,))
            db.execute("DELETE FROM docs WHERE rowid=?", (rid,))
            db.execute("DELETE FROM listing WHERE rid=?", (rid,))
        db.execute("DELETE FROM meta")
        db.execute("INSERT INTO meta VALUES (?,?)", (catalogue.revision, catalogue.pin))
        return dict(written=written, removed=len(old), count=len(catalogue.rows),
                    revision=catalogue.revision, pin=catalogue.pin, incremental=incremental)


class SQLite:
    name = "sqlite"
    detail_available = True

    def __init__(self, path):
        self.uri = Path(path).resolve().as_uri() + "?mode=ro"
        with closing(self.connect()) as db:
            check(db.execute("PRAGMA application_id").fetchone()[0] == APP, "Wrong catalogue format.")
            self.revision, self.pin = db.execute("SELECT revision,pin FROM meta").fetchone()

    def connect(self):
        db = sqlite3.connect(self.uri, uri=True)
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA mmap_size=67108864")
        return db

    def current(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT pin FROM meta").fetchone()[0]

    def _begin(self, db):
        db.execute("BEGIN")
        check(db.execute("SELECT pin FROM meta").fetchone() == (self.pin,), "Stale catalogue. Reopen it.")

    @staticmethod
    def where(query):
        if len(query) < 3:
            return "FROM listing WHERE instr(body,?) > 0", (query,)
        return ('FROM terms JOIN listing ON listing.rid=terms.rowid WHERE terms MATCH ?',
                ('"' + query.replace('"', '""') + '"',))

    @staticmethod
    def page_sql(sql):
        return ("SELECT docs.data FROM (SELECT rid,pos " + sql +
                " ORDER BY pos LIMIT ? OFFSET ?) AS hits JOIN docs USING(rid) ORDER BY hits.pos")

    def search(self, query, offset, size):
        if not query:
            return dict(rows=[], total=0, more=False)
        sql, params = self.where(query)
        with closing(self.connect()) as db:
            self._begin(db)
            total = db.execute("SELECT count(*) " + sql, params).fetchone()[0]
            rows = db.execute(self.page_sql(sql), params + (size, offset))
            return dict(rows=[parse(r[0]) for r in rows], total=total, more=offset + size < total)

    def detail(self, key):
        with closing(self.connect()) as db:
            self._begin(db)
            row = db.execute("SELECT data FROM docs WHERE id=?", (key,)).fetchone()
            check(row, "Unknown catalogue ID.")
            return parse(row[0])


def scan(rows, query, offset=0, size=5):
    """Literal substring search in file order. Empty queries return no rows."""
    matches = [row for row in rows if query and query in row["text"]]
    return {"rows": matches[offset:offset + size], "total": len(matches),
            "more": offset + size < len(matches)}
