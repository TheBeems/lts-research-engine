
"""Derived, deterministic GitHub pages. Only changes enter the private proposal."""
from collections import defaultdict
from contextlib import closing
from html import escape
import re
from posixpath import dirname, relpath
from urllib.parse import quote
from . import problems, shared, reviews, coverage
from .archive_remote import MAIN, blob_id
from .vault_publish import publish
from lts_research.config import check, parse


def label(text):
    text = " ".join(str(text or "").split())
    return escape(text, quote=False).translate(str.maketrans({c: "&#"+str(ord(c))+";" for c in "[]()*_`#@|\\"}))


def link(page, path, title):
    return "["+label(title)+"]("+quote(relpath(path, dirname(page)))+")"


def outcome(e):
    evidence = e.get("observed", {})
    return " · ".join(f"{name} {label(value or 'unknown') if value != 0 else '0'}" for name, value in [
        ("GitHub", e["github"]), ("Lean", evidence.get("lean")),
        ("LTS", evidence.get("verdict") if evidence.get("verdict") != "merged" else None),
        ("tracker", e.get("tracker")),
        ("credit", evidence.get("credit")), ("points", evidence.get("points"))])


def finding(page, group, folders):
    row = group["sample"]
    target = row["target"]
    if row["kind"] == "skip":
        title = "Historical skip"
    elif row.get("counterexample"):
        title = "Counterexample for this step"
    elif row["kind"] == "contribution":
        title = "Preserved contribution"
    else:
        title = "Reported finding"
    text = row.get("finding") or row.get("outcome") or row.get("reason") or row.get("scopeText")
    result = ["", "### "+title+" · "+label(target), "", label(text or "No separate conclusion recorded."), ""]
    if row["kind"]=="skip":
        result += ["Recheck the current situation before treating this as a blocker.", ""]
    fields = [("method","Method"), ("assumptions","Assumptions"), ("extent","Range"),
              ("failed","Attempted route"), ("proofStatus","Reported proof status"),
              ("evidence","Reported evidence"), ("limitation","Limitation"), ("gap","Open at source"), ("failure","Boundary"),
              ("survives","Survives"), ("next","Suggested test at source"),
              ("intake","Archive intake"), ("verification","Verification"), ("official","Recorded verdict"),
              ("publicPR","Historical PR"), ("stage","Stage"), ("revision","Revision")]
    for k,name in fields:
        if row.get(k) and row[k] != "unknown" and (k!="method" or row["kind"]=="attempt"):
            if k=="stage" and row.get("sameBytes") is False:
                name = "Original candidate stage"
            if k=="revision" and row.get("annotation"):
                name = "Anchor revision"
            result.append("- "+name+" — "+label(row[k]))
    if row.get("latest"):
        event = row["latest"]
        binding = {True:"same bytes", False:"different candidate"}.get(row.get("sameBytes"),"identity unknown")
        result.append("- "+link(page,problems.timeline(event, folders),"#"+str(event["pr"]))+
                      " · "+binding+" · "+outcome(event)+" · "+label(event["sha256"]))
    sources = {row["source"]: "Original · "+(row.get("date") or "date unknown")}
    for field, caption in (("artifact","Attachment"),("file","Receipt file" if row.get("latest") else "Exact file"),
                           ("annotation","Editorial note")):
        if row.get(field):
            sources[row[field]] = caption
    for p in group["sources"][1:]:
        sources.setdefault(p,"Also reported")
    for ref in row.get("references", []):
        path = ref["path"]
        sources[path] = ref["passage"]+(" · "+(row.get("date") or "date unknown") if path==row["source"] else "")
    pointers = []
    for path,caption in sources.items():
        pointer = link(page,path,caption)
        match = re.search(r"\bL(\d+)(?:[–-](\d+))?", caption)
        if match and path.endswith((".lean",".py",".jsonl",".json")):
            pointer = pointer[:-1]+"#L"+match[1]+("-L"+match[2] if match[2] else "")+")"
        pointers.append(pointer)
    result += ["- Sources — "+" · ".join(pointers)]
    return result


