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
    fields(contract, ("version", "witnessSpace", "observations", "transformations",
                     "proofObligations", "scope"), ("sourceSha256", "resultSha256"))
    check(type(contract["version"]) is int and contract["version"] == 1,
          "Unknown witness contract version.")
    fields(contract["witnessSpace"], ("type", "domain"))
    for value in contract["witnessSpace"].values():
        text(value)
    text(contract["scope"])
    rows(contract["observations"], ("name", "definition", "range", "rangeEvidence"))
    rows(contract["transformations"], ("name", "kind", "rule", "guard", "loss"))
    rows(contract["proofObligations"], ("claim", "status", "evidence"))
    check(all(row["range"] in RANGES for row in contract["observations"]),
          "Unknown observation range.")
    check(all(row["kind"] in ("equivalence", "reduction") for row in contract["transformations"]),
          "Distinguish equivalences and reductions.")
    check(all(row["status"] in STATUSES for row in contract["proofObligations"]),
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
