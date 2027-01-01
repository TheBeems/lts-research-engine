"""Build private assignment packets from reviewed desk evidence, without acquiring leases."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re

from lts_research.lts import file_witness
from lts_research.config import check
from lts_research.lts.desk import DEFAULT_WEIGHTS, recommend
from lts_research.skills.subjects import guide, contract


@dataclass(frozen=True)
class Procedure:
    routes: tuple
    checks: tuple
    skill: str
    methods: tuple
    required: tuple = ()


PROCEDURES = {
    "math": Procedure(tuple(DEFAULT_WEIGHTS), ("lean",), "lts-mathematical-research",
                      ("proof", "reduction", "formalization")),
    "physics": Procedure(("physics",), ("lean", "certificate"), "lts-physics",
                      ("symmetry", "dimensional analysis", "certified bounds"),
                      ("modelChecked", "unitsChecked")),
    "biology": Procedure(("biology",), ("certificate", "lean"), "lts-biology",
                      ("abstract model validation", "uncertainty analysis"),
                      ("safeModelOnly", "priorCompared", "notesChecked")),
    "cs": Procedure(("cs",), ("file", "lean"), "lts-computer-science",
                      ("invariant", "finite witness", "correctness proof"),
                      ("scopeChecked", "formatChecked")),
    "chemistry": Procedure(("chemistry",), ("lean",), "lts-chemistry",
                      ("graph invariant", "geometric symmetry"),
                      ("structureChecked", "statementChecked")),
    "neurology": Procedure(("exact",), ("lean",), "lts-neurology",
                      ("stability", "invariant region", "dynamical systems"),
                      ("modelOnly", "exactAssignment")),
}


def route_for(key, history=None, settings=None):
    if key == "math":
        return recommend(history or {}, tuple(DEFAULT_WEIGHTS),
                         adaptive=settings is None or settings["advice"] == "adaptive",
                         weights=settings["routes"] if settings else DEFAULT_WEIGHTS)["route"]
    return PROCEDURES[key].routes[0]


def identifier(value):
    check(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,180}", value)
          and ".." not in value, "Invalid identifier.")
    return value


def packet(key, assignment):
    spec = PROCEDURES[key]
    target = identifier(assignment["target"])
    route, verifier = assignment["route"], assignment["verifier"]
    check(assignment["subject"] == key and route in spec.routes and verifier in spec.checks,
          "Assignment does not match procedure.")
    check(assignment.get("released") is True and assignment.get("stop") is False,
          "Check release and STOP before proceeding.")
    check(all(assignment.get(flag) is True for flag in spec.required), "Missing subject checks.")
    path = assignment["path"]
    check(isinstance(path, str) and path and not PurePosixPath(path).is_absolute()
          and all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part) for part in path.split("/"))
          and (verifier != "lean" or path.endswith(".lean")), "Invalid assigned artifact.")
    artifact = assignment.get("artifactSha256")
    check(artifact is None or (isinstance(artifact, str) and re.fullmatch("[a-f0-9]{64}", artifact)),
          "Invalid artifact digest.")
    extra = {}
    if verifier == "file":
        extra["requiredFiles"] = list(file_witness.LIMITS)
    if "fileCheck" in assignment:
        check(verifier == "file", "File checks require a file assignment.")
        extra["fileCheck"] = file_witness.file_check(path, target, assignment["fileCheck"], artifact)
    return dict(**extra, artifactSha256=artifact, subject=key, target=target, route=route, guide=guide(key), contract=contract(key),
                path=path, verifier=verifier, skill=spec.skill, methods=spec.methods,
                revision=identifier(assignment["revision"]), status="review-required",
                verification="official-upstream-only", publicationAuthorized=False)


def review(plan, receipt):
    """Compare supplied evidence. This never issues an official verdict."""
    for key in ("subject", "target", "path", "revision", "verifier", "route"):
        check(plan[key] == receipt[key], "Different assignment or verifier.")
    check(plan.get("artifactSha256") and plan["artifactSha256"] == receipt.get("artifactSha256"),
          "Supply the same checked artifact digest.")
    if plan["verifier"] == "file":
        # A legacy single digest cannot identify the files the reviewer saw.
        for item in (plan, receipt):
            file_witness.file_check(item["path"], item["target"], item.get("fileCheck"),
                                    item["artifactSha256"])
        check(plan["fileCheck"] == receipt["fileCheck"], "Different package or record comparison.")
    check(identifier(receipt["reviewer"]).casefold() != identifier(receipt["solver"]).casefold(),
          "Independent review required.")
    check(receipt["approved"] is True and receipt["official"] is True
          and receipt["verdict"] == "accepted", "Unconfirmed outcome.")
    return dict(status="evidence-matches", reference=identifier(receipt["reference"]),
                publicationAuthorized=False)


def team(plan, capacity, transfer=False):
    check(type(capacity) is int and 2 <= capacity, "Reserve an independent reviewer.")
    method = {"lean": "lts-lean-formalization", "certificate": "lts-certified-computation",
              "file": "lts-file-witness"}[plan["verifier"]]
    roles = ["lead", "domain", "method", "solver"]
    workers = min(capacity, len(roles) + 1)
    slots = {role: index % (workers - 1) for index, role in enumerate(roles)}
    slots["reviewer"] = workers - 1
    skills = [plan["skill"], method, "lts-lean-review" if plan["verifier"] == "lean" else "lts-countercheck"]
    if transfer:
        skills.append("lts-interdisciplinary-review")
    return dict(slots=slots, skills=skills)


def handoff(data):
    a = data["assignment"]
    key = a["subject"]
    plan = packet(key, a)
    entry = data["registry"][key]
    check(entry["status"] in ("ready", "limited") and entry.get("digest")
          and entry["digest"] == data["reviewedDigest"] and not entry.get("pendingDigest"),
          "Review current subject procedure.")
    plan["team"] = team(plan, data["capacity"], data.get("transfer") is True)
    if "receipt" in data:
        plan["comparison"] = review(plan, data["receipt"])
    return plan
