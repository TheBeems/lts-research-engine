"""Inventory retired attempt journals on closed copies. Never issue or replay a request."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3

from lts_research.config import check, fields, parse
from lts_research.ledger import digest

MAX_DB = 2 * 1024 * 1024
MAX_EVENT = 32 * 1024
MAX_EVENTS = 64
ZERO = "0" * 64
SCHEMA = {
    "head": "CREATE TABLE head (singleton INTEGER PRIMARY KEY CHECK(singleton=1), attempt_id TEXT NOT NULL, revision INTEGER NOT NULL, event_hash TEXT NOT NULL, state_hash TEXT NOT NULL)",
    "events": "CREATE TABLE events (revision INTEGER PRIMARY KEY, attempt_id TEXT NOT NULL, previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL, body BLOB NOT NULL)",
}


def inspect(path):
    path = Path(path).absolute()
    info = path.lstat()
    check(path.is_file() and not path.is_symlink() and info.st_nlink == 1 and info.st_size <= MAX_DB,
          "Expected a bounded standalone copy.")
    for suffix in ("-journal", "-wal", "-shm"):
        side = Path(str(path)+suffix)
        check(not side.exists() and not side.is_symlink(), "Supply a closed SQLite backup.")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        schema = dict(db.execute("SELECT name,sql FROM sqlite_schema WHERE type='table'"))
        check(schema == SCHEMA, "Unexpected receipt schema.")
        heads = db.execute("SELECT * FROM head").fetchall()
        check(len(heads) == 1 and heads[0][0] == 1, "Missing or mixed journal head.")
        _, attempt, revision, final, state = heads[0]
        check(re.fullmatch("[a-z0-9-]{1,100}", attempt) and 1 <= revision <= MAX_EVENTS, "Invalid head.")
        rows = db.execute("SELECT * FROM events ORDER BY revision LIMIT ?", (MAX_EVENTS+1,)).fetchall()
    check(len(rows) == revision, "Incomplete event chain.")
    previous = ZERO
    for index, (number, identity, prev, checksum, raw) in enumerate(rows, 1):
        check(number == index and identity == attempt and prev == previous and isinstance(raw, bytes)
              and len(raw) <= MAX_EVENT and digest(raw) == checksum, "Damaged or mixed receipt.")
        event = parse(raw)
        fields(event, ("attemptId", "revision", "previous", "operation", "arguments", "stateHash", "payloadHash"))
        check((event["attemptId"], event["revision"], event["previous"]) == (attempt, index, previous)
              and type(event["revision"]) is int, "Receipt identity changed.")
        previous = checksum
    check(previous == final and event["stateHash"] == state, "Head differs from final receipt.")
    return dict(attempt=attempt, revision=revision, receipt=final, stateHash=state,
                authority=False, verifiedExternally=False, nextAction="reconcile-with-original-source")
