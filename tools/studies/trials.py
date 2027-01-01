"""Shared runner for offline S04+ trials. Tokenization is a separate, optional audit."""
from collections import Counter
from hashlib import sha256
from importlib import import_module
import platform
import sys
from time import perf_counter_ns

from tools.studies.benchmark import distribution, peak_rss
from lts_research.config import fingerprint, parse
from lts_research.ledger import canonical, require
from tools.studies.suite import seal


class Payloads:
    def __init__(self, encode=None):
        self.hash = sha256()
        self.costs = Counter()
        self.encode = encode
        self.trial_costs = {}

    def add(self, label, value):
        raw = value if isinstance(value, bytes) else canonical(value)
        self.hash.update(canonical([label, len(raw)]) + raw)
        if self.encode:
            self.costs[label] += len(self.encode(raw.decode("utf-8")))

    def verify(self, audit):
        require(self.hash.hexdigest() == audit["sha256"], "Payloads changed. Repeat tokenizer audit.")
        return audit["tokens"]


def time_call(operation):
    start = perf_counter_ns()
    result = operation()
    return result, perf_counter_ns() - start


def samples(operation, n=100):
    for _ in range(5 if n >= 100 else 0):
        operation()
    return distribution([time_call(operation)[1] for _ in range(n)])


def gated(operation, limit_ms):
    runs = [operation()]
    if runs[0]["p95_ns"] >= limit_ms * 1_000_000:
        runs.extend(operation() for _ in range(2))
    return runs


def decision(cases, limits):
    require(cases.keys() == limits.keys(), "Missing performance evidence.")
    passed = True
    for name, (ms, count) in limits.items():
        limit = ms * 1_000_000
        runs = cases[name]
        require(len(runs) in (1, 3) and (len(runs) == 1) == (runs[0]["p95_ns"] < limit),
                "Incorrect repeats.")
        for run in runs:
            require(run["n"] == count and 0 <= run["median_ns"] <= run["p95_ns"] <= run["max_ns"],
                    "Invalid distribution.")
        if sum(r["p95_ns"] >= limit for r in runs) >= 2:
            passed = False
    return passed


def suite(name):
    require(name in SUITES, "Unknown suite.")
    return import_module("." + SUITES[name] + "_bench", __package__)


SUITES = {"S04": "search", "S05": "discovery", "S06": "vault", "S07": "research", "S08": "verification", "S09": "learning",
          "S10": "evaluation"}


def run(args, write):
    experiment = suite(args.suite)
    checks = experiment.verify()
    if args.action == "verify":
        return checks
    if args.action == "report":
        envelope = parse(args.input.read_bytes())
        result = envelope["result"]
        require(envelope["sha256"] == fingerprint(result) and result["suite"] == args.suite
                and result["v"] == 1 and result["checks"] == checks
                and result["passed"] is decision(result["cases"], experiment.LIMITS), "Invalid report.")
        return result
    cases, notes = experiment.compare()
    return write(args, seal(dict(v=1, suite=args.suite, revision=args.revision, checks=checks,
                                 cases=cases, measurements=notes, peak_rss_bytes=peak_rss(),
                                 environment=dict(os=sys.platform, cpu=platform.machine(),
                                                  python=platform.python_version()),
                                 passed=decision(cases, experiment.LIMITS))))


if __name__ == "__main__":
    # Run only with an already cached encoding in the separate audit environment.
    import tiktoken
    payloads = suite(sys.argv[1]).payloads(tiktoken.get_encoding("o200k_base").encode_ordinary)
    report = dict(sha256=payloads.hash.hexdigest(), tokens=dict(payloads.costs))
    if payloads.trial_costs:
        report["perTrial"] = payloads.trial_costs
    print(report)
