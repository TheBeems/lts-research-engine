"""Fixed offline trace. All scoring is outside agent context."""
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from tools.studies.benchmark import distribution
from lts_research.config import fingerprint
from lts_research.evaluation.learning import Index, capture, enabled, project
from lts_research.ledger import require
from lts_research.research.scheduler import simulate
from lts_research.store import Store
from lts_research.evaluation.target_fixture import demo
from lts_research.lts.targets import Graph
from tools.studies.trials import Payloads, gated, samples, time_call
from lts_research.memory.vault import actor, archive
from tools.studies.vault_bench import fixture
from tools.studies.verification_bench import SCOPE, proof

LIMITS = {"replay":(3000,20), "lookup":(50,100)}
AUDIT = {
    "sha256": "5275cd21739e7f61e1db9d09eea1581c89b62ca897ff17fce039be552ee31ad4",
    "tokens": {
        "simulated": 71
    }
}
BASE = "template/mathematical-research"
ALT = "template/finite-certificates"


def decision(i):
    return dict(experiment="pilot", family="finite", construction=f"c{i}", root=f"r{i}",
                objective="reduction", eligible=[BASE, ALT], arm=ALT if i%2 else BASE,
                forecast=0.25, seen=1+i, policyVersion="frozen-v1", randomized=False,
                tokenCap=6000, secondsCap=900, seconds=250, allowance=None, teamTokens=3200,
                dependency="v1", violation=False, scope=vars(SCOPE))


def history():
    def event(kind, source, value):
        return dict(kind=kind, source=source, scope=vars(SCOPE), value=value, evidence="fixture", sequence=1)
    events = [proof(), event("merge","github","merged"), event("independent","reviewer","checked"),
              dict(kind="branch", source="lts", active=True, scope=vars(SCOPE), evidence="active")]
    return [dict(at=11000, dependency="v1", event=e) for e in events]


def payloads(encode=None):
    out = Payloads(encode)
    out.add("simulated", dict(view="Offline only. Compare the finite certificate guide on unseen roots. "
                                 "Keep the frozen method pending independent review.", ref=fingerprint("trial")))
    return out


def verify():
    tokens = payloads().verify(AUDIT)
    require(tokens["simulated"] <= 150, "Oversize preview.")
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store:
        run = store.bind(dict(profileId="deep-research"))
        item = fixture(1)
        item["actor"] = actor(run, "sim", "reducer", "t")
        frozen = decision(1)
        before = fingerprint([run, frozen])
        item["observation"] = capture(run, item, frozen)
        row = project("fixture", item, history(), 12000)
        require(fingerprint([run, frozen]) == before and row["arm"] == frozen["arm"]
                and row["verdict"] == "official-reduction" and row["liveEdge"]
                and project("fixture", item, history(), 100)["verdict"] == "pending", "Decision changed.")
    return dict(seed=173, audit=AUDIT, observationPromptTokens=0, policy="observe", liveChanges=False)


def replay(items):
    index = Index()
    for ref, item in items:
        index.add(project(ref, item, [], 12000))
    return index


def paired(run, count, root):
    """Alternate arm order. Both resume, simulate the team and commit the same private checkpoint."""
    graph = Graph(demo())
    data = b"x"*1048576
    pin = fixture(0, data)
    pin["actor"] = actor(run, "sim", "lead", "t")
    d = decision(0)
    d["eligible"] = sorted(run["permissions"]["roles"]["researcher"]["skills"])[:count]
    d["arm"] = d["eligible"][0]
    off = dict(run, permissions=dict(run["permissions"], learning="off"))
    archives = [root/"off", root/"on"]
    for path in archives:
        with archive(path, "vault", create=True) as db:
            ref = db.append(pin, data)

    def trace(i, arm):
        session = (off, run)[arm]
        with archive(archives[arm], "vault", write=True) as db:
            db.resume(ref, pin["target"])
            simulate(graph, session, "catalogue/alpha/r/x", 6000, 900)
            item = fixture(i+1, data)
            item["actor"] = actor(session, "sim", "reducer", f"t{i}")
            if enabled(session):
                item["observation"] = capture(session, item, dict(d, seen=i+1))
            db.append(item, data)

    times = [[], []]
    for i in range(20):
        for arm in (i%2, 1-i%2):
            times[arm].append(time_call(lambda: trace(i, arm))[1])
    ratios = [100*(on/off-1) for off, on in zip(*times)]
    return dict(off=distribution(times[0]), observe=distribution(times[1]), pairedMedianPct=median(ratios))


def compare():
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store:
        run = store.bind(dict(profileId="deep-research"))
        items = []
        for i in range(10000):
            item = fixture(i)
            item["actor"] = actor(run, "sim", "reducer", f"t{i}")
            item["observation"] = capture(run, item, decision(i))
            items.append((fingerprint(item),item))
        index = replay(items)
        row = project(*items[0], [], 12000)
        require(len(index.lookup(row)) == 10000, "Incomplete cohort.")
        cases = dict(replay=gated(lambda: samples(lambda: replay(items),20),3000),
                     lookup=gated(lambda: samples(lambda: index.lookup(row)),50))
        overhead = {}
        for team in ("balanced", "advanced"):
            for count in (2,4):
                name = f"{team}-{count}"
                session = store.bind(dict(profileId="deep-research",teamId=team))
                overhead[name] = paired(session, count, Path(tmp)/name)
    return cases, dict(trace=overhead)
