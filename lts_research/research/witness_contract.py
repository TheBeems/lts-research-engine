"""Optional, private, declared mathematical evidence; never a proof verdict."""
import re

from lts_research.config import check, fields
from lts_research.ledger import canonical

LIMIT = 12 * 1024
RANGES = ("boolean", "finite", "unbounded", "unknown")
STATUSES = ("open", "proved", "analytic", "bounded-verified", "empirical", "conjectured", "refuted")


def text(value):
    from lts_research.research.research_notes import safe
    check(len(safe(value)) <= 600 and value.isprintable(), "Use short, sanitized witness descriptions.")


def rows(value, required, *, optional=()):
    check(isinstance(value, list) and 0 < len(value) <= 24, "Use a bounded witness contract list.")
    for row in value:
        fields(row, required, optional)
        for item in row.values():
            text(item)


def validate_obstructions(contract):
    """Explicit scope assertions, never classifications inferred from prose."""
    obstructions = contract.get("obstructions", [])
    check(isinstance(obstructions, list) and len(obstructions) <= 8, "Use a bounded obstruction atlas.")
    seen = set()
    for row in obstructions:
        fields(row, ("kind", "obligation", "scope", "assumptions", "remaining"))
        check(row["kind"] in ("method-refuted", "family-impossible", "unresolved"),
              "Distinguish a failed approach, impossible family and unresolved frontier.")
        text(row["obligation"])
        text(row["scope"])
        for key in ("assumptions", "remaining"):
            entries = row[key]
            check(isinstance(entries, list) and len(entries) <= 8, "Use bounded obstruction premises.")
            for value in entries:
                text(value)
            check(len(set(entries)) == len(entries), "Duplicate obstruction premise.")
        obligations = [r for r in contract["proofObligations"] if r["claim"] == row["obligation"]]
        check(len(obligations) == 1, "Reference one exact declared proof obligation.")
        status = obligations[0]["status"]
        if row["kind"] == "method-refuted":
            check(status == "refuted", "A failed method requires its refuted obligation.")
        elif row["kind"] == "family-impossible":
            check(status == "proved" and all(k in contract for k in ("sourceSha256", "resultSha256")),
                  "A declared impossible family requires its proved obligation and exact source/result references.")
        else:
            check(status not in ("proved", "refuted"), "Keep resolved obligations separate from open frontiers.")
        key = (row["kind"], row["obligation"], row["scope"])
        check(key not in seen, "Duplicate obstruction.")
        seen.add(key)


def validate(contract):
    """Validate the record, not its mathematical assertions or their provenance."""
    extended = isinstance(contract, dict) and contract.get("version") == 2
    context = ("consumer", "sideInformation", "equivalence", "horizon") if extended else ()
    if extended and contract.get("horizon") == "unbounded":
        context += ("bridgeClaim",)
    fields(contract, ("version", "witnessSpace", "observations", "transformations",
                     "proofObligations", "scope", *context),
           ("sourceSha256", "resultSha256", *(("obstructions",) if extended else ())))
    check(type(contract["version"]) is int and contract["version"] in (1, 2),
          "Unknown witness contract version.")
    fields(contract["witnessSpace"], ("type", "domain"))
    for value in contract["witnessSpace"].values():
        text(value)
    text(contract["scope"])
    rows(contract["observations"], ("name", "definition", "range", "rangeEvidence"))
    edges = ("direction", "dependsOn", "interface") if extended else ()
    rows(contract["transformations"], ("name", "kind", "rule", "guard", "loss", *edges))
    rows(contract["proofObligations"], ("claim", "status", "evidence"))
    if extended:
        for key in context:
            text(contract[key])
        check(contract["horizon"] in ("single", "bounded", "unbounded"), "Unknown horizon.")
        prior = {"input"}
        for step in contract["transformations"]:
            check(step["name"] != "input" and step["dependsOn"] in prior,
                  "Reference the input or an earlier transformation.")
            prior.add(step["name"])
            directions = ("both",) if step["kind"] == "equivalence" else ("forward", "backward")
            check(step["direction"] in directions, "Declare the implication direction.")
        if contract["horizon"] == "unbounded":
            bridge = [r for r in contract["proofObligations"] if r["claim"] == contract["bridgeClaim"]]
            check(len(bridge) == 1 and bridge[0]["status"] != "bounded-verified",
                  "Record the unbounded bridge, even if open.")
    check(all(row["range"] in RANGES for row in contract["observations"]),
          "Unknown observation range.")
    check(all(row["kind"] in ("equivalence", "reduction") for row in contract["transformations"]),
          "Distinguish equivalences and reductions.")
    statuses = STATUSES + (("conditional", "imported") if extended else ())
    check(all(row["status"] in statuses for row in contract["proofObligations"]),
          "Unknown declared evidence class.")
    for key in ("observations", "transformations"):
        names = [row["name"] for row in contract[key]]
        check(len(set(names)) == len(names), "Duplicate witness name.")
    for key in ("sourceSha256", "resultSha256"):
        if key in contract:
            check(isinstance(contract[key], str) and re.fullmatch("[0-9a-f]{64}", contract[key]),
                  "Use an exact SHA-256 reference, or leave it unknown.")
    if extended:
        validate_obstructions(contract)
    check(len(canonical(contract)) <= LIMIT, "Witness contract too large.")
    return contract
