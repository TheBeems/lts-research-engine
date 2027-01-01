"""Rebuildable local index. Archived text is untrusted and never executed."""
from contextlib import closing
import json
import re
import sqlite3
import unicodedata

from lts_research.memory import shared
from lts_research.memory.archive_remote import HISTORY, MAIN, blob_id
from lts_research.config import check, parse
from lts_research.ledger import canonical, digest

SCHEMA = 6

SUPPORT = re.compile(r"(?:updates/[0-9a-f]{64}\.json|supplements/[a-zA-Z0-9_-]+/[A-Za-z0-9_.-]+\.(?:md|mjs|js|py|lean|json))")
PR = re.compile(r"(?:/pull/|\bPR\s*#?|^#?)([1-9]\d*)\b", re.I)


def normal(value):
    value = value.translate(str.maketrans({"∑": " mathsum ", "ℕ": " mathnat ", "≤": " mathle "}))
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", value))


def aliases(target):
    stem = shared.problem(target)
    keys = [target, stem]
    if not target.startswith(("catalogue/", "extra/")):
        keys.append(target.removesuffix(".lean").split("/")[-1])
    if stem.lower().startswith("oeis-a"):
        keys.append(stem[5:])
    if stem.lower().startswith("erdos"):
        keys.append(re.sub(r"^erdos[-_]?(\d+).*", r"erdos \1", stem.lower()))
    return {normal(s) for s in keys} - {""}


def sync_files(db, source, tree):
    db.execute("CREATE TABLE IF NOT EXISTS supplements(path TEXT PRIMARY KEY, sha TEXT, data BLOB)")
    prev = dict(db.execute("SELECT path,sha FROM supplements"))
    for path, sha in tree.items():
        if not SUPPORT.fullmatch(path) or prev.get(path) == sha:
            continue
        raw = source.blob(sha)
        check(blob_id(raw) == sha, "Changed Vault attachment.")
        raw.decode()
        if path.startswith("updates/"):
            check(digest(raw) == path[8:-5], "Invalid event identity.")
            validate_event(parse(raw))
        db.execute("INSERT OR REPLACE INTO supplements VALUES(?,?,?)", (path, sha, raw))
    db.executemany("DELETE FROM supplements WHERE path=?", [(p,) for p in prev.keys()-tree.keys()])


def validate_event(row):
    from lts_research.memory.archive_remote import LEAN, oid
    from datetime import datetime
    check(type(row["pr"]) is int and row["pr"] > 0 and LEAN.fullmatch(row["path"])
          and re.fullmatch("[0-9a-f]{64}", row["sha256"]) and oid(row["head"])
          and row["github"] in ("open", "closed", "merged")
          and (row["github"] != "merged" or oid(row["merge"]))
          and isinstance(row["observed"], dict)
          and re.fullmatch(r"rounds/[a-zA-Z0-9_-]+/research\.json", row["source"])
          and datetime.fromisoformat(row["at"]).tzinfo is not None, "Invalid private outcome.")
    return row


def order_row(rid, card):
    return (rid, card["target"], normal(card["target"]), shared.identity(card["target"])[0],
            int(card["kind"] == "attempt"), card.get("date") or "", card.get("pr"))


def current(db):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='dossier_schema'").fetchone()
                and db.execute("SELECT 1 FROM dossier_schema WHERE version=?", (SCHEMA,)).fetchone())


