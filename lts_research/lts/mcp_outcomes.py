"""Record bounded lead observations from official tools against one existing receipt."""

import re

from lts_research.config import check, fields
from lts_research.lts.verification import UPSTREAM


def observe(item, previous, event, excluded):
    fields(event, ("tool", "pr", "head", "target", "path"), ("verdict", "merge", "credit", "points"))
    method = event["tool"]
    check(method not in excluded, "Tool disabled.")
    pr = event["pr"]
    head = event["head"]
    receipt = item["receipt"]
    prefix = "https://github.com/" + UPSTREAM + "/pull/"
    check(type(pr) is int and pr > 0 and re.findall(re.escape(prefix)+r"([1-9]\d*)\b", receipt) == [str(pr)]
          and isinstance(head, str) and re.fullmatch("[a-f0-9]{40}", head)
          and re.findall(r"\b[a-f0-9]{40}\b", receipt) == [head], "Unmatched or ambiguous receipt.")
    target = item["target"]
    path = event["path"]
    from lts_research.evaluation.desk_observer import is_statement
    expected = (f"statements/{re.escape(target)}" if is_statement(item) else
                rf"(?:proofs/{re.escape(target)}|reductions/{re.escape(target)}\.R[1-9][0-9]*)")
    check(event["target"] == target and isinstance(path, str) and re.fullmatch(expected+r"\.lean", path),
          "Wrong assignment or path.")
    scope = f"{prefix}{pr} {head} {path}"
    check(not previous or previous.get("evidence") == scope, "Reconcile existing evidence before import.")
    result = dict(previous, evidence=scope)
    changes = {k: event[k] for k in ("verdict", "merge", "credit", "points") if k in event}
    if method == "lts_problem_credit":
        check(changes.keys() <= {"credit", "points"} and event.get("credit") in ("awarded", "denied"),
              "Expected explicit contributor credit.")
        if "points" in event:
            check(event["credit"] == "awarded" and type(event["points"]) is int and event["points"] >= 0,
                  "Expected awarded whole points.")
    else:
        check(method in ("lts_track", "lts_submission_status", "lts_my_submissions") and changes
              and changes.keys() <= {"verdict", "merge"}, "Unsupported observation.")
        if "verdict" in changes:
            check(changes["verdict"] in ("pending", "accepted", "rejected"), "Unknown file verdict.")
        if "merge" in changes:
            check(changes["merge"] == "merged", "Expected explicit merge evidence.")
    for key, value in changes.items():
        check(key not in previous or previous[key] == value or (key == "verdict" and previous[key] == "pending"),
              "Conflicting or stale observation. Reconcile independently.")
        if result.get(key) != value:
            result[key] = value
            result[key+"Source"] = method
    return result


def identity(item):
    """Canonical receipt, assignment and submitted version, independent of display text."""
    receipt = item.get("receipt", "")
    prs = re.findall(r"https://github\.com/([\w.-]+/[\w.-]+)/pull/([1-9]\d*)\b", receipt, re.I)
    heads = re.findall(r"\b[a-f0-9]{40}\b", receipt, re.I)
    if len(prs) == 1 and len(heads) <= 1:
        repo, pr = prs[0]
        receipt = f"{repo.lower()}#{pr}"
    # An optional local review must not split the same submitted head in a compact archive.
    reviewed = item.get("observation", {}).get("reviewedSha256")
    version = heads[0].lower() if len(heads) == 1 else reviewed or item.get("revision")
    return receipt, item.get("target"), item.get("path"), version


def manual(item, previous, verdict, reference, **facts):
    """Keep independent evidence per field, including a merge without a verdict."""
    check(not any(k.endswith("Source") for k in previous), "Keep the receipt-bound MCP stream separate.")
    for pattern in (r"https://github\.com/[\w.-]+/[\w.-]+/pull/[1-9]\d*\b", r"\b[a-f0-9]{40}\b"):
        saved = re.findall(pattern, item["receipt"], re.I)
        seen = re.findall(pattern, reference, re.I)
        check(not saved or not seen or saved == seen, "Different receipt or revision.")
    result = dict(previous)
    changes = {"merge" if verdict == "merged" else "verdict": verdict}
    changes.update({k: v for k, v in facts.items() if v is not None})
    if "points" in changes:
        check(changes["points"] >= 0 and changes.get("credit", result.get("credit")) != "denied",
              "Invalid points.")
    for key, value in changes.items():
        check(key not in previous or previous[key] == value or
              (key == "verdict" and previous[key] not in ("accepted", "rejected")),
              "Conflicting result. Reconcile the exact version.")
        result[key] = value
        result[key+"Evidence"] = reference
    if verdict != "merged" or "evidence" not in result:
        result["evidence"] = reference
    return result
