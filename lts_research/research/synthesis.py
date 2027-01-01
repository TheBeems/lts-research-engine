"""Project a reviewed reading from live source pins, never from generated Markdown."""
from lts_research.config import check, parse
from lts_research.memory import assessments as a, problems, reviews, shared


def sources(db):
    return dict(db.execute("SELECT path,sha FROM objects UNION ALL SELECT path,sha FROM assets"))


def active(db, base, family):
    prefix = base + "/assessments/"
    versions, replaced = {}, set()
    for path, raw in db.execute("SELECT path,data FROM objects WHERE path>=? AND path<?",
                                (prefix, prefix+"~")):
        if a.PATH.fullmatch(path):
            doc = a.read(path, raw)
            check(doc["family"] == family, "Wrong assessment identity.")
            versions[a.PATH.fullmatch(path)[1]] = (path, doc)
            if "replaces" in doc:
                check(doc["replaces"] not in replaced, "Competing assessments.")
                replaced.add(doc["replaces"])
    if not versions:
        return None
    heads = versions.keys() - replaced
    check(len(heads) == 1 and replaced <= versions.keys(), "Reconcile the assessment history.")
    return versions[next(iter(heads))]


def describe(db, target, decisions, *, tree=None, folders=None):
    if tree is None:
        tree = sources(db)
    if folders is None:
        folders = problems.layout(tree)
    families = problems.members(db, target)
    selected, missing, stale, pending, retired = [], [], [], [], []
    for family in families:
        base = problems.folder(family, folders)
        doc = active(db, base, family)
        if not doc:
            missing.append(family)
            continue
        path, data = doc
        if data["coverage"] != a.coverage(db, family):
            pending.append(family)
        for row in data["claims"]:
            if not a.verify(db, path, row, tree):
                stale.append(row["card"])
                continue
            card = parse(db.execute("SELECT payload FROM facts WHERE id=?", (row["card"],)).fetchone()[0])
            selected.append(dict(row, identity=a.identity(row), assessment=path, source=card["source"],
                                 status=a.status(card, row), exact=shared.within(row["target"], target)))
    if len(missing) == len(families):
        return dict(state="absent", claims=[], missing=missing)
    ids = {item["card"] for item in selected}
    issues = reviews.disputes(decisions, ids)
    retired = sorted({i["affected"] for i in issues if i["retires"] and i["affected"] in ids})
    selected = [item for item in selected if item["card"] not in retired]
    if shared.identity(target)[1]:
        selected = [r for r in selected if r["exact"]]
    selected.sort(key=lambda x: not x["exact"])
    state = ("changed" if stale or retired else "pending" if pending or issues else
             "partial" if missing or not selected else "current")
    return dict(state=state, claims=selected, missing=missing, stale=stale, pending=pending,
                retired=retired, disputes=issues, basis="indexed sources only")


def page(summary, number=0):
    rows = summary["claims"]
    return dict(summary, claims=rows[number*3:number*3+3], more=len(rows)>(number+1)*3)


def highlights(summary):
    return [dict(scope="exact" if row["exact"] else "family",
                 evidence=dict(row, id=row["card"], finding=row["claim"],
                               references=row["refs"], readingState=summary["state"]))
            for row in summary["claims"]]