def build(db):
    """Use only verified cached snapshots, including after an offline schema upgrade."""
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS dossiers USING fts5("
               "body, aliases, card UNINDEXED, tokenize='unicode61 remove_diacritics 2')")
    from lts_research.memory import knowledge, backfill
    db.execute("CREATE TABLE IF NOT EXISTS search_order(rid INTEGER PRIMARY KEY, target TEXT, "
               "term TEXT, family TEXT, attempt INTEGER, date TEXT, pr INTEGER)")
    db.execute("CREATE INDEX IF NOT EXISTS exact_order ON search_order(target,attempt DESC,date DESC)")
    existing = {}
    for rid, body, names, raw in db.execute("SELECT rowid,body,aliases,card FROM dossiers"):
        existing[knowledge.key(json.loads(raw))] = (rid, body, names, raw)
    enriched = db.execute("SELECT 1 FROM sqlite_master WHERE name='generations'").fetchone()
    if enriched:
        hashes = backfill.inventory(db)
        pending = {i for i, in db.execute("SELECT id FROM facts")}
    db.execute("CREATE TABLE IF NOT EXISTS dossier_schema(version INTEGER PRIMARY KEY)")
    if not current(db):
        db.execute("DELETE FROM search_order WHERE rid NOT IN (SELECT rowid FROM dossiers)")
        db.execute("DELETE FROM dossier_schema")
        db.execute("INSERT INTO dossier_schema VALUES(?)", (SCHEMA,))
    records, notes, events, sources, parents, files = {}, {}, {}, {}, {}, {}
    for path, sha, data in db.execute("SELECT path,sha,data FROM records"):
        check(blob_id(data) == sha, "Corrupt Vault record.")
        records[path] = parse(data)
    for path, sha, data in db.execute("SELECT path,sha,data FROM research"):
        check(blob_id(data) == sha, "Corrupt Vault note.")
        notes[path] = parse(data)
    for path, sha, raw in db.execute("SELECT path,sha,data FROM supplements ORDER BY path"):
        check(blob_id(raw) == sha, "Corrupt Vault attachment.")
        if path.startswith("updates/"):
            row = validate_event(parse(raw))
            if row["pr"] not in events or row["at"] > events[row["pr"]]["at"]:
                events[row["pr"]] = row
        else:
            files[path] = raw.decode()
    for path, row in records.items():
        if shared.ENTRY.fullmatch(path):
            sources[row["path"]] = (path, row)
        for number, item in enumerate(row.get("selection", []), 1):
            if item.get("record"):
                parents[item["record"]] = (path, number, item)

    def add(card, extra="", keys=()):
        names = aliases(card["target"]) | set(keys)
        if card.get("pr"):
            names.add(str(card["pr"]))
        row = (normal(json.dumps(card, ensure_ascii=False)+" "+extra),
               " ".join(sorted(names)), canonical(dict(card, keys=sorted(names))).decode())
        identity = knowledge.key(card)
        previous = existing.pop(identity, None)
        if not previous or previous[1:] != row:
            if previous:
                db.execute("DELETE FROM search_order WHERE rid=?", (previous[0],))
                db.execute("DELETE FROM dossiers WHERE rowid=?", (previous[0],))
            rid = db.execute("INSERT INTO dossiers VALUES(?,?,?)", row).lastrowid
        else:
            rid = previous[0]
        if not previous or previous[1:] != row or not db.execute(
                "SELECT 1 FROM search_order WHERE rid=?", (rid,)).fetchone():
            db.execute("INSERT OR REPLACE INTO search_order VALUES(?,?,?,?,?,?,?)",
                       order_row(rid, card))
        if enriched:
            pending.discard(identity)
            knowledge.write(db, card, backfill.inputs(card, hashes))

    if db.execute("SELECT 1 FROM sqlite_master WHERE name='pending_dot'").fetchone():
        for raw, in db.execute("SELECT card FROM pending_dot WHERE card IS NOT NULL"):
            add(parse(raw))
    from lts_research.research.research_notes import index_keys
    index_keys(db, notes)
    linked = set()
    for path, row in records.items():
        if shared.ENTRY.fullmatch(path):
            add(dict(kind="contribution", target=row["path"], status=row["status"],
                     file="contributions/"+row["path"], sha256=row["sha256"], source=path,
                     branch=MAIN, pr=row.get("submission", {}).get("pr"),
                     review=row.get("review"), verification=row.get("verification")))
            continue
        for n, item in enumerate(row.get("selection", []), 1):
            if item["stage"] == "skip":
                add(dict(kind="skip", target=item["target"], route=item["route"], reason=item["reason"],
                         source=path, branch=HISTORY, number=n, date=row["ended"]))
        if row.get("selection"):
            continue
        note = notes.get(path, {})
        card = dict(kind="attempt", target=row["target"], date=row.get("ended"), branch=HISTORY,
                    source=path, topic=note.get("topic", ""), stage=note.get("stage", row.get("verification")),
                    **(note.get("summary") or {k: row[k] for k in shared.HINTS if row.get(k)}))
        if row.get("revision"):
            card["revision"] = row["revision"]
        if note:
            card["note"] = path.replace("record.json", "results.md")
        if row.get("origin") == "dot-checkpoint-v1":
            card.update(origin=row["origin"], checkpoint=row["checkpoint"], verification="unconfirmed")
        elif row.get("origin") == "dot-observer-v1":
            card.update(origin=row["origin"], verification="unconfirmed")
        keys = {normal(m) for m in re.findall(r"\b[A-Z]\d{2,}\b", card["topic"]+" "+card.get("finding", ""))}
        if row["id"] in parents:
            parent, number, item = parents[row["id"]]
            card.update(parent=parent, number=number)
            match = PR.search(item.get("receipt", ""))
            if match:
                pr = int(match[1])
                card.update(pr=pr, snapshot=records[parent].get("outcomes", {}).get(str(number), {}).get("verdict"))
                event = events.get(pr)
                if event and event.get("source") == path.replace("record.json", "research.json"):
                    linked.add(pr)
                    keys.update(aliases(event["path"]))
                    card["latest"] = event
                    evidence, meta = sources.get(event["path"], (None, {}))
                    if meta.get("sha256") == event["sha256"]:
                        card["file"] = "contributions/"+event["path"]
                        card["review"] = dict(evidence=evidence, decision=meta.get("review"),
                                              scope=meta.get("scope", "")[:300],
                                              verification=meta.get("verification", "")[:200])
                    candidate = note.get("work", {}).get("candidate")
                    card["candidateSha256"] = digest(candidate.encode()) if candidate else None
                    card["sameBytes"] = card["candidateSha256"] == event["sha256"] if candidate else None
        extra = json.dumps(note.get("work", {}), ensure_ascii=False)
        refs = [p for p in files if p.startswith("supplements/"+row["id"]+"/")]
        if refs:
            card["supplements"] = refs
            extra += " " + " ".join(files[p] for p in refs)
        add(card, extra, keys)
    for pr, event in events.items():
        if pr not in linked:
            add(dict(kind="outcome", target=event["path"], pr=pr, latest=event, branch=HISTORY,
                     source=event["source"]))
    for path, text in files.items():
        owner = "rounds/"+path.split("/")[1]+"/record.json"
        if records.get(owner, {}).get("selection"):
            # Mixed-round studies are discoverable by file, never attributed to a selected problem.
            add(dict(kind="round_attachment", target=path.split("/")[-1], source=path,
                     parent=owner, branch=HISTORY))
        elif owner not in records:
            add(dict(kind="supplement", target=path.split("/")[-1], source=path, branch=HISTORY), text)


    db.executemany("DELETE FROM dossiers WHERE rowid=?", [(r[0],) for r in existing.values()])
    db.executemany("DELETE FROM search_order WHERE rid=?", [(r[0],) for r in existing.values()])
    if enriched:
        for table in ("relations", "facts"):
            db.executemany(f"DELETE FROM {table} WHERE id=?", [(i,) for i in pending])
        db.execute("INSERT OR REPLACE INTO generations VALUES(?,?)",
                   (knowledge.VERSION, backfill.snapshot(db)))


