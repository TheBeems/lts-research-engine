"""Optional, private, declared mathematical evidence; never a proof verdict."""
import re

from .config import check, fields
from .ledger import canonical

LIMIT = 12 * 1024
RANGES = ("boolean", "finite", "unbounded", "unknown")
STATUSES = ("open", "proved", "analytic", "bounded-verified", "empirical", "conjectured", "refuted")


def text(value):
    from .research_notes import safe
    check(len(safe(value)) <= 600 and value.isprintable(), "Use short, sanitized witness descriptions.")


def rows(value, required, *, optional=()):
    check(isinstance(value, list) and 0 < len(value) <= 24, "Use a bounded witness contract list.")
    for row in value:
        fields(row, required, optional)
        for item in row.values():
            text(item)


def validate(contract):
    """Validate the record, not its mathematical assertions or their provenance."""
    extended = isinstance(contract, dict) and contract.get("version") == 2
    context = ("consumer", "sideInformation", "equivalence", "horizon") if extended else ()
    if extended and contract.get("horizon") == "unbounded":
        context += ("bridgeClaim",)
    fields(contract, ("version", "witnessSpace", "observations", "transformations",
                     "proofObligations", "scope", *context), ("sourceSha256", "resultSha256"))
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
    check(len(canonical(contract)) <= LIMIT, "Witness contract too large.")
    return contract
