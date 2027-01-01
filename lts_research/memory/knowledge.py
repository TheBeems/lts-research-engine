"""Rebuildable local knowledge derived from validated Vault snapshots."""
import json
import re
from lts_research.memory import shared
from lts_research.config import check
from lts_research.ledger import canonical, digest

VERSION = 4
METHODS = {
    "pigeonhole": r"pigeonhole|dirichlet.s box",
    "prime power": r"prime[ -]powers?",
    "additive combinatorics": r"additive combinatorics",
    "induction": r"(?:strong )?induction",
    "double counting": r"double[ -]counting",
}


def schema(db):
    db.execute("CREATE TABLE IF NOT EXISTS facts (id TEXT PRIMARY KEY, fingerprint TEXT, "
               "root TEXT, target TEXT, path TEXT, payload TEXT)")
    db.execute("CREATE INDEX IF NOT EXISTS by_root ON facts(root,target)")
    db.execute("CREATE INDEX IF NOT EXISTS by_path ON facts(path)")
    db.execute("CREATE TABLE IF NOT EXISTS relations (id TEXT, kind TEXT, destination TEXT, "
               "location TEXT, PRIMARY KEY(id,kind,destination,location))")
    db.execute("CREATE INDEX IF NOT EXISTS by_relation ON relations(kind,destination)")
    db.execute("CREATE TABLE IF NOT EXISTS generations (version INTEGER PRIMARY KEY, refs TEXT)")


def key(card):
    source = card.get("attemptId") or card.get("pr") or card["source"].split("/")[-1]
    return digest(canonical([source, card["kind"], card.get("number"), card["target"]]))


def extract(card, hashes):
    data = {k: v for k, v in card.items() if k not in ("keys", "checkpoint")}
    data.update(id=key(card), sources=hashes, extractor=VERSION)
    from .findings import derive
    derive(data)
    root, path = shared.identity(card["target"])
    links = [("part_of", root, "target")]
    if path:
        links.append(("parent", ".".join((root, *path[:-1])), "target"))
    for field in ("lemmas", "approach", "finding", "gap", "method", "failure"):
        values = card.get(field, "")
        for text in values if isinstance(values, list) else [values]:
            for lemma in re.findall(r"(?<![\w.])[A-Z]\w*(?:\.[A-Za-z_][\w']*)+(?![\w.])", str(text)):
                if not re.fullmatch(r"[RH]\d+(?:\.[RH]\d+)+", lemma) and not lemma.startswith("OMA."):
                    links.append(("mentions_lemma", lemma, field))
    for field in ("topic", "approach", "method", "finding", "gap", "failure", "outcome"):
        for name, pattern in METHODS.items():
            if re.search(r"\b(?:"+pattern+r")\b", str(card.get(field, "")), re.I):
                links.append(("mentions_method", name, field))
    return data, links


def write(db, card, hashes):
    return persist(db, extract(card, hashes))


def persist(db, extraction):
    data, links = extraction
    root = "" if data.get("scope")=="mixed" else shared.identity(data["target"])[0]
    raw = canonical(data)
    # A reviewed claim follows its content, independent of directory and URL.
    fingerprint = digest(canonical([data["id"], sorted(data["sources"].values())]))
    if db.execute("SELECT fingerprint,payload FROM facts WHERE id=?", (data["id"],)).fetchone() == (
            fingerprint, raw.decode()):
        return False
    db.execute("INSERT OR REPLACE INTO facts VALUES(?,?,?,?,?,?)",
               (data["id"], fingerprint, root, data["target"], data["source"], raw.decode()))
    db.execute("DELETE FROM relations WHERE id=?", (data["id"],))
    db.executemany("INSERT OR IGNORE INTO relations VALUES(?,?,?,?)",
                   [(data["id"], *entry) for entry in links])
    return True