def find(root, access, query, *, expand=False):
    if access.get("storage") not in ("vault", "vault-read"):
        return {}
    cfg = shared.config(root)
    if not cfg:
        return {}
    try:
        with closing(shared.cache(root, cfg)) as db:
            db.execute("BEGIN")
            return lookup(db, query, expand=expand)
    except sqlite3.Error:
        return dict(status="unavailable", warning="Synchronize the private archive.", matches=[])


def lookup(db, query, *, expand=False):
    check(0 < len(query) <= 512 and query.isprintable(), "Expected a short local query.")
    match = PR.fullmatch(query.strip()) or re.search(r"/pull/(\d+)\b", query)
    term = match[1] if match else normal(query)
    if not term:
        return dict(matches=[], more=False)
    refs = dict(db.execute("SELECT branch,sha FROM refs"))
    phrase = '"'+term+'"'
    if term in ("prime power", "prime powers"):
        phrase = '"prime power" OR "prime powers"'
    if not expand and not term.isdigit() and db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='search_order'").fetchone():
        hits = db.execute("SELECT card FROM search_order JOIN dossiers ON dossiers.rowid=rid "
                          "WHERE target=? ORDER BY attempt DESC,date DESC,rid LIMIT 3", (query,)).fetchall()
        if len(hits) == 3:
            total = db.execute("SELECT count(*) FROM dossiers WHERE dossiers MATCH ?", (phrase,)).fetchone()[0]
            matches = [json.loads(row[0]) for row in hits]
            for item in matches:
                item["match"] = "identifier" if term in item.pop("keys") else "text"
            return dict(status="cached", freshness="unknown", refs=refs, verified=False,
                        total=total, matches=matches, more=total>3)
    found = []
    for (raw,) in db.execute("SELECT card FROM dossiers WHERE dossiers MATCH ? ORDER BY rank", (phrase,)):
        card = json.loads(raw)
        keys = card.pop("keys")
        if term.isdigit() and str(card.get("pr")) != term:
            continue
        exact = term in keys
        card["match"] = "identifier" if exact else "text"
        found.append(card)
    found.sort(key=lambda c: (c["target"] == query, normal(c["target"]) == term, c["match"] == "identifier",
                              c["kind"] == "attempt", c.get("date") or ""), reverse=True)
    if found and found[0]["match"] == "text":
        seen, first, rest = set(), [], []
        for c in found:
            family = shared.identity(c["target"])[0]
            (rest if family in seen else first).append(c)
            seen.add(family)
        found = first + rest
    return dict(status="cached", freshness="unknown", refs=refs, verified=False, total=len(found),
                matches=found if expand else found[:3], more=not expand and len(found) > 3)
