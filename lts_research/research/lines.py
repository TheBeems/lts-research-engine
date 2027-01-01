"""Conservative grouping. Always preserve individual evidence references."""
from collections import defaultdict
import json
from lts_research.memory import shared


def group(db, target):
    root = shared.identity(target)[0]
    groups = defaultdict(list)
    for raw, in db.execute("SELECT payload FROM facts WHERE root=? ORDER BY id", (root,)):
        card = json.loads(raw)
        method = card.get("approach") or card.get("method")
        gap = card.get("gap") or card.get("failure")
        scope = card.get("assumptions")
        # Never infer identical assumptions or merge findings based on terms alone.
        label = (card["target"], method, gap, scope, card.get("stage"), card.get("kind"))
        if method == "Dot checkpoint" and gap and card.get("revision") and card.get("finding"):
            # Group identical reported observations only, retaining each artifact.
            label += (card["revision"], card["finding"], card.get("next"))
        elif not (method and gap and scope):
            label += (card["id"],)
        groups[label].append(card)
    output = []
    for label, rows in groups.items():
        rows.sort(key=lambda r: r.get("date") or "", reverse=True)
        output.append(dict(target=label[0], method=label[1], gap=label[2], count=len(rows),
                           ids=[r["id"] for r in rows], sample=rows[0]))
    return sorted(output, key=lambda g: (shared.within(g["target"], target),
                  g["sample"].get("date") or ""), reverse=True)
