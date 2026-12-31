"""Inspect detached historical meter reports."""
from math import isfinite
from lts_research.config import WORKERS, check, parse
from lts_research.ledger import count, digest
from lts_research.lts.targets import text
from lts_research.research.telemetry import report, delta


def replay(paths, details=False):
    """Legacy perRole reports start at zero per role and have no per-turn effort attestation."""
    seen, rows = set(), []
    for path in paths:
        raw = path.read_bytes()
        key = digest(raw)
        check(key not in seen, "Repeated report.")
        seen.add(key)
        workers = parse(raw)["perRole"]
        check(isinstance(workers, dict) and workers, "Expected role reports.")
        for role, worker in workers.items():
            check(role == "lead" or role in WORKERS, "Invalid role.")
            turns = worker["turns"]
            check(isinstance(turns, list), "Expected ordered turns.")
            previous = dict(input=0, cached=0, output=0)
            last_reasoning = phase = 0
            for index, t in enumerate(turns):
                check(count(t["phase"]) > phase, "Repeated or unordered phase.")
                phase = t["phase"]
                after = {k: count(t[k]) for k in previous}
                stats = delta(previous, after, last_reasoning, t.get("reasoning"))
                check(stats["net"] == count(t["net"]) and
                      after["input"] - after["cached"] + after["output"] == count(t["cumulativeNet"]),
                      "Inconsistent legacy meter.")
                seconds = t["seconds"]
                check(type(seconds) in (float, int) and isfinite(seconds) and 0 <= seconds <= 86400,
                      "Invalid elapsed time.")
                rows.append(dict(reportDigest=key, role=role, model=text(worker["model"]),
                                 phase=phase, first=index == 0, durationMs=round(1000*seconds),
                                 requestedEffort=text(worker["effort"]), effectiveEffort=None, **stats))
                previous, last_reasoning = after, t.get("reasoning")
    return dict(reports=len(seen), **report(rows, details))
