"""Static research actions. Guidance is data and never grants runtime access."""

from lts_research.config import check, fingerprint
from lts_research.ledger import digest
from lts_research.skills.skill_files import Descriptions
from lts_research.memory.vault import strings

TEMPLATE = "2c0408a399f9380611f7f0c9a0436dd36676fb08"
LEAN4 = "3f913c66251b8712bb58e6ce83a453fa96e3f94f"
CARDS = Descriptions()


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
