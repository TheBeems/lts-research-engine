"""Optional, descriptive proof-obligation observations. No new decisions or gates."""
from collections import Counter
import re

from lts_research.config import check, fields
from lts_research.memory import shared

CLASSES = ("bounded-example", "general-proof", "reduction", "counterexample",
           "stronger-bound", "witness-preservation", "ruled-out-approach", "obstruction")
SHA = re.compile(r"[a-f0-9]{64}")


def validate(value, evidence, seconds=None):
    """None or omission is unknown; an empty closed list means observed zero."""
    if value is None:
        return None
    fields(value, ("routeSha256", "firstMissingBefore", "firstMissingAfter", "closed",
                   "evidenceClass", "scopeSha256", "evidenceSha256"), ("researchSeconds",))
    def sha(x):
        return isinstance(x, str) and SHA.fullmatch(x) is not None
    for k in ("routeSha256", "firstMissingBefore", "evidenceSha256", "scopeSha256"):
        check(sha(value[k]), "Use exact private proof-obligation and evidence digests.")
    check(value["firstMissingAfter"] is None or sha(value["firstMissingAfter"]),
          "Unknown first missing link; omit the observation if unmeasured.")
    closed = value["closed"]
    check(isinstance(closed, list) and len(closed) <= 64 and all(sha(x) for x in closed)
          and len(set(closed)) == len(closed), "Use distinct explicitly closed obligations.")
    check(value["firstMissingAfter"] not in closed and
          (value["firstMissingAfter"] is not None or value["firstMissingBefore"] in closed),
          "The remaining first link cannot be closed; completion must close the starting link.")
    check(value["evidenceClass"] in CLASSES and value["evidenceSha256"] in evidence,
          "Pin actual selected research evidence and its class.")
    if "researchSeconds" in value:
        n = value["researchSeconds"]
        check(n is None or type(n) is int and type(seconds) is int and 0 <= n <= seconds,
              "Proof research time must be measured within the recorded duration.")
    return value


def sample(*, round_id, target, revision, comparable, progress, seconds, reviewed=False, started=None, ended=None):
    """A caller supplies actual or unknown measurements, never inferred closure."""
    return dict(round=round_id, target=target, revision=revision, comparable=comparable,
                progress=progress, researchSeconds=seconds, reviewed=reviewed, started=started, ended=ended)


def metrics(samples):
    recorded = [s for s in samples if s["progress"] is not None]
    def obligations(rows):
        return {(shared.identity(s["target"]), s["progress"]["routeSha256"], x)
                for s in rows for x in s["progress"]["closed"]}
    seconds = [s["researchSeconds"] for s in recorded]
    return dict(observed=len(recorded), missing=len(samples)-len(recorded),
                byEvidenceClass=dict(Counter(s["progress"]["evidenceClass"] for s in recorded)),
                reportedClosed=len(obligations(recorded)) if recorded else None,
                closedByEvidenceClass={k: len(obligations([s for s in recorded if s["progress"]["evidenceClass"] == k]))
                                       for k in CLASSES if any(s["progress"]["evidenceClass"] == k for s in recorded)},
                reviewedEvidenceClosed=len(obligations([s for s in recorded if s["reviewed"]]))
                if any(s["reviewed"] for s in recorded) else None,
                researchSeconds=sum(seconds) if seconds and None not in seconds else None,
                knownResearch=len([n for n in seconds if n is not None]), applied=False)


def switch_advice(samples, target, revision):
    """Two latest distinct comparable rounds, not a global performance ranking.

    Missing/changed observations interrupt a streak. Positive or different
    evidence is not stagnation. The advice never dispatches or stops a route.
    """
    matching = [s for s in samples if shared.within(s["target"], target)
                and s["revision"] == revision]
    recent = matching[-2:]
    if len(recent) != 2 or recent[0]["round"] == recent[1]["round"]:
        return None
    a, b = recent
    if (a["ended"] is None or b["started"] is None or a["ended"] > b["started"]
            or a["comparable"] is None or a["comparable"] != b["comparable"]):
        return None
    for s in recent:
        p = s["progress"]
        if (p is None or s["researchSeconds"] is None or s["researchSeconds"] <= 0
                or p["evidenceClass"] != "bounded-example" or p["closed"]
                or p["firstMissingBefore"] != p["firstMissingAfter"]):
            return None
    x, y = a["progress"], b["progress"]
    if any(x[k] != y[k] for k in ("routeSha256", "firstMissingBefore", "scopeSha256")):
        return None
    return dict(action="consider-method-switch", reason="same bounded evidence and unchanged first missing link",
                rounds=[a["round"], b["round"]], routeSha256=x["routeSha256"],
                firstMissing=x["firstMissingBefore"], applied=False, automaticAbort=False)
