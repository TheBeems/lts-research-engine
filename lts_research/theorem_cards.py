"""Versioned advisory views over pinned public sources. No retrieval or execution."""
import re

from .config import check, fields

REPOS = {"AxiomMath/CFSG", "AxiomMath/CFSG-applications", "theblobinc/Witness-State-Theory",
         "openai/math"}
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


def cfsg(row, ref):
    """The status and version belong to one exact source, never the whole family."""
    check(ref in row["sources"], "Unrelated CFSG source.")
    return card(ref["repository"], ref["revision"], ref["path"], blob=ref["blob"],
                status=ref["status"], declaration=ref["symbol"], lean=ref["lean"],
                hypotheses=row["hypotheses"], conclusion=row["conclusion"],
                transferObligations=row["limits"])


def collatz(row, revision):
    from .wst_sources import REPO, LAB
    return card(REPO, revision, LAB + "/" + row["path"], status=row["status"],
                conclusion=row["summary"])


def paper(path, revision, **details):
    check(path.startswith("preprints/") and path.endswith(".pdf"), "Expected a paper.")
    return card("openai/math", revision, path, status="manuscript", **details)
