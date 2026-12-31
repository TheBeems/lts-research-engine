"""Prospective, stratified and immutable local assignments. No automatic training."""
from collections import Counter

from lts_research.config import check, fields, fingerprint
from lts_research.research.proof_map import ident, note, sha, statement
from lts_research.evaluation.proof_pilot import positive
from lts_research.memory.shared import identity

ARMS = ("control", "candidate")
ENDPOINTS = ("reviewed-gap", "verified-root", "correct-method")


def root_id(target):
    key = identity(note(target).strip())[0]
    check(key, "Missing canonical root.")
    return fingerprint(key)


def register(data, *, minimum=5):
    fields(data, ("seed", "controls", "strata", "seen", "primary", "contrast", "pairs"))
    sha(data["seed"])
    check(data["primary"] in ENDPOINTS, "Freeze one primary outcome.")
    controls = data["controls"]
    fields(controls, ("configuration", "maxTokens", "maxSeconds", "intake", "lead", "reviewer"))
    sha(controls["configuration"])
    sha(controls["intake"])
    positive(controls["maxTokens"])
    positive(controls["maxSeconds"])
    check(ident(controls["lead"]) != ident(controls["reviewer"]), "Reserve independent review.")
    check(minimum <= positive(data["pairs"]) <= 500, "Invalid matched pair count.")
    strata = data["strata"]
    check(isinstance(strata, dict) and strata, "Declare strata in advance.")
    for name, spec in strata.items():
        ident(name)
        fields(spec, ("family", "task", "gap", "difficulty"))
        for value in spec.values():
            note(value)
        check(spec["difficulty"] in ("A", "B", "C"), "Choose difficulty A, B or C.")
    check(len({fingerprint(s) for s in strata.values()}) == len(strata), "Duplicate stratum.")
    check(isinstance(data["seen"], list), "Provide the historical root list.")
    known = sorted({root_id(t) for t in data["seen"]})
    contrast = data["contrast"]
    fields(contrast, ("factor", *ARMS))
    ident(contrast["factor"])
    check(ident(contrast["control"]) != ident(contrast["candidate"]), "Contrast one factor.")
    protocol = dict(data, seen=known)
    return dict(schema=1, kind="prospective", protocol=protocol, digest=fingerprint(protocol),
                assignments={}, observations={})


def enroll(state, data):
    protocol = state["protocol"]
    required = ("question", "stratum", "round", "intake", "fresh")
    if "test" in protocol:
        from lts_research.evaluation.proof_contrasts import intake
        fields(data, (*required, "context"))
        intake(protocol, data["context"])
    else:
        fields(data, required)
    statement(data["question"])
    key = root_id(data["question"]["target"])
    ident(data["round"])
    sha(data["intake"])
    group = ident(data["stratum"])
    check(group in protocol["strata"] and data["fresh"] is True and key not in protocol["seen"],
          "Require an unseen eligible root in a prespecified stratum.")
    rows = state["assignments"]
    check(key not in rows and len(rows) < 2*protocol["pairs"], "Repeated root or cohort full.")
    counts = Counter(r["stratum"] for r in rows.values())
    # Leave enough slots to finish every open pair, even with many sparse strata.
    check(counts[group] % 2 or len(rows)+sum(n % 2 for n in counts.values())+2 <= 2*protocol["pairs"],
          "Finish an open pair in the same stratum.")
    pair, index = divmod(counts[group], 2)
    block = fingerprint([protocol["seed"], group, pair])
    arm = ARMS[index ^ (int(block[-1], 16) % 2)]
    row = dict(**data, arm=arm, block=block, treatment=protocol["contrast"][arm])
    rows[key] = dict(**row, assignment=fingerprint([state["digest"], row]))


def observe(state, data):
    required = ("target", "assignment", "controls", "treatment", "seconds", "tokens",
                "reviewer", "evidence", "success", "deviation")
    preset = "test" in state["protocol"]
    fields(data, (*required, "delivery") if preset else required)
    key = root_id(data["target"])
    row = state["assignments"][key]
    controls = state["protocol"]["controls"]
    check(row["question"]["target"] == data["target"] and row["assignment"] == data["assignment"]
          and key not in state["observations"], "Unknown or already recorded assignment.")
    check(data["treatment"] == row["treatment"], "No arm switching.")
    check(data["success"] is None or type(data["success"]) is bool, "Supply a measured outcome or null.")
    if data["deviation"] is not None:
        note(data["deviation"])
    reasons = []
    if preset:
        from lts_research.evaluation.proof_contrasts import matched
        if not matched(state["protocol"], row, data["delivery"]):
            reasons.append("delivery")
    if sha(data["controls"]) != fingerprint(controls):
        reasons.append("controls")
    for name, limit in (("seconds", "maxSeconds"), ("tokens", "maxTokens")):
        value = data[name]
        check(value is None or type(value) is int and value >= 0, "Invalid measurement.")
        if value is None or value > controls[limit]:
            reasons.append(name)
    if data["reviewer"] is not None:
        ident(data["reviewer"])
    if data["evidence"] is not None:
        sha(data["evidence"])
    if data["reviewer"] != controls["reviewer"] or data["evidence"] is None or data["success"] is None:
        reasons.append("unverified")
    if data["deviation"] is not None:
        reasons.append("deviation")
    state["observations"][key] = dict(**data, exclusions=reasons)


def summary(state):
    observations = state["observations"]
    rows = state["assignments"]
    usable = {k for k, v in observations.items() if not v["exclusions"]}
    blocks = Counter(rows[k]["block"] for k in usable)
    matched = {k for k in usable if blocks[rows[k]["block"]] == 2}
    arms = {}
    for arm in ARMS:
        keys = {k for k, row in rows.items() if row["arm"] == arm}
        pairs = keys & matched
        arms[arm] = dict(assigned=len(keys), usable=len(keys & usable), matched=len(pairs),
                         successes=sum(observations[k]["success"] for k in pairs),
                         rounds=len({rows[k]["round"] for k in pairs}),
                         tokens=sum(observations[k]["tokens"] for k in pairs) if pairs else None,
                         seconds=sum(observations[k]["seconds"] for k in pairs) if pairs else None)
    report = dict(arms=arms, enrolled=len(rows), pending=len(rows)-len(observations),
                excluded=len(observations)-len(usable), matchedPairs=len(matched)//2,
                unmatched=len(usable)-len(matched), complete=len(observations) == 2*state["protocol"]["pairs"],
                applied=False, promoted=False)
    if "test" in state["protocol"]:
        from lts_research.evaluation.proof_contrasts import readiness
        report.update(readiness(state, report))
    return report


def reserve(db, targets):
    """Prevent prospective overlap across study IDs, including previous replay samples."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='allocated_roots'").fetchone():
        from lts_research.research.proof_map import read
        db.execute("CREATE TABLE allocated_roots(root TEXT PRIMARY KEY)")
        for (name,) in db.execute("SELECT name FROM snapshots WHERE version=1 AND action='sample'"):
            for case in read(db, name, 1)["cases"].values():
                db.execute("INSERT OR IGNORE INTO allocated_roots VALUES(?)",
                           (root_id(case["question"]["target"]),))
    for target in targets:
        key = root_id(target)
        check(not db.execute("SELECT 1 FROM allocated_roots WHERE root=?", (key,)).fetchone(),
              "Root already included in this project.")
        db.execute("INSERT INTO allocated_roots VALUES(?)", (key,))
