"""Optional, immutable editorial readings. Never issue an official verdict."""
import re
from lts_research.config import check, fields, parse
from lts_research.ledger import canonical, digest
from . import problems, shared
from .dot_vault import sensitive_json

PATH = re.compile(problems.ROOT.pattern + r"/assessments/([0-9a-f]{64})\.json")
HEX = re.compile(r"[0-9a-f]{64}")
DETAIL = ("method", "assumptions", "limit", "failed", "survives", "open", "test")
REVIEWS = ("unknown", "reported", "written", "objection", "refuted")
SCOPES = ("example", "range", "conditional", "helper", "reduction", "original",
          "screening", "historical", "unknown")


def clean(value, limit=1200):
    return isinstance(value, str) and 0 < len(value) <= limit and value.isprintable()


def read(path, raw):
    match = PATH.fullmatch(path)
    check(match and len(raw) <= 524288 and digest(raw) == match[1], "Bad assessment digest.")
    data = parse(raw)
    fields(data, ("version", "family", "coverage", "claims"), ("replaces",))
    check(data["version"] == 2 and not sensitive_json(data) and clean(data["family"])
          and isinstance(data["coverage"], str) and HEX.fullmatch(data["coverage"])
          and isinstance(data["claims"], list) and 0 < len(data["claims"]) <= 200,
          "Unsupported assessment.")
    if "replaces" in data:
        check(isinstance(data["replaces"], str) and HEX.fullmatch(data["replaces"]),
              "Invalid predecessor.")
    for row in data["claims"]:
        fields(row, ("target", "card", "claim", "review", "scope", "refs"), DETAIL)
        check(all(clean(v) for k,v in row.items() if k != "refs")
              and HEX.fullmatch(row["card"]) and shared.problem(row["target"]) == data["family"]
              and row["review"] in REVIEWS and row["scope"] in SCOPES
              and isinstance(row["refs"], list) and 0 < len(row["refs"]) <= 24, "Invalid claim.")
        for ref in row["refs"]:
            fields(ref, ("path", "blob", "passage"))
            check(all(clean(x, 500) for x in ref.values()) and re.fullmatch("[0-9a-f]{40}", ref["blob"])
                  and re.fullmatch(r"[A-Za-z0-9._+/-]+", ref["path"])
                  and ".." not in ref["path"].split("/") and
                  (ref["path"].startswith(problems.base(path)+"/") or problems.SESSION.fullmatch(ref["path"])),
                  "Invalid claim reference.")
    return data


def verify(db, path, row, tree):
    record = db.execute("SELECT target,path FROM facts WHERE id=?", (row["card"],)).fetchone()
    return bool(record and shared.within(record[0], row["target"])
                and record[1] in {r["path"] for r in row["refs"]}
                and all(tree.get(r["path"]) == r["blob"] for r in row["refs"])
                and (problems.base(record[1]) == problems.base(path) or problems.SESSION.fullmatch(record[1])))


def identity(row):
    return digest(canonical([row["target"], row["card"], row["claim"], row["refs"]]))


def status(card, row):
    """Retain historical observations without applying another file's outcome."""
    event = card.get("latest") or {}
    exact = (card.get("sameBytes") is True and event.get("sha256")
             and card.get("candidateSha256") == event["sha256"]
             and shared.within(event["path"], row["target"]))
    contribution = card["kind"] == "contribution" and card.get("sha256")
    observed = event.get("observed", {}) if exact else {}
    official = card.get("official") if contribution else observed.get("verdict")
    if official == "merged":
        official = None
    file_hash = event["sha256"] if exact else card.get("sha256") if contribution else None
    return dict(review=row["review"], scope=row["scope"],
                formal=observed.get("lean") or "unknown",
                official=official or "unknown", checkpoint=card.get("verification") or card.get("stage") or "unknown",
                fileDigest=file_hash, revision=card.get("revision"),
                github=event.get("github") if exact else None)
