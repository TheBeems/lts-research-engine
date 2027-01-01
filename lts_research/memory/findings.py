"""Source spans and append-only editorial material. Never grant a proof status."""
import re
from . import problems, shared
from .dot_vault import sensitive_json
from lts_research.config import check, fields, parse
from lts_research.ledger import canonical, digest

PATH = re.compile(problems.ROOT.pattern + r"/annotations/([0-9a-f]{64})\.json")
DETAIL = ("method", "assumptions", "extent", "gap", "survives", "next", "limitation", "intake")


def extract(card):
    """Keep a literal claim or an explicit obligation separately addressable."""
    for field in ("finding", "outcome", "reason"):
        if card.get(field):
            yield field, card[field]
    for i, entry in enumerate(card.get("witnessContract", {}).get("proofObligations", [])):
        yield f"witnessContract.proofObligations[{i}]", entry["claim"]


def derive(data):
    data["findings"] = [
        dict(findingId=digest(canonical([data["id"], field, text])), cardId=data["id"],
             passage=field, finding=text, origin="literal")
        for field,text in extract(data)]


def sync(db, tree):
    db.execute("CREATE TABLE IF NOT EXISTS editorial(path TEXT, family TEXT, card TEXT, "
               "state TEXT, payload TEXT, PRIMARY KEY(path,card,payload))")
    db.execute("CREATE INDEX IF NOT EXISTS by_subject_card ON editorial(family,card)")
    db.execute("DELETE FROM editorial")
    folders = problems.layout(tree)
    replaced = set()
    for path,raw in db.execute("SELECT path,data FROM objects WHERE path LIKE '%/annotations/%' ORDER BY path"):
        match = PATH.fullmatch(path)
        check(match and digest(raw) == match[1] and len(raw)<=524288, "Invalid annotation digest.")
        doc = parse(raw)
        fields(doc, ("version","items"), ("replaces",))
        check(doc["version"] == 1 and 0 < len(doc["items"]) <= 500 and not sensitive_json(doc),
              "Invalid annotation.")
        if "replaces" in doc:
            old = path.rsplit("/",1)[0]+"/"+doc["replaces"]+".json"
            check(PATH.fullmatch(old) and old in tree and old not in replaced, "Unknown or competing edit.")
            replaced.add(old)
        for item in doc["items"]:
            original = canonical(item).decode()
            fields(item, ("card","target","finding","references"), DETAIL)
            refs = item["references"]
            base = problems.folder(item["target"], folders)
            check(path.startswith(base+"/annotations/") and 0 < len(refs) <= 200 and
                  re.fullmatch("[0-9a-f]{64}", item["card"]) and item["finding"] and
                  all(isinstance(v,str) and v.isprintable() and len(v)<=2400
                      for k,v in item.items() if k != "references"), "Invalid editorial finding.")
            for ref in refs:
                fields(ref, ("path","blob","passage"))
                ref["path"] = problems.resolve(ref["path"], folders)
                check((ref["path"].startswith(base+"/") or problems.SESSION.fullmatch(ref["path"]))
                      and ".." not in ref["path"].split("/") and re.fullmatch("[0-9a-f]{40}", ref["blob"])
                      and ref["passage"].isprintable() and len(ref["passage"])<=250, "Invalid passage.")
            row = db.execute("SELECT target,path FROM facts WHERE id=?", (item["card"],)).fetchone()
            live = (row and shared.within(row[0],item["target"]) and row[1] in {r["path"] for r in refs}
                    and all(tree.get(r["path"]) == r["blob"] for r in refs))
            db.execute("INSERT INTO editorial VALUES(?,?,?,?,?)", (path, shared.problem(item["target"]),
                       item["card"], "current" if live else "stale", original))
    db.executemany("UPDATE editorial SET state='replaced' WHERE path=?", [(p,) for p in replaced])


def reviewed(db, family):
    for path, raw in db.execute("SELECT path,payload FROM editorial WHERE family=? AND state='current' "
                                "ORDER BY path,card,payload", (family,)):
        item = parse(raw)
        if "/members/" in path:
            folders = problems.location(path)
            for ref in item["references"]:
                ref["path"] = problems.resolve(ref["path"], folders)
        yield dict(item, annotation=path, findingId=digest(raw.encode()), origin="editorial")
