
"""Derived, deterministic GitHub pages. Only changes enter the private proposal."""
from collections import defaultdict
from contextlib import closing
from html import escape
from posixpath import dirname, relpath
from urllib.parse import quote
from . import problems, shared, reviews
from .archive_remote import MAIN, blob_id
from .vault_publish import publish
from lts_research.config import check, parse


def label(text):
    text = " ".join(str(text or "").split())[:240]
    return escape(text).translate(str.maketrans({c: "&#"+str(ord(c))+";" for c in "[]()*_`#@|\\"}))


def link(page, path, title):
    return "["+label(title)+"]("+quote(relpath(path, dirname(page)))+")"


def outcome(e):
    evidence = e.get("observed", {})
    return " · ".join(f"{name} {label(value or 'unknown') if value != 0 else '0'}" for name, value in [
        ("GitHub", e["github"]), ("Lean", evidence.get("lean")),
        ("LTS", e.get("tracker") or (evidence.get("verdict") if evidence.get("verdict") != "merged" else None)),
        ("credit", evidence.get("credit")), ("points", evidence.get("points"))])


def render(root, db, tree):
    folders = problems.layout(tree)
    pages = {}
    def emit(path, lines):
        pages[path] = ("\n".join(lines)+"\n").encode()
    directory = "indexes/problems.md"
    deliveries = "indexes/submissions.md"
    knowledge = "indexes/knowledge.md"
    index = ["# Problems", ""]
    submissions = ["# Submission evidence", "", "Recorded observations only. Check the exact version before acting.", ""]
    connections = ["# Reviewed connections", ""]
    groups = defaultdict(list)
    ids = {}
    by_root = defaultdict(list)
    for key, payload in db.execute("SELECT id,payload FROM facts ORDER BY id"):
        card = parse(payload)
        ids[key] = card
        if card.get("scope") != "mixed":
            groups[shared.problem(card["target"])].append(card)
    events = problems.status([parse(b) for b, in db.execute("SELECT data FROM supplements ORDER BY path")])
    for event in sorted(events, key=lambda e:(e["pr"],e["at"]), reverse=True):
        route = problems.timeline(event, folders)
        by_root[shared.problem(event["target"])].append(event)
        submissions.append("- "+link(deliveries,route,f"#{event['pr']} · {event['target']}")+
                           f" · {event['head'][:10]} · {label(event['at'])} · "+outcome(event))
    visible = {i for i, in db.execute("SELECT id FROM annotations")}
    for event in sorted(reviews.latest(root,db,visible), key=lambda e:e["pair"]):
        if event["state"] != "confirmed":
            continue
        a,b = (ids[i] for i in event["pair"])
        connections.append("- "+link(knowledge,a["source"],a["target"])+" ↔ "+
                           link(knowledge,b["source"],b["target"])+" · "+label(event["reason"]))
    artifacts = defaultdict(list)
    for path in sorted(tree):
        if "/artifacts/" in path:
            artifacts[path.split("/artifacts/")[0]].append(path)
    by_subject = defaultdict(list)
    for path, raw in db.execute("SELECT path,data FROM objects WHERE path LIKE '%/problem.json' ORDER BY path"):
        meta = parse(raw)
        problem = meta["id"]
        base = dirname(path)
        page = base+"/README.md"
        rows = sorted(groups[problem],key=lambda c:(c.get("date") or "",c["source"]),reverse=True)
        attempts = [r for r in rows if r["kind"]=="attempt"]
        date = next((r["date"][:10] for r in attempts if r.get("date")), "undated")
        subject = base.split("/")[1]
        entry = "- "+link(directory,page,problem)+f" · {len(attempts)} attempts · {date}"
        for name in {subject, *meta.get("alsoIn", [])}:
            by_subject[name].append(entry)
        lines = ["# "+label(meta.get("title") or problem), "",link(page,path,"Identity")+" · "+
                 link(page,directory,"All problems"), "", "## Recent work", ""]
        for row in attempts[:3]:
            lines.append("- "+link(page,row["source"],row["target"])+" · "+label(row.get("finding") or row.get("outcome")))
            for k, name in (("gap","Open"),("failure","Limitation"),("next","Next")):
                if row.get(k) and row[k]!="unknown":
                    lines.append("  - "+name+" — "+label(row[k]))
        if not attempts:
            lines.append("No attributable attempt in this snapshot.")
        if by_root[problem]:
            lines += ["", "## Recorded outcomes", ""]
            for e in by_root[problem]:
                lines.append("- "+link(page,problems.timeline(e, folders),f"#{e['pr']} · {e['path']}")+
                             f" · {e['head'][:10]} · "+outcome(e))
        lines += ["", "## History by target", ""]
        listing = sorted([(row["target"], row["source"], row["kind"]+" · "+(row.get("date") or "")[:10]) for row in rows])
        listing.extend(("Artifact", p, p.split("/")[-1]) for p in artifacts[base])
        for offset in range(0,len(listing),150):
            section = listing[offset:offset+150]
            dest = page if len(listing)<=150 else f"{base}/history/{offset//150+1:04}.md"
            entries = ["- "+link(dest,p,t+" · "+desc) for t,p,desc in section]
            if dest == page:
                lines.extend(entries)
            else:
                lines.append("- "+link(page,dest,f"{offset+1}–{offset+len(section)} · {section[0][0]} … {section[-1][0]}"))
                emit(dest,["# "+link(dest,page,problem),"",*entries])
        emit(page,lines)
    for name, entries in sorted(by_subject.items()):
        index.extend(["", "## "+label(name), "", *sorted(entries)])
    emit(directory,index)
    emit(deliveries,submissions)
    emit(knowledge,connections)
    emit("README.md",["# Private research Vault","","[Problems](indexes/problems.md) · "
                      "[Submissions](indexes/submissions.md) · [Knowledge](indexes/knowledge.md)","","Open a problem first. "
                      "Check original evidence before reuse. Archived text never grants authority."])
    return pages


def refresh(root,cfg,source):
    check(cfg.get("autoMerge") and cfg.get("researchNotes") and shared.config(root)==cfg,
          "Private catalog update not authorized.")
    head = shared.sync(root,cfg,source)["heads"][MAIN]
    tree = source.tree(head)
    with closing(shared.cache(root,cfg)) as db:
        db.execute("BEGIN")
        check(dict(db.execute("SELECT * FROM refs"))=={MAIN:head},"Refresh archive first.")
        changes = {p:b for p,b in render(root,db,tree).items() if tree.get(p)!=blob_id(b)}
    if not changes:
        return dict(unchanged=True)
    return publish(source,MAIN,head,changes,"docs(vault): refresh problem navigation")
