"""Versioned advisory views over pinned public sources. No retrieval or execution."""
import re

from lts_research.config import check, fields

REPOS = {"AxiomMath/CFSG", "AxiomMath/CFSG-applications", "theblobinc/Witness-State-Theory",
         "openai/math", "constantterm/gln", "waltonfuture/Riemann-8K"}
STATUSES = {"conditional", "unconditional", "external-formal-claim", "external-analytic-claim",
            "external-computational", "external-open", "external-refuted", "manuscript"}
DETAILS = ("hypotheses", "conclusion", "mechanism", "applicability", "failureCases",
           "transferObligations")


def card(repository, revision, path, *, status, declaration=None, signature=None,
         lean=None, blob=None, **details):
    check(repository in REPOS and status in STATUSES, "Unknown source or evidence status.")
    for pin in [revision] + ([blob] if blob is not None else []):
        check(isinstance(pin, str) and re.fullmatch("[0-9a-f]{40}", pin), "Pin an exact source.")
    check(isinstance(path, str) and len(path) <= 500 and
          all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part) for part in path.split("/")),
          "Invalid relative source path.")
    fields(details, (), DETAILS)
    for value in (declaration, signature, lean, *details.values()):
        check(value is None or (isinstance(value, str) and value.strip() and len(value) <= 6000),
              "Invalid theorem detail.")
    check(not signature or declaration, "A signature requires its declaration.")
    check(lean is None or re.fullmatch(r"4\.\d+\.\d+", lean), "Invalid Lean version.")
    check(status not in ("unconditional", "conditional") or
          (declaration and path.endswith(".lean")), "Missing formal declaration.")
    return dict(version=1, source=dict(repository=repository, revision=revision, path=path, blob=blob),
                declaration=declaration, signature=signature, evidenceStatus=status,
                compatibility=dict(lean=lean, importApproved=False),
                verified=False, reviewRequired=True, **(dict.fromkeys(DETAILS) | details))


def knowledge(name):
    from pathlib import Path
    from lts_research.config import parse
    return parse(((Path(__file__).parent.parent / "templates") / "knowledge" / (name + ".json")).read_bytes())


def cfsg(row, ref):
    """Check the excerpt identity separately from the search result."""
    from lts_research.skills.cfsg_sources import catalogue
    check(ref in row["sources"], "Unrelated CFSG source.")
    info = knowledge("cfsg")[row["id"]]
    item = info["declarations"].get(ref["symbol"])
    repo = catalogue()["repositories"][ref["repo"]]
    check(item and all(ref[key] == item[key] for key in
                       ("repo", "revision", "path", "blob", "symbol", "status")) and
          repo["name"] == ref["repository"] and repo["lean"] == ref["lean"] and
          repo["revision"] == ref["revision"], "Stale CFSG excerpt.")
    signature = item["signature"]
    scope = "Check every binder and the upstream definitions."
    if item["section"]:
        scope += " Section context to inspect " + item["section"] + "."
    if ref["status"] == "conditional":
        scope += " Supply all corpus assumptions independently."
    if not signature.startswith("theorem "):
        scope += " Class field assumed via [Schreier]."
    if ref["symbol"].endswith(".cosetStatement"):
        scope += " Inspect CosetStatement at the same revision."
    else:
        scope += " Family context only. " + row["hypotheses"]
    return card(ref["repository"], ref["revision"], ref["path"], blob=ref["blob"],
                status=ref["status"], declaration=ref["symbol"], lean=ref["lean"],
                signature=signature, hypotheses=scope, conclusion=item["conclusion"],
                mechanism=info["mechanism"], applicability=info["applicability"],
                failureCases=info["failureCases"], transferObligations=row["limits"])


def collatz(row, revision):
    from lts_research.skills.wst_sources import REPO, LAB
    return card(REPO, revision, LAB + "/" + row["path"], status=row["status"],
                conclusion=row["summary"])


def paper(path, revision, **details):
    check(path.startswith("preprints/") and path.endswith(".pdf"), "Expected a paper.")
    return card("openai/math", revision, path, status="manuscript", **details)


def structural(row):
    from lts_research.skills.structural_sources import catalogue
    item = next((item for item in catalogue() if item["id"] == row["id"]), None)
    check(item is not None, "Unknown structural atlas entry.")
    return dict(item["card"], id=item["id"])
