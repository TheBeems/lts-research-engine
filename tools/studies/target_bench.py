"""S03 exact-path answer key, payload audit and offline measurements."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

from tools.studies import fixtures
from tools.studies.benchmark import peak_rss
from lts_research.config import TEMPLATES, fingerprint, resolve_team
from tools.studies.config_bench import decision, measure, timed_case
from lts_research.ledger import canonical, require
from lts_research.research.planning import EFFORT, brief, schedule
from tools.studies.suite import seal
from tools.studies.fixtures import obligations, population
from lts_research.lts.targets import Graph, row_pin

LIMITS = {"resolve": 1000, "lookup": 5, "plan": 100}
BATCHES = ("resolve", "plan")
TEAM = resolve_team(TEMPLATES["team"]["advanced"])
# tiktoken 0.14.0, o200k_base. Invalidate counts if any delivered byte changes.
AUDIT = {
    "sha256": "e17152c5669a3e6b8f5089910019764cb387cbf260b45b405f7e2163435c9c97",
    "bytes": dict(full=23140640, routing=4152520, open=352780, brief=1334170, parent=7104330),
    "tokens": dict(full=8412264, routing=1594341, open=173000, brief=359960, parent=2405526),
}


def audit(data, encode=None):
    """Count each independent request separately. Hash exact wire payloads in order."""
    graph = Graph(data)
    snapshot = fingerprint(data)
    sums, counts = Counter(), Counter()
    sha = sha256()

    def charge(key, wire):
        sha.update(key.encode() + b"\0" + wire + b"\n")
        counts[key] += len(wire)
        if encode:
            sums[key] += len(encode(wire.decode()))

    rows = data["pages"][0]["rows"]
    for index in range(0, len(rows), 4):
        family = rows[index:index + 4]
        full = canonical(dict(snapshot=snapshot, graph=family))
        for row in family:
            info = graph.explain(row["id"])
            charge("full", full)
            charge("routing", canonical(dict(info, snapshot=snapshot)))
            if info["eligible"]:
                charge("open", graph.open(row["id"])["statement"].encode())
        target = graph.explain(family[0]["id"])
        task = dict(id="gap", ask=f"What is the smallest missing implication for {target['id']}?",
                    role="reducer", worker="reducer", after=["pin"], tokens=600, seconds=90)
        handoff = brief(task, target, EFFORT["focused"][1])
        charge("brief", canonical(handoff))
        charge("parent", canonical([{"role": "user", "content": "Check the pinned branch."},
                                    {"role": "tool", "content": family}, handoff]))
    return dict(sha256=sha.hexdigest(), bytes=dict(counts), tokens=dict(sums))


def coverage(graph):
    expected = Counter()
    actual = Counter()
    result = graph.all()
    require(len(result) == 10_000, "Wrong path count")
    for item, truth in zip(result, fixtures.targets(), strict=True):
        key = truth["id"]
        status = truth["status"]
        expected[status] += 1
        blockers = {"missing": ["missing-evidence"], "proved": ["proved"]}.get(status, [])
        children = {"open": [key + "/R1"], "reduced": [key + "/R2", key + "/R3"]}.get(status, [])
        require(item["id"] == key and item["ancestors"] == truth["ancestors"]
                and item["siblings"] == truth["siblings"] and item["siblingCount"] == len(truth["siblings"])
                and item["dependencies"] == children and item["eligible"] == (not blockers)
                and item["blockedBy"] == blockers and item["revision"] == fixtures.REVISION
                and item["evidence"] == "fixture/" + key and item["closure"] is None
                and item["progress"] == (None if status == "missing" else status), "Wrong path or evidence")
        if status != "missing":
            raw = graph.open(key)["statement"].encode()
            require(raw.endswith(("-- " + truth["statement"] + "\r\n").encode()), "Wrong declaration")
        actual[item["progress"] or "missing"] += 1
    return dict(expected=dict(expected), actual=dict(actual), eligible=sum(x["eligible"] for x in result),
                lost=0, inventedClosures=0, answer=fingerprint(result))


def check_update(data):
    graph = Graph(data)
    before = {item["id"]: item for item in graph.all()}
    changed = deepcopy(data)
    parent = changed["pages"][0]["rows"][1]
    parent["definitions"] += " Changed."
    parent["pin"] = row_pin(parent)
    affected = graph.replace(parent)
    for key in affected:
        before[key] = graph.explain(key)
    require(affected == ["catalogue/0/R1", "catalogue/0/R1/R2", "catalogue/0/R1/R3"]
            and all(before[key]["progress"] is None for key in affected[1:])
            and list(before.values()) == Graph(changed).all(), "Incremental view differs from rebuild")
    return affected


def verify_targets():
    data = population()
    result = coverage(Graph(data))
    require(result["answer"] == "310a0c23d1c2c7877e9d8e1f8011deb9241529efd8e3a3fb9c1c9ba132c1ef7b",
            "Changed answer key")
    payload = audit(data)
    require(payload["sha256"] == AUDIT["sha256"] and payload["bytes"] == AUDIT["bytes"],
            "Repeat tokenizer audit on changed payloads")
    costs = AUDIT["tokens"]
    require(5 * costs["routing"] <= 2 * costs["full"] and costs["brief"] < costs["parent"],
            "Payload regression")
    tasks = obligations()
    planned = schedule(tasks, TEAM, 100000, 3600)
    require(sum(map(len, planned["waves"])) == 1000 and planned["readyPeak"] == 250, "Lost obligations")
    return dict(suite="S03", v=1, seed=fixtures.SEED, snapshot=fingerprint(data), coverage=result,
                update=check_update(data), audit=AUDIT, obligations=fingerprint(tasks),
                readyPeak=planned["readyPeak"], waves=len(planned["waves"]), verified=True)


def compare(revision):
    reference = verify_targets()
    data = population()
    graph = Graph(data)
    tasks = obligations()
    pin = reference["snapshot"]
    key = "extra/2499/R1/R2"
    cases = {name: timed_case(operation, name, LIMITS, BATCHES) for name, operation in (
        ("lookup", lambda: graph.explain(key)), ("resolve", graph.all),
        ("plan", lambda: schedule(tasks, TEAM, 100000, 3600)))}
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "snapshot.json"
        path.write_bytes(canonical(dict(snapshot=data, sha256=pin)))

        def cold():
            output = subprocess.check_output(
                [sys.executable, "-B", "-m", "lts_research", "--config-dir", tmp,
                 "target", "explain", str(path), key, "--pin", pin])
            require(json.loads(output) == dict(graph.explain(key), snapshot=pin), "Cold lookup failed")

        startup = measure(cold, cold=True)
        size = path.stat().st_size
    return seal(dict(suite="S03", v=1, revision=revision, reference=fingerprint(reference),
                     checks=reference, environment=dict(os=sys.platform, cpu=platform.machine(),
                     python=platform.python_version()), cases=cases, limits_ms=LIMITS, cold=startup,
                     snapshot_bytes=size, peak_rss_bytes=peak_rss(), upstream_requests=0,
                     passed=decision(cases, LIMITS, BATCHES)))


def report(envelope):
    result = envelope["result"]
    require(fingerprint(result) == envelope["sha256"] and result["suite"] == "S03"
            and result["v"] == 1 and result["limits_ms"] == LIMITS, "Wrong S03 report")
    require(result["reference"] == fingerprint(result["checks"]) == fingerprint(verify_targets()),
            "Wrong S03 reference")
    require(result["passed"] is decision(result["cases"], LIMITS, BATCHES), "Wrong S03 verdict")
    return result
