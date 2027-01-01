"""Compact private briefing. Preserve explicit uncertainty and direct sources."""
from contextlib import closing
import json
from lts_research.memory import backfill, knowledge, problems, shared, reviews
from lts_research.research import lines, synthesis


def brief(root, access, target, *, page=0, detail=False, summary=False):
    if access.get("storage") not in ("vault", "vault-read"):
        return {}
    try:
        cfg = shared.config(root)
        if not cfg:
            return {}
        with closing(shared.cache(root, cfg)) as db:
            db.execute("BEGIN")
            return describe(root, db, target, page=page, detail=detail, summary=summary)
    except shared.SAFE:
        return dict(state="unavailable", action="Check the private index.")


def describe(root, db, target, *, page=0, detail=False, summary=False):
    from lts_research.memory.dossier import normal
    if not db.execute("SELECT 1 FROM facts WHERE root=?", (shared.problem(target),)).fetchone():
        choices = [r[0] for r in db.execute("SELECT DISTINCT coalesce(parent,t.family) FROM titles t "
            "LEFT JOIN dossier_members m ON t.family=m.family WHERE term=?", (normal(target),))]
        if len(choices)>1:
            return dict(state="ambiguous", choices=choices)
        if choices:
            target = choices[0]
    overview = dict(problem=shared.problem(target), target=target)
    families = problems.members(db, target)
    if len(families)>1:
        overview["members"] = list(families)
    generation = db.execute("SELECT refs FROM generations WHERE version=?",
                            (knowledge.VERSION,)).fetchone()
    if generation != (backfill.snapshot(db),):
        return dict(state="stale", action="archive backfill --apply", overview=overview)
    decisions = reviews.latest(root, db)
    reading = synthesis.page(synthesis.describe(db, target, decisions), page)
    if summary:
        return dict(state="cached", freshness="unknown", verified=False, overview=overview,
                    refs=json.loads(generation[0]), synthesis=reading)
    groups = lines.group(db, target)
    if detail:
        return dict(state="cached", refs=json.loads(generation[0]), verified=False,
                    lines=groups[page*10:page*10+10], more=len(groups)>(page+1)*10)
    exact = [g for g in groups if shared.within(g["target"], target)]
    relatives = [g for g in groups if not shared.within(g["target"], target)]
    ids = {i for g in exact for i in g["ids"]}
    linked_ids = ids if shared.identity(target)[1] else {i for g in groups for i in g["ids"]}
    issues = reviews.disputes(decisions, linked_ids)
    if issues:
        overview["disputes"] = issues
    links = [reviews.describe(db, r, families) for r in decisions if linked_ids.intersection(r["pair"])
             and r["state"] in ("confirmed", "proposed")]
    links.sort(key=lambda r: r["state"] != "confirmed")
    hints = []
    family = shared.identity(target)[0]
    db.create_function("exact_target", 1, lambda s: shared.within(s, target))
    for row in db.execute(
            "WITH anchors AS (SELECT a.kind,a.destination,min(a.id) AS id,a.location "
            "FROM facts s JOIN relations a ON s.id=a.id WHERE s.root=? AND a.kind LIKE 'mentions_%' "
            "AND exact_target(s.target) GROUP BY a.kind,a.destination,a.location LIMIT 32) "
            "SELECT a.kind,a.destination,b.id,f.target,f.path,a.id,a.location,b.location FROM anchors a "
            "JOIN relations b ON b.kind=a.kind AND b.destination=a.destination "
            "JOIN facts f ON f.id=b.id WHERE f.root<>? "
            "ORDER BY a.kind,a.destination,f.target,b.id LIMIT 100", (family, family)):
        if row[5] not in ids:
            continue
        if any(h["target"] == row[3] for h in hints):
            continue
        kind = "uses_lemma" if row[0]=="mentions_lemma" else "uses_method"
        if reviews.suppressed(decisions, row[5], row[2], kind):
            continue
        hints.append(dict(zip(("basis", "term", "id", "target", "source", "fromId", "fromField", "toField"), row)))
        hints[-1].update(state="unreviewed", kind=kind, transfer=False,
                         check="Compare assumptions, scope and remaining obligations in both sources.")
        if len(hints) == 3:
            break

    def card(g):
        c = g["sample"]
        return dict(count=g["count"], **{k: c[k] for k in
            ("id", "target", "source", "kind", "stage", "date", "finding", "gap", "next",
             "method", "approach", "failure", "outcome", "reason", "sameBytes", "pr", "latest",
             "revision", "candidateSha256", "sha256", "file", "verification", "historicalStage",
             "findingId", "annotation", "references", "counterexample", "extent", "limitation", "assumptions", "failed",
             "evidence", "proofStatus")
             if c.get(k) is not None},
             **{k:c[k] for k in ("artifact","publicPR","official","intake","survives","scopeText") if c.get(k)})

    retired = {r["affected"] for r in issues if r["retires"]}
    selected = lines.select([g for g in groups if retired.isdisjoint(g["ids"])])
    highlights = [dict(scope="exact" if shared.within(g["target"],target) else "family",
                       evidence=card(g)) for g in selected]
    overview.update(remaining=len(groups)-len(selected),
                    warnings=[g["target"] for g in groups if g["sample"].get("counterexample")])

    return dict(state="cached", freshness="unknown", verified=False, overview=overview,
                synthesis=reading, refs=json.loads(generation[0]), exact=[card(g) for g in exact[page*3:page*3+3]],
                family=[card(g) for g in relatives[page:page+1]], reviews=links[page*2:page*2+2],
                highlights=highlights if page == 0 else [], possibleConnections=hints if page == 0 else [], lines=len(groups),
                more=len(exact)>(page+1)*3 or len(relatives)>page+1 or len(links)>(page+1)*2)


