"""Rebuildable local index. Archived text is untrusted and never executed."""
from contextlib import closing
import json
import re
import sqlite3
import unicodedata

from lts_research.memory import shared, problems
from lts_research.memory.archive_remote import MAIN, blob_id
from lts_research.config import check, parse
from lts_research.ledger import canonical, digest

SCHEMA = 15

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


def validate_event(row):
    from lts_research.memory.archive_remote import LEAN, oid
    from datetime import datetime
    check(type(row["pr"]) is int and row["pr"] > 0 and LEAN.fullmatch(row["path"])
          and re.fullmatch("[0-9a-f]{64}", row["sha256"]) and oid(row["head"])
          and row["github"] in ("open", "closed", "merged")
          and (row["github"] != "merged" or oid(row["merge"]))
          and isinstance(row["observed"], dict)
          and problems.NOTE.fullmatch(row["source"])
          and datetime.fromisoformat(row["at"]).tzinfo is not None, "Invalid private outcome.")
    return row


def identity_term(target):
    family, path = shared.identity(target)
    return json.dumps([family, path])


def order_row(rid, card):
    return (rid, card["target"], identity_term(card["target"]), shared.identity(card["target"])[0],
            int(card["kind"] == "attempt"), card.get("date") or "", card.get("pr"))


def current(db):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='dossier_schema'").fetchone()
                and db.execute("SELECT 1 FROM dossier_schema WHERE version=?", (SCHEMA,)).fetchone())


