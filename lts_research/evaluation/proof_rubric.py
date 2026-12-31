"""Evidence-based per-obligation method assessment. No automated recommendations."""
from collections import Counter

from lts_research.config import check, fields, fingerprint
from lts_research.skills.desk_skills import NAMES
from lts_research.research.proof_graph import bindings
from lts_research.research.proof_map import ident, note, sha

CHECKS = {
    "lts-witness-preservation": "Exhibit the legal map back to the requested witness and retained information.",
    "lts-arithmetic-tensor": "Identify shared labels, compatibility, legal repair and remaining defect.",
    "reference-gln": "Locate the exact shared interface and justify the local-to-global step.",
    "reference-cfsg": "Pin a declaration and its assumptions, family coverage and exceptional cases.",
    "lts-normal-series": "Verify the extension and transport through the factors.",
    "lts-sylow-hall-analysis": "Verify index, prime, normalizer and inheritance conditions.",
    "lts-coset-witness-lifting": "Lift to a legal witness and verify stabilizer constraints.",
    "method-strategist": "Show which gap changed the method decision and the rejected alternative.",
    "lts-lean-formalization": "Check the original target, imports, assumptions and exact verifier result.",
}
STAGES = ("recognized", "selected", "performed", "correct", "useful")
METHODS = sorted(set(NAMES) | CHECKS.keys())


def rubric():
    return dict(methods=METHODS, checks=CHECKS, stages=STAGES, rubricVersion=1)


def score(row):
    if row["applicable"] is not True:
        return None
    if row["performed"] is True:
        if row["correct"] is None:
            return None
        if not row["correct"]:
            return 3
        return None if row["useful"] is None else 4+int(row["useful"])
    if row["performed"] is None:
        return None
    if row["selected"] is True:
        return 2
    if row["selected"] is None or row["recognized"] is None:
        return None
    return int(row["recognized"])


def validate(row):
    fields(row, ("method", "actor", "reviewer", "applicable", *STAGES, "mode",
                 "evidence", "reason", "effect"))
    check(row["method"] in METHODS and ident(row["actor"]) != ident(row["reviewer"]),
          "Choose a registered method and an independent reviewer.")
    for k in ("applicable", *STAGES):
        check(row[k] is None or type(row[k]) is bool, "Use true, false or null.")
    check(row["mode"] in ("explicit", "implicit", "absent", "unknown"), "Unknown application mode.")
    if row["applicable"] is not True:
        check(all(row[k] is None for k in STAGES), "Do not score inapplicable or unknown opportunities.")
    if row["mode"] in ("explicit", "implicit"):
        check(row["performed"] is True, "Supply evidence of execution.")
    else:
        check(row["performed"] is (False if row["mode"] == "absent" else None), "Inconsistent execution.")
    if row["performed"] is not True:
        check(row["correct"] is None, "Assess correctness only after execution.")
    if row["correct"] is not True:
        check(row["useful"] is None, "Separate mistakes from valid contributions.")
    if row["selected"] is True:
        check(row["recognized"] is True, "Explicit selection requires recognition.")
    sha(row["evidence"])
    note(row["reason"])
    note(row["effect"])
    return dict(**row, score=score(row), rubric=1)


def record(state, data):
    fields(data, ("id", "binding", "assessment"))
    key = ident(data["id"])
    check(bindings(state).get(key) == sha(data["binding"]), "Changed obligation.")
    row = validate(data["assessment"])
    index = fingerprint([data["binding"], row["actor"], row["method"], row["reviewer"]])
    rows = state.setdefault("ratings", {})
    check(index not in rows, "Duplicate assessment of the same opportunity.")
    rows[index] = dict(**row, id=key, binding=data["binding"])


def ratings(state):
    scopes = bindings(state)
    all_rows = state.get("ratings", {})
    rows = [r for r in all_rows.values() if scopes.get(r["id"]) == r["binding"]]
    def counts(items):
        eligible = [r for r in items if r["applicable"] is True]
        return dict(reviews=len(items), applicable=len(eligible),
                    inapplicable=sum(r["applicable"] is False for r in items),
                    unknown=sum(r["applicable"] is None for r in items),
                    unscored=sum(r["score"] is None for r in eligible),
                    scores=dict(Counter(str(r["score"]) for r in eligible if r["score"] is not None)),
                    modes=dict(Counter(r["mode"] for r in eligible)),
                    stages={k: dict(yes=sum(r[k] is True for r in eligible),
                                    measured=sum(r[k] is not None for r in eligible)) for k in STAGES})
    return dict(total=counts(rows), stale=len(all_rows)-len(rows), applied=False,
                byMethod={key: counts([r for r in rows if r["method"] == key])
                          for key in sorted({r["method"] for r in rows})})