def compact(view):
    """Prefer exact evidence, then family context and finally structural hints."""
    context, dossier = view.get("context", {}), view.get("dossier") or {}
    if context.get("synthesis", {}).get("state") in ("current","partial","pending","changed"):
        return synthesis.highlights(context["synthesis"])
    if context.get("highlights") or context.get("state") in ("ambiguous", "stale"):
        return context.get("highlights", [])
    seen, chosen = set(), []
    groups = [("exact", context.get("exact", [])), ("reviewed", [r for r in context.get("reviews", []) if r["state"]=="confirmed"]), ("family", context.get("family", [])),
              ("index", dossier.get("matches", [])), ("analogy", context.get("possibleConnections", []))]
    for scope, rows in groups:
        for row in sorted(rows, key=lambda r: not any(r.get(k) for k in ("finding", "gap", "next", "failure"))):
            if scope == "reviewed":
                row = dict(row, id=":".join(row["pair"]), finding=row["reason"])
            key = (row.get("source") or row.get("id"), row.get("target"),
                   row.get("pr"), row.get("latest", {}).get("sha256"))
            if not key[0] or key in seen:
                continue
            seen.add(key)
            chosen.append(dict(scope=scope, evidence={k:row[k] for k in
                ("source","target","id","date","finding","gap","failure","next","stage","term","kind",
                 "match","latest","sameBytes","pr","historicalStage","outcome","method","reason",
                 "revision","candidateSha256","sha256","file","verification","direction","endpoints","transfer")
                if k in row}))
            if len(chosen) == 3:
                return chosen
    return chosen


def briefing(root, access, target):
    """Read both views from the same committed snapshot."""
    from lts_research.memory import dossier
    if access.get("storage") not in ("vault", "vault-read"):
        return dict(dossier={}, context={})
    try:
        cfg = shared.config(root)
        if not cfg:
            return dict(dossier={}, context={})
        with closing(shared.cache(root, cfg)) as db:
            db.execute("BEGIN")
            cards = dossier.lookup(db, target)
            try:
                context = describe(root, db, target)
            except shared.SAFE:
                context = dict(state="unavailable", action="Check the private index.")
            return dict(dossier=cards, context=context)
    except shared.SAFE:
        return dict(dossier=None, warning="Private history unavailable. Check official receipts.")
