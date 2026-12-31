"""Offline, paired S01 measurements. Timings are never part of fixture hashes."""
from dataclasses import asdict
import json
from math import ceil
import os
import platform
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

from lts_research.ledger import Ledger, canonical, digest, require
from tools.studies.suite import Metrics, collect, seal, verify


def peak_rss():
    if sys.platform == "win32":
        import ctypes
        # PROCESS_MEMORY_COUNTERS begins with two DWORDs followed by eight SIZE_Ts.
        class Counters(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint32), ("faults", ctypes.c_uint32),
                        ("peak", ctypes.c_size_t), ("rest", ctypes.c_size_t * 7)]
        counters = Counters()
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(-1), ctypes.byref(counters), ctypes.sizeof(counters))
        return counters.peak if ok else None
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def distribution(samples):
    return {"n": len(samples), "median_ns": median(samples),
            "p95_ns": sorted(samples)[ceil(len(samples) * 0.95) - 1],
            "max_ns": max(samples)}


def startup():
    times = []
    for _ in range(20):
        start = perf_counter_ns()
        subprocess.run([sys.executable, "-B", "-m", "lts_research", "--version"],
                       check=True, stdout=subprocess.DEVNULL)
        times.append(perf_counter_ns() - start)
    return distribution(times)


def paired(lines, slots, expected):
    samples = {"off": [], "on": [], "summary": []}
    for i in range(-5, 20):
        for enabled in ((False, True) if i % 2 == 0 else (True, False)):
            metrics = Metrics() if enabled else None
            start = perf_counter_ns()
            ledger = collect(lines, slots, metrics)
            elapsed = perf_counter_ns() - start
            start = perf_counter_ns()
            cost = ledger.summary()
            summary_elapsed = perf_counter_ns() - start
            require(cost == expected["cost"], "timed replay differs")
            del ledger
            if i >= 0:
                samples["on" if enabled else "off"].append(elapsed)
            if enabled:
                require(asdict(metrics) == expected["metrics"], "timed metrics differ")
                if i >= 0:
                    samples["summary"].append(summary_elapsed)
    stats = {key: distribution(values) for key, values in samples.items()}
    baseline = stats["off"]["median_ns"]
    extra = stats["on"]["median_ns"] - baseline
    stats.update(overhead_percent=100 * extra / baseline,
                 extra_ns_per_event=extra / len(lines), passed=extra <= baseline * 0.05)
    return stats


def profile_events(lines, slots):
    """Separate instrumented replay to avoid charging timers to the paired comparison."""
    ledger = Ledger(100_000, slots)
    samples = {}
    for line in lines:
        start = perf_counter_ns()
        event = json.loads(line)
        ledger.accept(event)
        elapsed = perf_counter_ns() - start
        samples.setdefault(event["kind"], []).append(elapsed)
    return {key: distribution(values) for key, values in samples.items()}


def compare(directory, revision):
    reference = verify(directory)
    result = {"v": 1, "suite": "S01", "reference": digest(canonical(reference)),
              "revision": revision, "seed": reference["seed"],
              "environment": {"os": sys.platform, "release": platform.release(),
                              "cpu": platform.machine(), "logical_cpus": os.cpu_count(),
                              "python": platform.python_version()},
              "startup": startup(), "traces": {}, "upstream_requests": 0}
    for slots in (1, 3, 5):
        data = (directory / f"events-{slots}.jsonl").read_bytes()
        lines = data.splitlines()
        expected = reference["traces"][str(slots)]
        runs = [paired(lines, slots, expected)]
        if not runs[0]["passed"]:
            runs.extend(paired(lines, slots, expected) for _ in range(2))
        result["traces"][str(slots)] = {
            "events": len(lines), "input_bytes": len(data), "runs": runs,
            "operations": profile_events(lines, slots),
            "passed": sum(r["passed"] for r in runs) > len(runs) // 2}
    result["peak_rss_bytes"] = peak_rss()
    result["passed"] = all(trace["passed"] for trace in result["traces"].values())
    return seal(result)
