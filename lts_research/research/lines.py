"""Scoped evidence selection for both local recall and navigation."""
from collections import defaultdict
import json
import re
from lts_research.memory import findings, problems, shared


def technique(card):
    value = card.get("method") or card.get("approach")
    if value and value.casefold() not in ("dot checkpoint", "dot observer", "unknown"):
        return value
    text = card.get("finding") or card.get("outcome") or ""
    match = re.search(r"\b(CRT|Chinese remainder theorem|induction|double counting|"
                      r"finite enumeration|interval arithmetic|orbit counting|inclusion.exclusion|"
                      r"pigeonhole|modular arithmetic|sieve|recurrence|exhaustive search)\b", text, re.I)
    return "mentioned: "+match[0] if match else "unknown"


def priority(card):
    return (bool(card.get("counterexample")), bool(card.get("annotation") and not card.get("intake")),
            bool(card.get("annotation")),
            card.get("kind") == "attempt", bool(card.get("latest")),
            card.get("stage") in ("reviewed", "merged", "independent_full"),
            bool(card.get("finding") or card.get("outcome")),
            card.get("method") != "unknown", card.get("date") or "", card["id"])


def group(db, target):
    families = problems.members(db, target)
    edits = defaultdict(list)
    for family in families:
        for item in findings.reviewed(db, family):
            edits[item["card"]].append(item)
    groups = defaultdict(list)
    receipts = set()
    params = ",".join("?" for _ in families)
    for raw, in db.execute(f"SELECT payload FROM facts WHERE root IN ({params}) ORDER BY id", families):
        card = json.loads(raw)
        if card["kind"] == "attempt" and card.get("latest"):
            receipts.add((card["source"],card["latest"]["pr"],card["latest"]["sha256"]))
        card["method"] = technique(card)
        if re.search(r"\b(submit\w*|submission|lease|send|publish|resubmit|monitor|PR)\b",
                     card.get("next") or "",re.I):
            card["historicalNext"] = card.pop("next")
        if card.get("findings"):
            first = card["findings"][0]
            card.update(finding=first["finding"], findingId=first["findingId"])
        for edit in edits[card["id"]] or [{}]:
            row = dict(card, **edit)
            key = (shared.identity(row["target"]), row["kind"], row["method"], row.get("gap"),
                   row.get("failure"), row.get("assumptions"), row.get("extent"), row.get("revision"),
                   row.get("finding"), row.get("limitation"), row.get("next"), row.get("stage"),
                   row.get("pr"), row.get("sha256"), row.get("candidateSha256"), row.get("annotation"))
            key += tuple(row.get(k) for k in shared.OBSERVATIONS)
            if row["kind"] != "attempt" or not row.get("finding") or not row.get("revision"):
                key += (row["id"],)
            groups[key].append(row)
    output = []
    for rows in groups.values():
        rows.sort(key=priority, reverse=True)
        s = rows[0]
        if s["kind"] == "outcome" and (s["source"],s["pr"],s["latest"]["sha256"]) in receipts:
            continue
        output.append(dict(target=s["target"], method=s["method"], gap=s.get("gap") or s.get("failure"),
                           count=len(rows), ids=[r["id"] for r in rows], sample=s,
                           sources=[r["source"] for r in rows]))
    output.sort(key=lambda g: (shared.within(g["target"], target),
                shared.within(g["target"],target,"family"), priority(g["sample"])), reverse=True)
    if len(families) > 1:
        first, rest = {}, []
        for g in output:
            key = shared.problem(g["target"])
            if key in first:
                rest.append(g)
            else:
                first[key] = g
        return [*first.values(), *rest]
    return output


def select(groups, limit=3):
    chosen, deferred, targets, tests = [], [], set(), set()
    for group in groups:
        row = group["sample"]
        target, test = shared.identity(row["target"]), row.get("next")
        if target in targets or test and test in tests:
            deferred.append(group)
            continue
        chosen.append(group)
        targets.add(target)
        tests.add(test)
        if len(chosen) == limit:
            return chosen
    for group in deferred:
        test = group["sample"].get("next")
        if not test or test not in tests:
            chosen.append(group)
            tests.add(test)
        if len(chosen) == limit:
            break
    return chosen


def summary(db, target):
    groups = group(db, target)
    families = problems.members(db,target)
    buckets = defaultdict(list)
    for g in groups:
        family, branch = shared.identity(g["target"])
        buckets[".".join((family, *branch))].append(g)
    return dict(highlights=select(groups), targets=dict(sorted(buckets.items())),
                undated=sum(db.execute("SELECT count(*) FROM facts WHERE root=? AND "
                                   "json_extract(payload,'$.kind')='attempt' AND "
                                   "json_extract(payload,'$.date') IS NULL", (f,)).fetchone()[0] for f in families),
                stale=sum(db.execute("SELECT count(*) FROM editorial WHERE family=? AND state='stale'",
                                 (f,)).fetchone()[0] for f in families))
