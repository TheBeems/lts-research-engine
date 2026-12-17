"""Static research actions. Guidance is data and never grants runtime access."""
from dataclasses import dataclass

from .config import check, fields, fingerprint
from .ledger import digest
from .vault import strings

TEMPLATE = "2c0408a399f9380611f7f0c9a0436dd36676fb08"
LEAN4 = "3f913c66251b8712bb58e6ce83a453fa96e3f94f"
# Locally authored, reviewed reading cards for the pinned references in docs/evidence.md.
CARDS = {
    "template/research-triage": "Compare the exact root with earlier attempts. Identify a genuinely new implication.",
    "template/mathematical-research": "Compare two mechanisms. Predict a discriminating observation and stop on its falsifier.",
    "template/earlier-together-inside": "Find the first lost estimate. Move the comparison before the lossy operation.",
    "template/arithmetic-tensor-geometry": "Identify shared arithmetic constraints before bounding factors separately.",
    "template/finite-certificates": "Bound indices and their values separately. Check every tail and reproduce the coverage.",
    "template/proof-architecture": "Trace the implication from each leaf to the root and account for every sibling.",
    "template/lean-formalization": "Match imported names, implicit parameters and the exact declaration before drafting.",
    "template/research-progress": "Record the first break, evidence scope, surviving claim and next distinct test.",
    "lean4/draft": "Keep the declaration unchanged. Isolate the smallest missing helper and state its type.",
    "lean4/review": "Derive requirements before inspecting the draft. Check imports, assumptions and unresolved gaps.",
}


def card(skill):
    source = LEAN4 if skill.startswith("lean4/") else TEMPLATE
    return dict(skill=skill, revision=source, digest=fingerprint(CARDS[skill]), text=CARDS[skill],
                requires="pinned question", excludes="execution, installation and publication")


def select(permissions, role, skill, registry=CARDS):
    if not skill:
        return None
    check(skill in permissions["roles"].get(role, {}).get("skills", []), "Guide denied.")
    check(skill in CARDS and registry.get(skill) == CARDS[skill], "Unapproved reference.")
    return card(skill)


def obstruction(case):
    """First falsifying observation wins. Never infer facts from an absent field."""
    strings(case, ("route", "rival", "prediction", "test", "stop", "survives"),
            ("unboundedValues", "refutedHelper", "lostAssumption", "openSibling",
             "missingImport", "timeoutCount"))
    check(case["route"].strip().casefold() != case["rival"].strip().casefold(), "Choose a rival.")
    attempts = case.get("timeoutCount", 0)
    check(type(attempts) is int and attempts >= 0, "Invalid timeout count.")
    tests = {
        "lostAssumption": "Recover the hypothesis or test the weakened statement without it",
        "refutedHelper": "Check the witness against the helper and test the surviving weaker claim",
        "unboundedValues": "Bound the value range or exhibit a value outside the proposed cutoff",
        "openSibling": "Check the sibling before propagating closure to the parent",
        "missingImport": "Resolve the declaration using only permitted imports",
    }
    for key in tests:
        if key in case:
            check(isinstance(case[key], str) and case[key].strip(), "Specify the exact obstruction.")
    for key, test in tests.items():
        if key in case:
            return key, case[key], test + " — " + case[key]
    if attempts >= 2:
        return "timeout", case["route"], "Test a different mechanism on the smallest case — " + case["rival"]
    return "open", None, case["test"]


def experiment(graph, key, case, permissions, role="researcher", skill=None, registry=CARDS):
    row = graph.open(key)
    check(graph.explain(key)["eligible"], "Require an eligible target.")
    issue, gap, test = obstruction(case)
    peers = [p for _, siblings in graph.lineage(key) for p in siblings
             if graph.explain(p)["progress"] not in ("proved", "solved")]
    if issue == "open" and peers:
        issue, gap, test = obstruction(dict(case, openSibling=peers[0]))
    failed = issue != "open"
    guide = select(permissions, role, skill, registry)
    return dict(target=key, revision=row["revision"], pin=row["pin"], issue=issue,
                obligation=gap or row["statement"], active=case["rival" if failed else "route"],
                alternative=case["route" if failed else "rival"], stopped=case["route"] if failed else None,
                survives=case["survives"], prediction=case["prediction"], falsifier=test,
                stop=case["stop"], peers=peers, guide=guide, status="proposed", execution=False)


def draft(row, body):
    check(isinstance(body, str) and body.strip(), "Supply a static proof body.")
    text = row["statement"] + "\n" + body
    return dict(kind="static-draft", pin=row["pin"], text=text, digest=digest(text.encode()),
                verification="none")


class Review:
    """One reviewer per context. The caller must provide only the original row."""
    def __init__(self, row, reviewer, author):
        check(reviewer and author and reviewer != author, "A distinct reviewer is required.")
        self.original = {k: row[k] for k in ("id", "revision", "pin", "statement", "definitions", "source")}
        self.requirements = None

    def derive(self, requirements):
        check(not self.requirements and isinstance(requirements, str) and requirements.strip(),
              "Record independent requirements once.")
        self.requirements = requirements

    def show(self, proposal):
        check(self.requirements and proposal["pin"] == self.original["pin"]
              and proposal["text"].startswith(self.original["statement"] + "\n")
              and digest(proposal["text"].encode()) == proposal["digest"], "Unready or stale proposal.")
        return dict(requirements=self.requirements, candidate=proposal["text"],
                    digest=proposal["digest"], independentReview="pending")


@dataclass(frozen=True)
class Project:
    revision: str
    toolchain: str
    permitted: bool = False


class Diagnostics:
    """Simulation seam only. There is no executable backend in this distribution."""
    def __init__(self, adapter):
        self.adapter = adapter
        self.session = None

    def stop(self):
        if self.session is not None:
            self.session = None
            try:
                self.adapter.cancel()
            finally:
                self.adapter.shutdown()

    def configure(self, settings, role, project, *, start=False):
        selected = (role, project, settings["backend"])
        if settings["enabled"] is not True:
            status = "off"
        elif project.permitted is not True or role not in settings["roles"]:
            status = "blocked"
        elif (not project.toolchain or not project.revision or settings["backend"] != "lean-lsp-mcp"
              or not self.adapter.ready):
            status = "unavailable"
        else:
            status = "available"
        if status != "available" or self.session != selected:
            self.stop()
        if status == "available" and start is True and self.session is None:
            self.adapter.start(project)
            self.session = selected
        return "simulated" if self.session else status

    def inspect(self, role, text):
        check(self.session and self.session[0] == role, "No diagnostic grant.")
        project = self.session[1]
        return dict(kind="local-diagnostic", revision=project.revision, toolchain=project.toolchain,
                    digest=digest(text.encode()), messages=self.adapter.inspect(text))


def changes(before, after):
    """For the same pinned project retain exact added and removed messages."""
    fields = ("kind", "toolchain", "revision")
    check(after["kind"] == "local-diagnostic" and all(before[k] == after[k] for k in fields),
          "Start a new diagnostic baseline.")
    return dict({k: after[k] for k in fields}, digest=after["digest"], previous=before["digest"],
                added=[m for m in after["messages"] if m not in before["messages"]],
                removed=[m for m in before["messages"] if m not in after["messages"]])
