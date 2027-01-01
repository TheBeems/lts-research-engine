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


def sensitive_claim(row, family):
    """Separate a hyphenated technical noun from an isolated credential prefix.

    Only mask the identical family segment in the verified target and source paths.
    Keep all free text, unknown keys and other path segments under the full filter.
    """
    noun = re.sub(r"(?<![a-z0-9])([a-z]{2,})sk-(?=[a-z]{3,}-[a-z]{3,}(?:-|$))",
                  r"\1sk.", family)
    if sensitive_json(noun):
        return True
    def identifier(text):
        return text.replace(family, noun)
    return sensitive_json(dict(row, target=identifier(row["target"]),
                               refs=[dict(r, path=identifier(r["path"])) for r in row["refs"]]))


def read(path, raw):
    match = PATH.fullmatch(path)
    check(match and len(raw) <= 524288 and digest(raw) == match[1], "Bad assessment digest.")
    data = parse(raw)
    fields(data, ("version", "family", "coverage", "claims"), ("replaces",))
    check(data["version"] == 2 and clean(data["family"])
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
        check(not sensitive_claim(row, data["family"]), "Sensitive assessment.")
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
    linked = None
    if event and not exact:
        linked = {k: event[k] for k in ("pr", "path", "head", "sha256", "github", "tracker", "at", "observed")
                  if k in event}
    return dict(review=row["review"], scope=row["scope"], separateFile=linked,
                credit=observed.get("credit"), points=observed.get("points"),
                tracker=event.get("tracker") if exact else None,
                formal=observed.get("lean") or "unknown",
                official=official or "unknown", checkpoint=card.get("verification") or card.get("stage") or "unknown",
                fileDigest=file_hash, revision=card.get("revision"),
                github=event.get("github") if exact else None)


def coverage(db, family):
    """Exclude generated pages and administrative session fields."""
    inputs = []
    for key, raw in db.execute("SELECT id,payload FROM facts WHERE root=? ORDER BY id", (family,)):
        data = parse(raw)
        if data.get("scope") != "mixed":
            inputs.append((key, {k: v for k, v in data.items()
                                  if k not in ("sources", "tokens", "profile", "extractor", "date")}))
    inputs.extend(db.execute("SELECT path,sha FROM assets WHERE family=? ORDER BY path", (family,)))
    inputs.extend(db.execute("SELECT DISTINCT path,state FROM editorial WHERE family=? ORDER BY path,state",
                             (family,)))
    return digest(canonical(inputs))


def drafts(db, family, tree, *, after="", batch=50):
    """Offline cursor. Never infer a review from a keyword or a declaration."""
    check(0 < batch <= 200 and (after == "" or HEX.fullmatch(after)), "Invalid draft cursor.")
    rows = db.execute("SELECT id,payload FROM facts WHERE root=? AND id>? ORDER BY id LIMIT ?",
                      (family, after, batch+1)).fetchall()
    results = []
    for key, raw in rows[:batch]:
        card = parse(raw)
        if card.get("scope") == "mixed":
            continue
        path = card["source"]
        seen = set()
        for literal in card.get("findings", []):
            claim = literal["finding"]
            if claim in seen or not clean(claim) or path not in tree:
                continue
            seen.add(claim)
            item = dict(target=card["target"], card=key, claim=claim, review="unknown", scope="unknown",
                        refs=[dict(path=path, blob=tree[path], passage=literal["passage"])])
            for source, field in (("method","method"), ("failure","failed"), ("failed","failed"), ("gap","open"),
                                  ("assumptions","assumptions"), ("extent","limit"), ("survives","survives")):
                if clean(card.get(source)):
                    item[field] = card[source]
            if not sensitive_claim(item, family):
                results.append(item)
    return dict(drafts=results, inspected=min(len(rows), batch),
                resume=rows[batch-1][0] if len(rows)>batch else None)


def prepare(db, tree, family, claims, replaces=None):
    base = problems.folder(family, problems.layout(tree))
    doc = dict(version=2, family=family, coverage=coverage(db, family), claims=claims)
    if replaces:
        doc.update(replaces=replaces)
    raw = canonical(doc) + b"\n"
    path = base + "/assessments/" + digest(raw) + ".json"
    read(path, raw)
    check(all(verify(db, path, row, tree) for row in claims), "Stale or mismatched claim.")
    return {path: raw}
