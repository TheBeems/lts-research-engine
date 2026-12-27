"""Resume staged extraction without exposing a partial generation."""
from contextlib import closing
import json
from . import knowledge as k, shared
from .archive_remote import blob_id
from .config import check
from .ledger import canonical, digest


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
    return {path: hashes[path] for path in paths}


def run(root, cfg, apply=False, batch=100):
    check(1 <= batch <= 1000, "Invalid batch size.")
    with closing(shared.cache(root, cfg, apply)) as db:
        db.execute("BEGIN")
        refs = snapshot(db)
        hashes = inventory(db)
        cards = [json.loads(raw) for raw, in db.execute("SELECT card FROM dossiers")]
        items = {k.key(c): (c, inputs(c, hashes)) for c in cards}
        check(len(cards) == len(items), "Duplicate card identity.")
        unused = set(hashes).difference(*(set(h) for c, h in items.values()))
        report = dict(refs=json.loads(refs), cards=len(items), sources=len(hashes),
                      unlinked=sorted(unused), applied=False)
        if not apply:
            return report
        db.commit()
        with db:
            k.schema(db)
            db.execute("CREATE TABLE IF NOT EXISTS staged (id TEXT PRIMARY KEY, version TEXT, data TEXT)")
        token = digest(canonical([refs, k.VERSION]))
        done = {i for i, in db.execute("SELECT id FROM staged WHERE version=?", (token,))}
        todo = sorted(items.keys()-done)
        for offset in range(0, len(todo), batch):
            with db:
                db.execute("BEGIN IMMEDIATE")
                check(snapshot(db) == refs, "Vault changed. Restart import.")
                for i in todo[offset:offset+batch]:
                    db.execute("INSERT OR REPLACE INTO staged VALUES(?,?,?)",
                               (i, token, canonical(k.extract(*items[i])[0]).decode()))
        with db:
            db.execute("BEGIN IMMEDIATE")
            check(snapshot(db) == refs, "Vault changed. Restart import.")
            old = {i for i, in db.execute("SELECT id FROM facts")}
            removed = old-items.keys()
            for table in ("relations", "facts"):
                db.executemany(f"DELETE FROM {table} WHERE id=?", [(i,) for i in removed])
            changed = sum(k.write(db, *pair) for pair in items.values())
            db.execute("INSERT OR REPLACE INTO generations VALUES(?,?)", (k.VERSION, refs))
            db.execute("DELETE FROM staged")
        return dict(report, applied=True, changed=changed, removed=len(removed),
                    unchanged=len(items)-changed, resumed=len(done))
