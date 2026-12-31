"""Descriptive yield across completed rounds, including rounds with no submissions."""
import re

from lts_research.evaluation.comparison import evidence
from lts_research.config import check, fields
from lts_research.lts.targets import path_parts, text
from lts_research.lts.verification import positive


def outcomes(spec, as_of):
    fields(spec, ("cutoff", "rounds"))
    cutoff, rounds = spec["cutoff"], spec["rounds"]
    check(positive(cutoff) and cutoff <= as_of and isinstance(rounds, list) and rounds,
          "Expected completed rounds and a past cutoff.")
    ids, prs, awards, closed = set(), set(), set(), set()
    rows = []
    end = 0
    for item in rounds:
        fields(item, ("id", "started", "ended", "allowance", "tokens", "contributions"),
               ("duplicates", "corrections", "discardedTokens"))
        for key in ("duplicates", "corrections", "discardedTokens"):
            count = item.get(key)
            check(count is None or type(count) is int and count >= 0, "Invalid measured count.")
        if item.get("discardedTokens") is not None and type(item["tokens"]) is int:
            check(item["discardedTokens"] <= item["tokens"], "Discarded cost exceeds total.")
        name, start = text(item["id"]).strip(), item["started"]
        check(name not in ids and positive(start) and positive(item["ended"])
              and end <= start < item["ended"] <= cutoff, "Repeated, overlapping or unordered round.")
        ids.add(name)
        end = item["ended"]
        cost, tokens = item["allowance"], item["tokens"]
        check(cost is None or type(cost) in (int, float) and 0 <= cost <= 100, "Invalid allowance.")
        check(tokens is None or type(tokens) is int and 0 <= tokens <= 2**53, "Invalid tokens.")
        check(isinstance(item["contributions"], list), "Expected contributions.")
        for row in item["contributions"]:
            fields(row, ("root", "revision", "scope", "receipts"))
            parts = path_parts(row["root"])
            root = parts[1].casefold()
            check(len(parts) == 2 and not re.search(r"\.(r|h)\d+(\.|$)", root), "Expected root.")
            text(row["revision"])
            check(isinstance(row["scope"], dict), "Missing contribution scope.")
            result = evidence(dict(row, duplicate=False), start, cutoff, as_of)
            pr = row["scope"]["pr"]
            check(pr not in prs, "Use a single final head per PR.")
            prs.add(pr)
            if result["closure"]:
                closed.add(root)
            if result["points"]:
                if result["eligible"] and result["credited"]:
                    key = result["award"].strip()
                    check(key not in awards, "Repeated award receipt.")
                    awards.add(key)
                else:
                    result["points"] = None
            rows.append(result)

    def total(key):
        if all(r.get(key) is not None for r in rounds):
            return sum(r[key] for r in rounds)

    allowance, tokens = total("allowance"), total("tokens")
    pending = sum(r["points"] is None for r in rows)
    confirmed = sum(r["points"] or 0 for r in rows)
    points = None if pending else confirmed

    def rates(cost, scale=1):
        def rate(value):
            return value * scale / cost if cost and value is not None else None
        return dict(confirmedClosures=rate(len(closed)), confirmedPoints=rate(confirmed),
                    points=rate(points))

    accepted = sum(r["accepted"] for r in rows)
    return dict(acceptedPerPercentagePoint=accepted/allowance if allowance else None,
                acceptedPer100kTokens=accepted*100000/tokens if tokens else None,
                duplicates=total("duplicates"), corrections=total("corrections"),
                discardedTokens=total("discardedTokens"), changedSettings=False,
                cutoff=cutoff, rounds=len(rounds), submissions=len(prs),
                accepted=accepted, merged=sum(r["merged"] for r in rows),
                credited=sum(r["credited"] for r in rows), confirmedClosures=len(closed),
                confirmedPoints=confirmed, pendingAwards=pending, points=points,
                allowance=allowance, tokens=tokens, perPercentagePoint=rates(allowance),
                per100kTokens=rates(tokens, 100000), mode="descriptive-replay")
