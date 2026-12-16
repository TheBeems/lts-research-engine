"""Plain-file baseline, deterministic answers and independent negative controls."""
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from . import fixtures
from .ledger import Ledger, canonical, digest, require

REFERENCE = Path(__file__).with_name("reference.json")


def generate(directory):
    directory.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, data in fixtures.files():
        with (directory / name).open("xb") as stream:
            stream.write(data)
        manifest[name] = digest(data)
    with (directory / "manifest.json").open("xb") as stream:
        stream.write(canonical(manifest))
    return manifest


def scan(rows, query, offset=0, size=5):
    """Literal substring search in file order. Empty queries return no rows."""
    matches = [row for row in rows if query and query in row["text"]]
    return {"rows": matches[offset:offset + size], "total": len(matches),
            "more": offset + size < len(matches)}


@dataclass
class Metrics:
    events: int = 0
    queue_ms: int = 0
    latency_ms: int = 0
    handoff_tokens: int = 0

    def observe_batch(self, ledger, received):
        self.events += received - ledger.duplicates
        self.queue_ms += sum(call.request.queue_ms for call in ledger.calls.values())
        self.handoff_tokens += sum(call.request.handoff_tokens for call in ledger.calls.values())
        self.latency_ms += sum(call.finish[1] for call in ledger.calls.values() if call.finish)


def collect(lines, slots, metrics=None):
    """Always enforce the budget. Optional telemetry retains numeric aggregates only."""
    ledger = Ledger(fixtures.context(slots)["budget"], slots)
    received = 0
    for received, line in enumerate(lines, start=1):
        ledger.accept(json.loads(line))
    if metrics is not None:
        metrics.observe_batch(ledger, received)
    return ledger


def checked_cost(events):
    ledger = Ledger(100, 2)
    for event in events:
        ledger.accept(event)
    return ledger.summary()


def controls():
    events = list(fixtures.transcript_events())
    expected = checked_cost(events)
    require(expected["tokens"] == 28 and expected["breakdown"] ==
            {"cached": 8, "uncached": 17, "output": 11}, "transcript mismatch")
    repeated = checked_cost(events + [events[2]])
    require(repeated["tokens"] == 28 and repeated["duplicates"] == 1, "duplicate charged")
    missing = checked_cost(events[:10] + events[11:])
    require(missing["tokens"] is None and missing["measured"] == 2, "missing child ignored")
    events[1]["data"]["target"] = "wrong"
    try:
        checked_cost(events)
    except ValueError as error:
        require(str(error) == "wrong evidence target or revision", "unexpected error")
    else:
        raise ValueError("wrong target accepted")
    return {"wrong_target": "rejected", "duplicate_charge": 0, "missing_child": "unknown"}


def answers(directory):
    catalog = [json.loads(row) for row in (directory / "catalogue.jsonl").read_bytes().splitlines()]
    queries = json.loads((directory / "queries.json").read_bytes())
    searches = [scan(catalog, query) for query in queries]
    session = checked_cost(map(json.loads, (directory / "calls.jsonl").read_bytes().splitlines()))
    traces = {}
    for n in (1, 3, 5):
        records = Metrics()
        ledger = collect((directory / f"events-{n}.jsonl").read_bytes().splitlines(), n, records)
        traces[str(n)] = {"cost": ledger.summary(), "metrics": asdict(records)}
    return {"v": 1, "suite": "S01", "seed": fixtures.SEED,
            "manifest": json.loads((directory / "manifest.json").read_bytes()),
            "search": digest(canonical(searches)), "hits": [x["total"] for x in searches],
            "session": session, "traces": traces, "controls": controls()}


def verify(directory):
    expected = json.loads(REFERENCE.read_bytes())
    for name, checksum in expected["manifest"].items():
        require(digest((directory / name).read_bytes()) == checksum, "fixture digest mismatch")
    result = answers(directory)
    require(canonical(result) == canonical(expected), "reference result mismatch")
    return result


def seal(result):
    return {"result": result, "sha256": digest(canonical(result))}


def check_report(report):
    result = report["result"]
    require(report["sha256"] == digest(canonical(result)), "result checksum mismatch")
    require(result["v"] == 1 and result["suite"] == "S01", "unsupported report")
    require(result["reference"] == digest(canonical(json.loads(REFERENCE.read_bytes()))),
            "wrong benchmark reference")
    require(result["seed"] == fixtures.SEED and set(result["traces"]) == {"1", "3", "5"},
            "incomplete benchmark")
    require(result["startup"]["n"] == 20, "incomplete startup samples")
    for trace in result["traces"].values():
        runs = trace["runs"]
        require(trace["events"] == 10_000 and len(runs) in (1, 3), "incomplete trace")
        for run in runs:
            require(run["off"]["n"] == run["on"]["n"] == 20, "incomplete comparison")
            baseline = run["off"]["median_ns"]
            extra = run["on"]["median_ns"] - baseline
            require(baseline > 0 and run["overhead_percent"] == 100 * extra / baseline
                    and run["passed"] is (extra <= baseline * 0.05), "invalid comparison")
        require(runs[0]["passed"] is (len(runs) == 1), "missing or unexpected repeats")
        require(trace["passed"] is (sum(r["passed"] for r in runs) > len(runs) // 2),
                "incorrect trace decision")
    require(result["passed"] is all(t["passed"] for t in result["traces"].values()),
            "incorrect benchmark decision")
    return result