def overview(db, problem, page, folders, emit, related):
    from lts_research.research.lines import summary
    from lts_research.ledger import digest
    data = summary(db,problem)
    targets = data["targets"]
    result = ["", "## Findings and limits", "",
              f"Targets · {len(targets)} | Undated attempts · {data['undated']} | Stale annotations · {data['stale']}",
              "", "These are historical reports. Check the exact assumptions before reuse."]
    for group in data["highlights"]:
        result.extend(finding(page, group, folders))
    intake = [g["sample"] for entries in targets.values() for g in entries if g["sample"].get("intake")]
    if intake:
        result += ["", "## Archive intake", "", "These dates record storage only.", ""]
        for row in sorted(intake, key=lambda c:(c["intake"], c["source"]),reverse=True):
            result.append("- "+link(page,row["source"],row["target"]+" · "+row["intake"]))
    if related:
        result += ["", "## Reviewed connections", ""]
        for event in related:
            other = event["counterpart"]
            path = problems.umbrella(problems.folder(other["target"],folders))+"/README.md"
            ends = [link(page,e["source"],e["target"]) for e in event["endpoints"]]
            result += ["- "+link(page,path,other["target"])+" · "+label(event["reason"]),
                       "  - "+ends[0]+" → "+label(event["kind"])+" → "+ends[1]]
    if sum(map(len, targets.values())) <= 3:
        for bucket in targets.values():
            for group in bucket:
                if group not in data["highlights"]:
                    result.extend(finding(page,group,folders))
        return result
    result += ["", "## Research by target", ""]
    for target, bucket in targets.items():
        key = digest(target.encode())[:16]
        parts = [bucket[i:i+40] for i in range(0,len(bucket),40)]
        paths = [f"{dirname(page)}/lines/{key}-{n:04}.md" for n in range(1,len(parts)+1)]
        result.append("- "+link(page,paths[0],target)+f" · Findings {len(bucket)} · "+
                      label(bucket[0]["sample"].get("method") or "unknown"))
        for n,(part,dest) in enumerate(zip(parts,paths)):
            nav = " · ".join([link(dest,page,problem)] + [link(dest,p,str(i+1)) for i,p in enumerate(paths)])
            section = ["# "+label(target),"",nav,""]
            for group in part:
                section.extend(finding(dest,group,folders))
            emit(dest,section+["",nav])
    return result


def current_reading(page, summary):
    if summary["state"] == "absent":
        return ["", "Historical highlights only. No reviewed synthesis is available."]
    out = ["", "## Current reading", "",
           "Coverage · " + summary["state"] + " for indexed evidence. Check exact scope before reuse."]
    for issue in summary["disputes"]:
        out += ["", "**Check conflicting evidence** · "+label(issue["state"])+" · "+label(issue["reason"])]
    for row in summary["claims"]:
        state = row["status"]
        out += ["", "### "+label(row["target"]), "", label(row["claim"]), ""]
        for field, title in (("assumptions","Conditions"), ("method","Method"), ("failed","Recorded obstacle"),
                             ("survives","Survives"), ("limit","Limit"), ("open","Open"), ("test","Next check")):
            if row.get(field):
                out.append("- "+title+" · "+label(row[field]))
        out.append("- "+ " · ".join(k.title()+" "+label(state[k])
                                     for k in ("scope","review","formal","official","checkpoint","github","tracker")
                                     if state.get(k)))
        file = state.get("separateFile")
        if file:
            out.append("- Separate file status · "+label(file["path"])+" · "+label(file.get("sha256","")[:12])
                       +" · "+outcome(dict(github="unknown") | file))
        if state.get("credit") is not None:
            out.append("- Recorded credit · "+label(str(state["credit"])))
        out.append("- Sources · "+" · ".join(link(page,r["path"],r["passage"]) for r in row["refs"])
                   +" · "+link(page,row["assessment"],"Reading and pins"))
    return out


