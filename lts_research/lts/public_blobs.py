"""Bounded immutable public Git blob CAS for authenticated connector trees."""
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
import stat

from lts_research.config import ConfigError, check
from lts_research.lts.screen import sha
from lts_research.lts.source_reconstruction import git_hash

MAX_ENTRY = 16 * 1024 * 1024
MAX_BYTES = 64 * 1024 * 1024
MAX_ENTRIES = 256
MAX_DB = 96 * 1024 * 1024
APP = 0x4C545342
SCHEMA = "CREATE TABLE blobs (oid TEXT PRIMARY KEY, body BLOB NOT NULL)"


class PublicBlobs:
    def __init__(self, path):
        self.path = Path(path).absolute()

    @contextmanager
    def _db(self, create=False):
        path = self.path
        check(path.resolve() == path and path.parent.is_dir(), "Invalid public blob cache location.")
        fresh = False
        if path.exists():
            check(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
                  and path.stat().st_size <= MAX_DB, "Invalid public blob cache.")
        elif not create:
            yield None
            return
        else:
            # Only the creating writer can initialize the schema. A racing
            # initializer may stop; no process replaces another's database.
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
                fresh = True
            except FileExistsError:
                raise ConfigError("Public blob cache appeared concurrently.") from None
        for suffix in ("-journal", "-wal", "-shm"):
            side = Path(str(path) + suffix)
            try:
                info = side.lstat()
            except FileNotFoundError:
                continue
            check(suffix == "-journal" and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                  and info.st_size <= 2 * MAX_DB, "Invalid public blob cache sidecar.")
        with closing(sqlite3.connect(path, timeout=5)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            check(db.execute("PRAGMA journal_mode").fetchone() == ("delete",),
                  "Unexpected public blob cache journal mode.")
            db.execute("BEGIN IMMEDIATE")
            if fresh:
                db.execute(f"PRAGMA application_id={APP}")
                db.execute("PRAGMA user_version=1")
                db.execute(SCHEMA)
            check(db.execute("PRAGMA application_id").fetchone() == (APP,)
                  and db.execute("PRAGMA user_version").fetchone() == (1,)
                  and db.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name").fetchall()
                  == [("table", "blobs", SCHEMA), ("index", "sqlite_autoindex_blobs_1", None)], "Unrecognized public blob cache.")
            page = db.execute("PRAGMA page_size").fetchone()[0]
            check(db.execute("PRAGMA page_count").fetchone()[0] * page <= MAX_DB,
                  "Public blob cache storage budget exceeded.")
            db.execute(f"PRAGMA max_page_count={MAX_DB // page}")
            self._usage(db)
            yield db

    @staticmethod
    def _usage(db):
        count, size, valid = db.execute(
            "SELECT count(*), coalesce(sum(length(body)),0), "
            "coalesce(min(typeof(oid)='text' AND length(oid)=40 AND "
            "typeof(body)='blob' AND length(body)<=?),1) FROM blobs",
            (MAX_ENTRY,)).fetchone()
        check(valid and count <= MAX_ENTRIES and size <= MAX_BYTES,
              "Invalid public blob cache bounds.")
        return count, size

    @staticmethod
    def _read(db, expected):
        row = db.execute("SELECT body FROM blobs WHERE oid=?", (expected,)).fetchone()
        if row is None:
            return None
        body, = row
        check(isinstance(body, bytes) and len(body) <= MAX_ENTRY
              and git_hash(b"blob", body) == expected, "Cached public source blob bytes differ.")
        return body

    def read(self, expected):
        expected = sha(expected)
        with self._db() as db:
            return None if db is None else self._read(db, expected)

    def remember(self, expected, body):
        expected = sha(expected)
        check(isinstance(body, bytes) and git_hash(b"blob", body) == expected,
              "Pinned source blob bytes differ.")
        # Only source text, not arbitrary binary objects.
        body.decode("utf-8")
        if len(body) > min(MAX_ENTRY, MAX_BYTES):
            return  # A valid but oversized source remains uncached.
        with self._db(create=True) as db:
            existing = self._read(db, expected)
            if existing is not None:
                check(existing == body, "Conflicting immutable public source bytes.")
                return
            count, size = self._usage(db)
            # FIFO retention by insertion rowid. Eviction and insertion are
            # atomic under the same write lock; a failed write rolls back.
            while count >= MAX_ENTRIES or size + len(body) > MAX_BYTES:
                row = db.execute("SELECT rowid,oid,length(body) FROM blobs ORDER BY rowid LIMIT 1").fetchone()
                check(row is not None and self._read(db, sha(row[1])) is not None,
                      "Public blob cache retention failed.")
                db.execute("DELETE FROM blobs WHERE rowid=?", (row[0],))
                count -= 1
                size -= row[2]
            db.execute("INSERT INTO blobs VALUES (?,?)", (expected, body))
            self._usage(db)
            check(self._read(db, expected) == body, "Public blob cache readback failure.")
