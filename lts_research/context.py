"""Compact private briefing. Preserve explicit uncertainty and direct sources."""
from contextlib import closing
import json
from . import backfill, knowledge, shared, reviews, lines


def brief(root, access, target):
    if access.get("storage") not in ("vault", "vault-read"):
        return {}
    try:
        cfg = shared.config(root)
        if not cfg:
            return {}
        with closing(shared.cache(root, cfg)) as db:
            db.execute("BEGIN")
            generation = db.execute("SELECT refs FROM generations WHERE version=?",
                                    (knowledge.VERSION,)).fetchone()
            if generation != (backfill.snapshot(db),):
                return dict(state="stale", action="archive backfill --apply")
            groups = lines.group(db, target)
            exact = [g for g in groups if shared.within(g["target"], target)]
            relatives = [g for g in groups if not shared.within(g["target"], target)]
            ids = {i for g in exact for i in g["ids"]}
            decisions = reviews.latest(root, db)
            links = [r for r in decisions if ids.intersection(r["pair"])
                     and r["state"] in ("confirmed", "proposed")]
            links.sort(key=lambda r: r["state"] != "confirmed")
            hints = []
            family = shared.identity(target)[0]
            for row in db.execute(
                    "SELECT DISTINCT a.kind,a.destination,b.id,f.target,f.path FROM relations a "
                    "JOIN facts s ON s.id=a.id JOIN relations b ON b.kind=a.kind AND b.destination=a.destination "
                    "JOIN facts f ON f.id=b.id WHERE s.root=? AND f.root<>? AND a.kind LIKE 'mentions_%' "
                    "ORDER BY a.kind,a.destination,f.target,b.id LIMIT 100", (family, family)):
                if any(h["target"] == row[3] for h in hints):
                    continue
                if any(r["state"] in ("rejected", "withdrawn") and row[2] in r["pair"]
                       and ids.intersection(r["pair"]) for r in decisions):
                    continue
                hints.append(dict(zip(("basis", "term", "id", "target", "source"), row)))
                if len(hints) == 3:
                    break

            def card(g):
                c = g["sample"]
                return dict(count=g["count"], **{k: c[k] for k in
                    ("id", "target", "source", "kind", "stage", "date", "finding", "gap", "next",
                     "method", "approach", "failure", "outcome", "reason", "sameBytes", "pr") if c.get(k) is not None})

            return dict(state="cached", freshness="unknown", verified=False,
                        refs=json.loads(generation[0]), exact=[card(g) for g in exact[:3]],
                        family=[card(g) for g in relatives[:1]], reviews=links[:2],
                        possibleConnections=hints, lines=len(groups),
                        more=len(exact)>3 or len(relatives)>1 or len(links)>2)
    except shared.SAFE:
        return dict(state="unavailable", action="Check the private index.")
