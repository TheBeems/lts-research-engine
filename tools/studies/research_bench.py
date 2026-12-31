"""S07 labelled cases and simulated costs. No host or Lean adapter."""
from pathlib import Path
from tempfile import TemporaryDirectory

from lts_research.config import TEMPLATES, resolve_profile
from lts_research.ledger import digest, require
from tools.studies.diagnostics import Diagnostics, Project, changes
from lts_research.skills.experiments import CARDS, Review, card, experiment
from tools.studies.scheduler import simulate
from lts_research.store import Store
from lts_research.evaluation.sample import demo, document, record
from lts_research.lts.targets import Graph
from tools.studies.trials import Payloads, gated, samples

AUDIT = {
    "sha256": "e9a81066e34e19bf457400beb2e49cd54e85e5cd564201cb71fbb3093f48ad92",
    "tokens": {
        "all": 14112,
        "selected": 3352,
        "lead": 1372,
        "delegation": 3696,
        "author": 3584,
        "review": 7088,
        "diagnosticInitial": 501,
        "logs": 10377,
        "changes": 2718
    }
}
LIMITS = {"handoff": (100, 100)}
ACCESS = resolve_profile(TEMPLATES["profile"]["deep-research"])
GUIDE = "template/mathematical-research"
LABELS = (
    ("unboundedValues", "value of f on Fin", "outside the proposed cutoff"),
    ("refutedHelper", "injectivity helper", "witness"),
    ("lostAssumption", "strict positivity of x", "weakened statement"),
    ("openSibling", "branch B", "propagating closure"),
    ("missingImport", "Auxiliary.hidden", "permitted imports"),
    ("timeout", "exhaustive search", "different mechanism"),
)


def cases():
    for i in range(4):
        for label, name, test in LABELS:
            gap = f"{name} {i+1}"
            case = dict(route=f"exhaustive search {i+1}", rival="symbolic bound",
                        test="inspect endpoints", prediction="a gap remains at the endpoint",
                        stop="stop at the first missing input", survives="checked interior only")
            case.update({"timeoutCount": 2} if label == "timeout" else {label: gap})
            yield case, (label, gap, test)


class Fake:
    ready = True
    starts = stops = cancellations = 0

    def start(self, project):
        self.starts += 1

    def inspect(self, text):
        return [dict(line=i+1, column=4, error=line) for i, line in enumerate(text.splitlines())]

    def cancel(self):
        self.cancellations += 1

    def shutdown(self):
        self.stops += 1


ON = dict(enabled=True, roles=["formalizer"], backend="lean-lsp-mcp")
PROJECT = Project("fixture", "simulated", True)


def payloads(encode=None):
    out = Payloads(encode)
    graph = Graph(demo())
    key = "catalogue/alpha"
    permitted = ACCESS["roles"]["researcher"]["skills"]
    for case, (label, gap, test) in cases():
        selected = "template/finite-certificates" if "unboundedValues" in case else GUIDE
        result = experiment(graph, key, case, ACCESS, skill=selected)
        out.add("all", [card(k) for k in permitted])
        out.add("selected", result.pop("guide"))
        out.add("lead", case)
        out.add("delegation", graph.open(key))
        out.add("author", result)
        out.add("review", Review(graph.open(key), "independent", "author").original)
        out.add("review", result)
        out.add("review", dict(obligation=gap, test=result["falsifier"]))
        require(result["issue"] == label and result["obligation"] == gap
                and test in result["falsifier"] and result["stopped"] == case["route"]
                and result["active"] == case["rival"], "Missed a scope error.")
    sim = Diagnostics(Fake())
    sim.configure(ON, "formalizer", PROJECT, start=True)
    prefix = "\n".join(f"type mismatch for helper {i}" for i in range(26))
    old = sim.inspect("formalizer", prefix)
    out.add("diagnosticInitial", old)
    for i in range(20):
        new = sim.inspect("formalizer", prefix + f"\nfailed at case {i}")
        delta = changes(old, new)
        require(delta["added"] == [dict(line=27, column=4, error=f"failed at case {i}")],
                "Lost changed diagnostic.")
        out.add("logs", new)
        out.add("changes", delta)
        old = new
    sim.stop()
    return out


def teams():
    graph = Graph(demo())
    result = {}
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store:
        for team, limit in (("solo", 5), ("balanced", 5), ("advanced", 5), ("advanced", 2)):
            run = store.bind(dict(profileId="deep-research", teamId=team), limit=limit)
            args = graph, run, "catalogue/alpha/r/x", 6000, 900
            report = simulate(*args)
            serial = simulate(*args, serial=True)
            cancel = simulate(*args, cancel="gap")
            lost = simulate(*args, lost="prior")
            require(report["peakAgents"] <= limit and report["ledger"]["complete"]
                    and ("review" in report["status"]) == (team != "solo")
                    and not cancel["active"] and not cancel["ledger"]["held"]
                    and cancel["status"]["result"] == "invalidated"
                    and lost["ledger"]["tokens"] is None and lost["ledger"]["held"] == 400
                    and lost["ledger"]["quarantined"] == 1, "Scheduler invariant.")
            result[f"{team}-{limit}"] = dict(serial=serial["elapsed"], waves=report["elapsed"],
                      peak=report["peakAgents"], first=report["firstUseful"],
                      totalQueue=sum(report["queueSeconds"].values()), serialFirst=serial["firstUseful"],
                      serialQueue=sum(serial["queueSeconds"].values()))
    return result


def verify():
    t = payloads().verify(AUDIT)
    shared = t["lead"] + t["delegation"] + t["author"] + t["review"]
    require(5*t["selected"] <= 2*t["all"] and 5*(t["selected"]+shared) <= 4*(t["all"]+shared)
            and 2*t["changes"] + t["diagnosticInitial"] <= t["logs"], "Token gates.")
    fake = Fake()
    sim = Diagnostics(fake)
    for _ in range(20):
        sim.configure(ON, "formalizer", PROJECT, start=True)
        sim.configure(dict(ON, enabled=False), "formalizer", PROJECT)
    require(fake.starts == fake.stops == fake.cancellations == 20 and not sim.session, "Worker leak.")
    return dict(seed=173, audit=AUDIT, cases=24, simulatedCycles=20, teams=teams())


def compare():
    graph = Graph(document([record(f"extra/node{i}") for i in range(1000)]))
    registry = {**CARDS, **{f"unapproved/{i}": str(i) for i in range(100-len(CARDS))}}
    case, _ = next(cases())

    def build():
        return experiment(graph, "extra/node998", case, ACCESS, skill=GUIDE, registry=registry)

    return dict(handoff=gated(lambda: samples(build), 100)), dict(
        manual=samples(lambda: experiment(graph, "extra/node998", case, ACCESS)),
        liveLean=None, liveAgents=None, offStarts=0)
