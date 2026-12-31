"""Offline S02 measurements. Use only a disposable synthetic settings database."""
from itertools import product
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from tools.studies.benchmark import distribution, peak_rss
from lts_research.config import (EMPTY, MODES, PROVIDERS, STRATEGIES, TEMPLATES, descriptor, fingerprint,
                     resolve_profile, resolve_team, schemas)
from lts_research.ledger import require
from lts_research.store import Store
from tools.studies.suite import seal

# Counts from the offline tokenizer audit. Only use them for these exact payloads.
SCHEMA_TOKENS = {
    "0e58e4d346626c9cc065839f289fb74203f50d24add051f2767327c95f087ba1": 550,
    "5ca57708b0633fa869b8867bbe62eda9d6abab2f5aa8ffa53e5eb8a4fe6ddbd4": 188,
}
LIMITS_MS = {"roles": 10, "team": 10, "save_profile": 100, "save_team": 100, "cold": 500}


def payloads():
    installed = [descriptor(key, op) for key in sorted(PROVIDERS) for op in sorted(PROVIDERS[key])]
    scout = schemas(resolve_profile(TEMPLATES["profile"]["deep-research"]), "scout")
    return {"all": installed, "scout": scout}


def verify_settings():
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store:
        manual = store.save("profile", dict(EMPTY, name="Manual"))
        ids = [*TEMPLATES["profile"], manual["id"]]
        count = 0
        for profile, team, mode, strategy in product(ids, TEMPLATES["team"], MODES, STRATEGIES):
            result = store.bind(dict(profileId=profile, teamId=team, researchMode=mode,
                                     searchStrategy=strategy))
            require(not result["execution"] and not result["permissions"]["localLean"]["effective"],
                    "unexpected execution")
            count += 1
        require(count == 324, "unexpected coverage")
        plan = TEMPLATES["profile"]["deep-research"]
        copy = store.save("profile", dict(plan, name="Fallback", providers=["snapshot"]))
        lookup = store.bind({"profileId": copy["id"]})
        route = lookup["permissions"]["roles"]["scout"]["operations"]["problem.search"]
        require(route["primary"] == "snapshot" and not route["fallbacks"], "wrong fallback")
    payload = payloads()
    hashes = {key: fingerprint(value) for key, value in payload.items()}
    require(set(hashes.values()) == SCHEMA_TOKENS.keys(), "repeat tokenizer audit")
    tokens = {key: SCHEMA_TOKENS[h] for key, h in hashes.items()}
    require(tokens["scout"] * 2 <= tokens["all"], "schema cost regression")
    return {"v": 1, "suite": "S02", "combinations": count, "templates": fingerprint(TEMPLATES),
            "schema_hashes": hashes, "o200k_base": tokens, "verified": True}


def measure(operation, cold=False):
    for _ in range(0 if cold else 5):
        operation()
    samples = []
    for _ in range(20 if cold else 100):
        start = perf_counter_ns()
        operation()
        samples.append(perf_counter_ns() - start)
    return distribution(samples)


def timed_case(operation, name, limits=LIMITS_MS, batches=("cold",)):
    runs = []
    for _ in range(3):
        sample = measure(operation, name in batches)
        runs.append(sample)
        if len(runs) == 1 and sample["p95_ns"] < limits[name] * 1_000_000:
            break
    return runs


def decision(cases, limits=LIMITS_MS, batches=("cold",)):
    require(set(cases) == limits.keys(), "incomplete measurement")
    accepted = True
    for name, runs in cases.items():
        limit = limits[name] * 1_000_000
        require(len(runs) in (1, 3) and (len(runs) == 1) == (runs[0]["p95_ns"] < limit),
                "invalid repeat count")
        for sample in runs:
            require(sample["n"] == (20 if name in batches else 100)
                    and 0 <= sample["median_ns"] <= sample["p95_ns"] <= sample["max_ns"],
                    "invalid timing")
        if sum(r["p95_ns"] >= limit for r in runs) >= 2:
            accepted = False
    return accepted


def compare_settings(revision):
    reference = verify_settings()
    profile = TEMPLATES["profile"]["deep-research"]
    team = TEMPLATES["team"]["advanced"]
    registry = PROVIDERS | {f"unused-{i}": ("problem.search",) for i in range(100 - len(PROVIDERS))}
    cases = {"roles": timed_case(lambda: resolve_profile(profile, registry), "roles"),
             "team": timed_case(lambda: resolve_team(team), "team")}

    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with Store(folder) as store:
            for i in range(100):
                p = store.save("profile", dict(profile, name=f"Profile {i}"))
                t = store.save("team", dict(team, name=f"Team {i}"))

        def save_reopen(kind, key):
            with Store(folder) as db:
                old = db.get(kind, key)
                new = db.save(kind, old["settings"], key=key, expected=old["revision"])
            with Store(folder) as db:
                require(db.get(kind, key) == new, "save mismatch")

        def cold():
            output = subprocess.check_output(
                [sys.executable, "-B", "-m", "lts_research", "--config-dir", tmp,
                 "run", "preview", "--profile", p["id"], "--team", t["id"]])
            data = json.loads(output)
            require(data["profileId"] == p["id"] and data["teamId"] == t["id"], "wrong selection")

        cases["save_profile"] = timed_case(lambda: save_reopen("profile", p["id"]), "save_profile")
        cases["save_team"] = timed_case(lambda: save_reopen("team", t["id"]), "save_team")
        cases["cold"] = timed_case(cold, "cold")
        size = (folder / "settings.sqlite3").stat().st_size
    return seal({"v": 1, "suite": "S02", "reference": fingerprint(reference), "revision": revision,
                 "checks": reference, "environment": {"os": sys.platform, "cpu": platform.machine(),
                 "python": platform.python_version()}, "cases": cases, "limits_ms": LIMITS_MS,
                 "database_bytes": size, "peak_rss_bytes": peak_rss(), "passed": decision(cases)})


def check_settings_report(report):
    result = report["result"]
    require(report["sha256"] == fingerprint(result), "checksum mismatch")
    require(result["suite"] == "S02" and result["v"] == 1 and result["limits_ms"] == LIMITS_MS,
            "invalid S02 report")
    require(result["reference"] == fingerprint(result["checks"]) == fingerprint(verify_settings()),
            "wrong fixture")
    require(result["passed"] is decision(result["cases"]), "incorrect S02 decision")
    return result
