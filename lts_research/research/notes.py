"""Optional, target-scoped excerpts from a fixed private archive snapshot."""
from contextlib import closing
import re
import sqlite3

from lts_research.memory.archive_remote import HISTORY, blob_id
from lts_research.config import ConfigError, check
from lts_research.memory.shared import RECORD, cache, problem

# One hop only. Never resolve a URL, a filesystem path or an arbitrary Markdown link.
LINK = re.compile(r"\]\((?:(?:\.\./([A-Za-z0-9_-]+)/))?(H[1-9][0-9]*\.md)\)")
MAX_FILES = 32
MAX_BYTES = 65536


def _head(db):
    value = db.execute("SELECT sha FROM refs WHERE branch=?", (HISTORY,)).fetchone()
    check(value, "Synchronize the private archive first.")
    return value[0]


def index(root, cfg, target, source):
    key = problem(target)
    with closing(cache(root, cfg, True)) as db, db:
        head = _head(db)
        check(source.head(HISTORY) == head, "Archive changed. Synchronize before indexing.")
        records = db.execute("SELECT r.path,r.sha,r.data FROM records r JOIN targets t USING(path) "
                             "WHERE t.root=? AND r.branch=? ORDER BY r.path LIMIT ?",
                             (key, HISTORY, MAX_FILES+1)).fetchall()
        check(0 < len(records) <= MAX_FILES, "Expected 1 to 32 synchronized checkpoints.")
        tree = source.tree(head)
        docs = {}

        def add(path, raw=None):
            if path in docs or path not in tree:
                return
            check(len(docs) < MAX_FILES, "Too many notes for one target.")
            sha = tree[path]
            if raw is None:
                raw = source.blob(sha, limit=MAX_BYTES)
            check(len(raw) <= MAX_BYTES and blob_id(raw) == sha, "Invalid archive note.")
            text = raw.decode("utf-8")
            check("\0" not in text, "Invalid archive text.")
            docs[path] = (key, head, path, sha, text)

        for path, sha, data in records:
            check(RECORD.fullmatch(path) and tree.get(path) == sha, "Stale checkpoint.")
            add(path, data)
            folder = path.rsplit("/", 1)[0]
            for filename in ("report.md", "results.md"):
                note = folder + "/" + filename
                add(note)
                if note in docs:
                    for other, file in LINK.findall(docs[note][-1]):
                        add((f"rounds/{other}" if other else folder) + "/" + file)

        check(source.head(HISTORY) == head, "Archive changed during indexing.")
        db.execute("BEGIN IMMEDIATE")
        check(_head(db) == head, "Concurrent archive refresh.")
        try:
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS notes USING fts5("
                       "root UNINDEXED, head UNINDEXED, path UNINDEXED, sha UNINDEXED, "
                       "body, tokenize='porter unicode61')")
        except sqlite3.OperationalError as exc:
            raise ConfigError("Cannot create the optional SQLite FTS5 index.") from exc
        db.execute("DELETE FROM notes WHERE root=?", (key,))
        db.executemany("INSERT INTO notes VALUES(?,?,?,?,?)", docs.values())
    return dict(root=key, head=head, files=len(docs), verified=False)


def search(root, cfg, target, query):
    check(0 < len(query) <= 120 and query.isprintable() and re.search(r"[^\W_]", query),
          "Supply a short literal phrase.")
    key = problem(target)
    with closing(cache(root, cfg)) as db:
        db.execute("BEGIN")
        head = _head(db)
        check(db.execute("SELECT 1 FROM sqlite_master WHERE name='notes'").fetchone()
              and db.execute("SELECT 1 FROM notes WHERE root=? AND head=?", (key, head)).fetchone(),
              "Run archive index-notes for this target at the current snapshot.")
        phrase = '"' + query.replace('"', '""') + '"'
        hit = db.execute("SELECT path,sha,body,snippet(notes,4,'[',']','...',18) FROM notes "
                         "WHERE root=? AND head=? AND notes MATCH ? ORDER BY rank,path LIMIT 1",
                         (key, head, phrase)).fetchone()
    matches = []
    if hit:
        path, sha, body, snippet = hit
        check(blob_id(body.encode()) == sha, "Corrupt note. Rebuild the index.")
        matches.append(dict(path=path, blob=sha, excerpt=" ".join(snippet.split())[:320],
                            status="revalidate"))
    return dict(root=key, head=head, matches=matches, verified=False)