def build(db, families=None):
    """Use only verified cached snapshots, including after an offline schema upgrade."""
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS dossiers USING fts5("
               "body, aliases, card UNINDEXED, tokenize='unicode61 remove_diacritics 2')")
    from lts_research.memory import knowledge, backfill
    db.execute("CREATE TABLE IF NOT EXISTS search_order(rid INTEGER PRIMARY KEY, target TEXT, "
               "term TEXT, family TEXT, attempt INTEGER, date TEXT, pr INTEGER)")
    db.execute("CREATE INDEX IF NOT EXISTS exact_order ON search_order(target,attempt DESC,date DESC)")
    db.execute("CREATE INDEX IF NOT EXISTS by_identity ON search_order(term,target)")
    db.execute("CREATE INDEX IF NOT EXISTS by_family ON search_order(family)")
    db.execute("CREATE TABLE IF NOT EXISTS titles(term TEXT, family TEXT, title TEXT)")
    db.execute("DELETE FROM titles")
    db.execute("CREATE TABLE IF NOT EXISTS dossier_members(family TEXT PRIMARY KEY, parent TEXT)")
    db.execute("DELETE FROM dossier_members")
    folders = problems.layout(p for p, in db.execute("SELECT path FROM objects WHERE path LIKE '%/problem.json'"))
    for path,raw in db.execute("SELECT path,data FROM objects WHERE path LIKE '%/problem.json' "
                               "OR path LIKE '%/dossier.json' ORDER BY path"):
        meta = parse(raw)
        parent = problems.umbrella(path).split("/")[-1]
        family = parent if problems.HEADER_PATH.fullmatch(path) else shared.problem(meta["id"])
        if "/members/" in path:
            db.execute("INSERT INTO dossier_members VALUES(?,?)", (family, parent))
        if meta.get("title"):
            db.execute("INSERT INTO titles VALUES(?,?,?)",
                       (normal(meta["title"]), family, meta["title"]))
    existing = {}
    for rid, body, names, raw in db.execute("SELECT rowid,body,aliases,card FROM dossiers"):
        cached = json.loads(raw)
        if families is None or shared.problem(cached["target"]) in families:
            existing[knowledge.key(cached)] = (rid, body, names, raw)
    enriched = db.execute("SELECT 1 FROM sqlite_master WHERE name='generations'").fetchone()
    if enriched:
        hashes = backfill.inventory(db)
        pending = {i for i,r in db.execute("SELECT id,root FROM facts") if families is None or r in families}
    db.execute("CREATE TABLE IF NOT EXISTS dossier_schema(version INTEGER PRIMARY KEY)")
    if not current(db):
        db.execute("DELETE FROM search_order")
        db.execute("DELETE FROM dossier_schema")
        db.execute("INSERT INTO dossier_schema VALUES(?)", (SCHEMA,))
    records, notes, events, sources, parents, files = {}, {}, {}, {}, {}, {}
    for path, sha, data in db.execute("SELECT path,sha,data FROM records"):
        check(blob_id(data) == sha, "Corrupt Vault record.")
        records[path] = parse(data)
    for path, sha, data in db.execute("SELECT path,sha,data FROM research"):
        check(blob_id(data) == sha, "Corrupt Vault note.")
        notes[path] = parse(data)
    from .vault_events import events as latest
    events = latest(db)
    event_sources = {pr: problems.resolve(e["source"], folders) for pr,e in events.items()}
    for path, row in records.items():
        if shared.ENTRY.fullmatch(path):
            sources[row["path"]] = (path, row)
        for number, item in enumerate(row.get("selection", []), 1):
            if item.get("record"):
                parents[item["record"]] = (path, number, item)

    def add(card, extra="", keys=()):
        if families is not None and shared.problem(card["target"]) not in families:
            return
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

    from lts_research.research.research_notes import index_keys
    index_keys(db, notes)
    linked = set()
    for path, row in records.items():
        if families is not None and not problems.SESSION.fullmatch(path) and shared.problem(
                row.get("target") or row.get("path")) not in families:
            continue
        if shared.ENTRY.fullmatch(path):
            add(dict(kind="contribution", target=row["path"], status=row["status"],
                     file=problems.contribution(row["path"],row["sha256"],problems.location(path))[0], sha256=row["sha256"], source=path,
                     branch=MAIN, pr=row.get("submission", {}).get("pr"),
                     revision=row.get("revision"), review=row.get("review"), verification=row.get("verification"),
                     official=row.get("official"), publicPR=row.get("publicPR"), scopeText=row.get("scope")))
            continue
        for n, item in enumerate(row.get("selection", []), 1):
            if item["stage"] == "skip":
                add(dict(kind="skip", target=item["target"], route=item["route"], reason=item["reason"],
                         source=path, branch=MAIN, number=n, date=row["ended"]))
        if problems.SESSION.fullmatch(path) and (row.get("selection") or "," not in row["target"]):
            continue
        note = notes.get(path, {})
        card = dict(kind="attempt", target=row["target"], date=row.get("ended"), branch=MAIN,
                    source=path, topic=note.get("topic", ""), stage=note.get("stage", row.get("verification")),
                    **(note.get("summary") or {k: row[k] for k in shared.HINTS if row.get(k)}))
        if not card.get("method"):
            card["method"] = card.get("approach") or row.get("method") or "unknown"
        if row.get("revision"):
            card["revision"] = row["revision"]
        if note:
            card["note"] = path
        for field in ("witnessContract", "counterexample"):
            if field in note or field in row:
                card[field] = note.get(field, row.get(field))
        if row.get("checkpoint"):
            card["artifact"] = problems.resolve(row["checkpoint"]["path"], folders)
        if row.get("origin") == "dot-checkpoint-v1":
            if "details" in row:
                from . import dot_vault
                from lts_research.config import fields
                fields(row["details"], (), dot_vault.DETAILS)
                dot_vault.summary(dict(claim=row["outcome"], blocker=row["failure"], next=row["next"],
                                       **row["details"]))
                card.update(row["details"])
            card.update(origin=row["origin"], checkpoint=dict(row["checkpoint"], path=card["artifact"]),
                        verification="unconfirmed")
            for field, key in (("outcome","finding"), ("failure","gap"), ("next","next")):
                if row.get(field) and row[field].startswith(card.get(key) or ""):
                    card[key] = row[field]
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
                if event and event_sources[pr] == path:
                    linked.add(pr)
                    keys.update(aliases(event["path"]))
                    card["latest"] = event
                    evidence, meta = sources.get(event["path"], (None, {}))
                    if meta.get("sha256") == event["sha256"]:
                        card["file"] = problems.contribution(event["path"],event["sha256"],problems.location(evidence))[0]
                        card["review"] = dict(evidence=evidence, decision=meta.get("review"),
                                              scope=meta.get("scope", "")[:300],
                                              verification=meta.get("verification", "")[:200])
                    candidate = note.get("work", {}).get("candidate")
                    card["candidateSha256"] = digest(candidate.encode()) if candidate else None
                    card["sameBytes"] = card["candidateSha256"] == event["sha256"] if candidate else None
        # Preserve standalone outcome cards and their review identities.
        if "latest" not in card:
            related = [e for pr,e in events.items() if event_sources[pr] == path
                       and shared.within(e["path"], card["target"])]
            if len(related) == 1 and card.get("pr", related[0]["pr"]) == related[0]["pr"]:
                event = related[0]
                candidate = note.get("work", {}).get("candidate")
                sha = digest(candidate.encode()) if candidate else None
                card.update(latest=event, pr=event["pr"], candidateSha256=sha,
                            sameBytes=sha == event["sha256"] if sha else None)
        if card.get("latest", {}).get("github") in ("closed", "merged") and card.get("next"):
            if re.search(r"\b(submit\w*|submission|lease|send|publish|monitor|track|receipt|PR)\b",
                         card["next"], re.I):
                card["historicalNext"] = card.pop("next")
        extra = json.dumps(note.get("work", {}), ensure_ascii=False)
        if card.get("latest") and not card.get("candidateSha256"):
            event = card["latest"]
            for asset in row.get("attachments", []):
                if isinstance(asset, str):
                    asset = problems.resolve(asset, folders)
                if (isinstance(asset, str) and asset.endswith("/"+event["sha256"]+"/"+event["path"].split("/")[-1])
                        and db.execute("SELECT sha FROM assets WHERE path=?", (asset,)).fetchone() == (event.get("blob"),)):
                    card.update(sameBytes=True, candidateSha256=event["sha256"], file=asset)
        if card.get("sameBytes"):
            card["historicalStage"] = card["stage"]
            card["stage"] = card["latest"]["github"]
        if problems.SESSION.fullmatch(path):
            card["scope"] = "mixed"
        card["attemptId"] = row["id"]
        add(card, extra, keys)
    for pr, event in events.items():
        if pr not in linked:
            add(dict(kind="outcome", target=event["path"], pr=pr, latest=event, branch=MAIN,
                     source=event_sources[pr]))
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
    explicit = match and not query.strip().isdigit()
    term = match[1] if match else normal(query)
    if not term:
        return dict(matches=[], more=False)
    refs = dict(db.execute("SELECT branch,sha FROM refs"))
    phrase = '"'+term+'"'
    if term in ("prime power", "prime powers"):
        phrase = '"prime power" OR "prime powers"'
    ready = current(db)
    titles = dict(db.execute("SELECT coalesce(parent,t.family),title FROM titles t LEFT JOIN "
                             "dossier_members m ON t.family=m.family WHERE term=? ORDER BY t.family",
                             (term,))) if ready and not explicit else {}
    identity = identity_term(query)
    families = {f for title in titles or [shared.problem(query)] for f in problems.members(db,title)}
    if ready and len(families)>1 and len(titles)<=1 and not explicit and not shared.identity(query)[1]:
        roots = problems.members(db, next(iter(titles), query))
        # A large member must not crowd every other ID out of the first page.
        buckets, total = [], 0
        for family in roots:
            total += db.execute("SELECT count(*) FROM search_order WHERE family=?", (family,)).fetchone()[0]
            hits = db.execute("SELECT card FROM search_order JOIN dossiers ON dossiers.rowid=rid "
                              "WHERE family=? ORDER BY target=? DESC,attempt DESC,date DESC,rid LIMIT ?",
                              (family, query, -1 if expand else 3))
            bucket = []
            for raw, in hits:
                item = json.loads(raw)
                item.pop("keys")
                item["match"] = "identifier" if shared.within(item["target"],query) else "family"
                bucket.append(item)
            if bucket:
                buckets.append(bucket)
        matches = [b[0] for b in buckets] + [item for b in buckets for item in b[1:]]
        return dict(status="cached", freshness="unknown", refs=refs, verified=False, members=list(roots),
                    total=total, matches=matches if expand else matches[:3], more=not expand and total>3,
                    scope="family")
    if ready and not expand and not term.isdigit() and len(titles) <= 1:
        family = next(iter(titles), shared.problem(query))
        exact = not titles and db.execute("SELECT 1 FROM search_order WHERE term=? LIMIT 1",
                                           (identity,)).fetchone()
        if exact or titles or not shared.identity(query)[1]:
            clause, param = ("term",identity) if exact else ("family",family)
            hits = db.execute("SELECT card FROM search_order JOIN dossiers ON dossiers.rowid=rid "
                              f"WHERE {clause}=? ORDER BY target=? DESC,attempt DESC,date DESC,rid LIMIT 3",
                              (param, query)).fetchall()
            if hits:
                total = db.execute(f"SELECT count(*) FROM search_order WHERE {clause}=?", (param,)).fetchone()[0]
                matches = [json.loads(row[0]) for row in hits]
                for item in matches:
                    item.pop("keys")
                    item["match"] = "title" if titles else "identifier"
                    if titles:
                        item["title"] = titles[family]
                return dict(status="cached", freshness="unknown", refs=refs, verified=False,
                            total=total, matches=matches, more=total>3, scope="exact" if exact else "family")
    found = []
    rows = dict(db.execute("SELECT rowid,card FROM dossiers WHERE dossiers MATCH ? ORDER BY rank", (phrase,)))
    if ready and not explicit:
        for family in sorted(families):
            rows.update(db.execute("SELECT rid,card FROM search_order JOIN dossiers ON dossiers.rowid=rid "
                                   "WHERE family=? ORDER BY rid", (family,)))
    for raw in rows.values():
        card = json.loads(raw)
        keys = card.pop("keys")
        receipt = str(card.get("pr")) == term
        if explicit and not receipt:
            continue
        family = shared.problem(card["target"])
        if receipt:
            card["match"] = "submission"
        elif family in titles:
            card.update(match="title", title=titles[family])
        elif term in keys or shared.within(card["target"], query):
            card["match"] = "identifier"
        else:
            card["match"] = "text"
        found.append(card)
    found.sort(key=lambda c: (c["target"] == query, shared.within(c["target"], query),
                              c["match"] == "submission", c["match"] == "title",
                              c["match"] == "identifier", c["kind"] == "attempt",
                              c.get("date") or ""), reverse=True)
    from . import evidence
    coverage = evidence.coverage(db)
    if not explicit and coverage["state"] != "unavailable" and (expand or not titles):
        hits = list(evidence.search(db, phrase))
        first_text = next((i for i,c in enumerate(found) if c["match"] == "text"), len(found))
        found[first_text:first_text] = hits
    if titles or term.isdigit() or (found and found[0]["match"] == "text"):
        seen, first, rest = set(), [], []
        for c in found:
            key = (shared.problem(c["target"]), c["match"] if term.isdigit() else "")
            (rest if key in seen else first).append(c)
            seen.add(key)
        found = first + rest
    return dict(status="cached", freshness="unknown", refs=refs, verified=False, total=len(found),
                evidenceCoverage=coverage["state"], choices=list(titles) if len(titles)>1 else [],
                matches=found if expand else found[:3], more=not expand and len(found) > 3)
