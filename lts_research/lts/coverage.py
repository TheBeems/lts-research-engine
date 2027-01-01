"""Offline by default. No cache creation or implicit refresh."""
from contextlib import closing
from datetime import datetime, timezone
from lts_research.memory import shared
from lts_research.memory.archive_remote import MAIN


def status(root, cfg, remote=None):
    try:
        with closing(shared.cache(root, cfg)) as db:
            db.execute("BEGIN")
            refs = dict(db.execute("SELECT branch,sha FROM refs"))
            known = dict(db.execute("SELECT path,sha FROM objects"))
            from lts_research.memory.evidence import coverage
            notes = db.execute("SELECT count(*) FROM research").fetchone()[0]
            result = dict(refs=refs, freshness="unknown", indexed=len(known), notes=notes,
                          evidence=coverage(db), navigation="unknown", enrichment="absent", verified=False)
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='generations'").fetchone():
                from lts_research.memory.knowledge import VERSION
                from lts_research.memory.backfill import snapshot
                current = db.execute("SELECT refs FROM generations WHERE version=?", (VERSION,)).fetchone()
                result["enrichment"] = "current" if current == (snapshot(db),) else "stale"
    except shared.SAFE:
        return dict(freshness="unavailable", verified=False)
    if remote is None:
        return result
    result.update(checked=datetime.now(timezone.utc).isoformat())
    try:
        result["freshness"] = "current" if refs == {MAIN:remote.head(MAIN)} else "stale"
    except shared.SAFE:
        result["freshness"] = "unavailable"
    return result
