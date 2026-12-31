"""Resume staged extraction without exposing a partial generation."""
from contextlib import closing
import json
from lts_research.memory import knowledge as k, shared
from lts_research.memory.archive_remote import blob_id
from lts_research.config import check
from lts_research.ledger import canonical, digest


def snapshot(db):
    return canonical(dict(db.execute("SELECT branch,sha FROM refs"))).decode()


def inventory(db):
    hashes = {}
    for table in ("records", "research", "supplements"):
        for path, sha, raw in db.execute(f"SELECT path,sha,data FROM {table}"):
            check(blob_id(raw) == sha, "Invalid source bytes.")
            if table == "research":
                path = path.replace("record.json", "research.json")
            hashes[path] = sha
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='pending_dot'").fetchone():
        hashes.update(db.execute("SELECT path,sha FROM pending_dot"))
    return hashes


def inputs(card, hashes):
    paths = [card["source"], *card.get("supplements", [])]
    if card.get("note"):
        paths.append(card["note"].replace("results.md", "research.json"))
    if card.get("parent"):
        paths.append(card["parent"])
    if card.get("latest"):
        paths.append("updates/"+digest(canonical(card["latest"])+b"\n")+".json")
    if isinstance(card.get("review"), dict) and card["review"].get("evidence"):
        paths.append(card["review"]["evidence"])
    if card["kind"] == "outcome" and card["source"] not in hashes:
        paths.remove(card["source"])
    return {path: hashes[path] for path in paths}


def run(root, cfg, apply=False, batch=100):
    check(1 <= batch <= 1000, "Invalid batch size.")
    with closing(shared.cache(root, cfg, apply)) as db:
        db.execute("BEGIN")
        refs = snapshot(db)
        hashes = inventory(db)
        from . import dossier, vault_events
        cards = {rid: json.loads(raw) for rid, raw in db.execute("SELECT rowid,card FROM dossiers")}
        ordered = {row[0]: row for row in db.execute("SELECT * FROM search_order")}
        stale = ordered.keys() - cards.keys()
        expected = (dossier.order_row(i, c) for i, c in cards.items())
        repairs = [row for row in expected if ordered.get(row[0]) != row]
        cards = list(cards.values())
        items = {k.key(c): (c, inputs(c, hashes)) for c in cards}
        check(len(cards) == len(items), "Duplicate card identity.")
        unused = set(hashes).difference(*(set(h) for c, h in items.values()))
        historical = sorted(path for path in unused if path.startswith("updates/"))
        unused.difference_update(historical)
        report = dict(refs=json.loads(refs), cards=len(items), sources=len(hashes),
                      unlinked=sorted(unused), historicalEvents=historical, applied=False,
                      indexRepairs=len(stale)+len(repairs), differences=vault_events.differences(root, db, cfg))
        if not apply:
            return report
        db.commit()
        with db:
            k.schema(db)
            db.execute("CREATE TABLE IF NOT EXISTS staged (id TEXT PRIMARY KEY, version TEXT, data TEXT)")
        token = digest(canonical([refs, k.VERSION, "extraction-v1"]))
        done = {i for i, in db.execute("SELECT id FROM staged WHERE version=?", (token,))}
        todo = sorted(items.keys()-done)
        for offset in range(0, len(todo), batch):
            with db:
                db.execute("BEGIN IMMEDIATE")
                check(snapshot(db) == refs, "Vault changed. Restart import.")
                for i in todo[offset:offset+batch]:
                    db.execute("INSERT OR REPLACE INTO staged VALUES(?,?,?)",
                               (i, token, canonical(k.extract(*items[i])).decode()))
        with db:
            db.execute("BEGIN IMMEDIATE")
            check(snapshot(db) == refs, "Vault changed. Restart import.")
            db.executemany("DELETE FROM search_order WHERE rid=?", [(rid,) for rid in stale])
            db.executemany("INSERT OR REPLACE INTO search_order VALUES(?,?,?,?,?,?,?)", repairs)
            old = {i for i, in db.execute("SELECT id FROM facts")}
            removed = old-items.keys()
            for table in ("relations", "facts"):
                db.executemany(f"DELETE FROM {table} WHERE id=?", [(i,) for i in removed])
            changed = count = 0
            for i, raw in db.execute("SELECT id,data FROM staged WHERE version=?", (token,)):
                data, links = json.loads(raw)
                check(i in items and data["id"] == i and data["sources"] == items[i][1],
                      "Mismatched staged source.")
                changed += k.persist(db, (data, links))
                count += 1
            check(count == len(items), "Incomplete staging.")
            db.execute("INSERT OR REPLACE INTO generations VALUES(?,?)", (k.VERSION, refs))
            db.execute("DELETE FROM staged")
        return dict(report, applied=True, changed=changed, removed=len(removed),
                    unchanged=len(items)-changed, resumed=len(done))
