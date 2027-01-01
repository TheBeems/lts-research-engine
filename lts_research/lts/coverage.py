"""Offline by default. No cache creation or implicit refresh."""
from contextlib import closing
from datetime import datetime, timezone
from lts_research.memory import shared
from lts_research.memory.archive_remote import MAIN, HISTORY


def status(root, cfg, remote=None):
    try:
        with closing(shared.cache(root, cfg)) as db:
            db.execute("BEGIN")
            refs = dict(db.execute("SELECT branch,sha FROM refs"))
            known = dict(db.execute("SELECT path,sha FROM records"))
            notes = {p.replace("record.json", "research.json"): sha for p, sha in
                     db.execute("SELECT path,sha FROM research")}
            known.update(notes)
            known.update(dict(db.execute("SELECT path,sha FROM supplements")))
            result = dict(refs=refs, freshness="unknown", indexed=len(known), notes=len(notes),
                          navigation="unknown", enrichment="absent", verified=False)
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='generations'").fetchone():
                from lts_research.memory.knowledge import VERSION
                from lts_research.memory.backfill import snapshot
                current = db.execute("SELECT refs FROM generations WHERE version=?", (VERSION,)).fetchone()
                result["enrichment"] = "current" if current == (snapshot(db),) else "stale"
    except shared.SAFE:
        return dict(freshness="unavailable", verified=False)
    if remote is None:
        return result
    result.update(checked=datetime.now(timezone.utc).isoformat(), branches={})
    for branch in (MAIN, HISTORY):
        try:
            head = remote.head(branch)
            tree = remote.tree(head)
            wanted = {p for p in tree if shared.ENTRY.fullmatch(p) or shared.RECORD.fullmatch(p)
                      or p.endswith("/research.json") and p.startswith("rounds/")
                      or p.startswith(("updates/", "supplements/"))}
            missing = sorted(p for p in wanted if known.get(p) != tree[p])
            orphan = sorted(p for p in tree if p.startswith("contributions/") and p.endswith(".lean")
                            and "evidence/"+p[14:-5]+"/archive.json" not in tree)
            result["branches"][branch] = dict(head=head, missing=missing, unregistered=orphan,
                state="current" if head == refs.get(branch) and not missing else "stale")
        except shared.SAFE:
            result["branches"][branch] = dict(state="unavailable")
    states = {b["state"] for b in result["branches"].values()}
    result["freshness"] = states.pop() if len(states) == 1 else "partial"
    return result