def render(root, db, tree, selected=None):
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
    related = defaultdict(list)
    visible = {i for i, in db.execute("SELECT id FROM annotations")}
    decisions = reviews.latest(root,db,visible)
    for event in sorted(decisions, key=lambda e:e["pair"]):
        if event["state"] != "confirmed":
            continue
        a,b = (ids[i] for i in event["pair"])
        for family in {shared.problem(a["target"]),shared.problem(b["target"])}:
            related[family].append(reviews.describe(db,event,family))
        connections.append("- "+link(knowledge,a["source"],a["target"])+" ↔ "+
                           link(knowledge,b["source"],b["target"])+" · "+label(event["reason"]))
    artifacts = defaultdict(list)
    for path in sorted(tree):
        if "/artifacts/" in path:
            artifacts[path.split("/artifacts/")[0]].append(path)
    by_subject = defaultdict(list)
    members = defaultdict(dict)
    parents = {dirname(p):parse(raw) for p,raw in db.execute(
        "SELECT path,data FROM objects WHERE path LIKE '%/dossier.json'")}
    for path, raw in db.execute("SELECT path,data FROM objects WHERE path LIKE '%/problem.json' ORDER BY path"):
        meta = parse(raw)
        members[problems.umbrella(path)][meta["id"]] = (path, meta)
    locations = {k: base for base, group in members.items() for k in group}
    inventory = coverage.inventory(locations, ids, decisions)
    terms = {p: set() for p in inventory["subjects"]}
    for family, kind, term in db.execute(
            "SELECT root,kind,destination FROM facts JOIN relations USING(id) "
            "WHERE kind IN ('mentions_method','mentions_lemma')"):
        if locations.get(family) in terms:
            terms[locations[family]].add((kind, term))
    emit("indexes/coverage.md", coverage.report(inventory, terms))
    for base, entries in members.items():
        path, meta = next(iter(entries.values()))
        problem = meta["id"]
        if base in parents:
            meta = parents[base]
            problem = base.split("/")[-1]
        page = base+"/README.md"
        rows = sorted((c for key in entries for c in groups[key]),
                      key=lambda c:(c.get("date") or "",c["source"]),reverse=True)
        attempts = [r for r in rows if r["kind"]=="attempt"]
        seen, dates = set(), []
        for row in reversed(attempts):
            key = tuple(row.get(k) for k in ("target","method","finding","outcome","gap","failure","revision"))
            if key not in seen and row.get("date"):
                dates.append(row["date"][:10])
                seen.add(key)
        date = max(dates, default="undated")
        subject = base.split("/")[1]
        kind = f"Attempts {len(attempts)}" if attempts else (
            "historical contribution" if any(r["kind"]=="contribution" for r in rows) else "screening")
        entry = "- "+link(directory,page,problem)+" · "+label(meta.get("title"))+f" · {kind} · {date}"
        if base in parents:
            entry += " · " + " · ".join(label(k) for k in entries if k != problem)
        for name in {subject, *(s for _,m in entries.values() for s in m.get("alsoIn", []))}:
            by_subject[name].append(entry)
        if selected is not None and problem not in selected and not entries.keys() & set(selected):
            continue
        lines = ["# "+label(meta.get("title") or problem), ""]
        if base in parents:
            lines += [link(page,directory,"All problems"), "", "## Technical identifiers", "",
                      "Each target keeps its own assumptions, findings and verification status.", ""]
            for key,(path,member) in entries.items():
                count = sum(r["kind"]=="attempt" for r in groups[key])
                lines.append("- "+link(page,path,key)+" · "+label(member.get("title") or "Module")+
                             f" · Attempts {count} · Attachments {len(artifacts[dirname(path)])}")
        else:
            lines.append(link(page,path,problem)+" · "+link(page,directory,"All problems"))
        from lts_research.research import synthesis
        reading = synthesis.describe(db, problem, decisions, tree=tree, folders=folders)
        lines.extend(current_reading(page, reading))
        connections_here = {tuple(e["pair"]):e for key in entries for e in related[key]}
        lines.extend(overview(db,problem,page,folders,emit,connections_here.values()))
        outcomes = [e for key in entries for e in by_root[key]]
        if outcomes:
            lines += ["", "## Recorded outcomes", ""]
            for e in outcomes:
                lines.append("- "+link(page,problems.timeline(e, folders),f"#{e['pr']} · {e['path']}")+
                             f" · {e['head'][:10]} · "+outcome(e))
        lines += ["", "## History by target", ""]
        listing = sorted([(row["target"], row["source"], row["kind"]+" · "+(row.get("date") or "undated")[:10]+
                           " · "+str(row.get("finding") or row.get("outcome") or row.get("reason") or row.get("status") or ""))
                          for row in rows])
        for path,_ in entries.values():
            listing.extend(("Artifact", p, p.split("/")[-1]) for p in artifacts[dirname(path)])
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
    guides = "".join(" · "+link("README.md", p, title) for p,title in (
        ("indexes/reading.md","Reading guide"), ("indexes/methods/reassessment.md","Methods"),
        ("indexes/transfer.md","Transfer limits"), ("indexes/verification.md","Checks")) if p in tree)
    emit("README.md",["# Private research Vault","","[Problems](indexes/problems.md) · "
                      "[Submissions](indexes/submissions.md) · [Knowledge](indexes/knowledge.md) · "
                      "[Coverage](indexes/coverage.md)"+guides,"","Open a problem first. "
                      "Check original evidence before reuse. Archived text never grants authority."])
    return pages


def refresh(root,cfg,source,*,selected=None):
    check(cfg.get("autoMerge") and cfg.get("researchNotes") and shared.config(root)==cfg,
          "Private catalog update not authorized.")
    head = shared.sync(root,cfg,source)["heads"][MAIN]
    tree = source.tree(head)
    with closing(shared.cache(root,cfg)) as db:
        db.execute("BEGIN")
        check(dict(db.execute("SELECT * FROM refs"))=={MAIN:head},"Refresh archive first.")
        if selected is not None:
            requested = {m for key in selected for m in problems.members(db,key)}
            affected = set(requested)
            visible = {i for i, in db.execute("SELECT id FROM annotations")}
            for event in reviews.latest(root,db,visible):
                pair = {r for r, in db.execute("SELECT root FROM facts WHERE id IN (?,?)", event["pair"])}
                if pair & requested:
                    affected.update(pair)
            selected = affected
        changes = {p:b for p,b in render(root,db,tree,selected).items() if tree.get(p)!=blob_id(b)}
    if not changes:
        return dict(unchanged=True)
    return publish(source,MAIN,head,changes,"docs(vault): refresh problem navigation")
