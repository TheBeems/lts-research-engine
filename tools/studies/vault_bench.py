"""Synthetic continuity experiments. Never read a user's archive."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from lts_research.config import fingerprint
from lts_research.ledger import canonical, digest, require
from tools.studies.trials import Payloads, gated, samples
from lts_research.memory.vault import archive, handoff

LIMITS = {"lookup": (50, 100), "resume": (500, 100), "rebuild": (30000, 20)}
AUDIT = {
    "sha256": "95e6cc3b5d6601be787bbfecbe0c1d757cdefb82bc8e6f7864a0abe35f9fd0fe",
    "tokens": {
        "history": 26588,
        "plan_report_declaration": 12427,
        "summary": 4072,
        "delta": 4274,
        "rehydrate": 2047,
        "shared": 400
    }
}
SEED = 173


def fixture(i, data=b"proof trace", step=3):
    key = f"synthetic/{i}"
    n = 2 * i + SEED
    pin = dict(id=key, revision=f"r{i % 3}", snapshot=fingerprint([i, SEED]),
               statement=f"theorem bound{i} (x : Nat) (h : x < {n}) : x ≤ {n-1} := by",
               definitions="Nat with its standard order", assumptions=f"x < {n}")
    worker = dict(worker="w2", task=key, role="reducer", model="fixture", effort="high",
                  teamDigest="f"*64, teamRevision=1)
    methods = ["enumerate even x", "check positive x", "test lower half", "inspect interior"]
    missing = ["odd inputs", "zero", "upper half", f"boundary {n-1}"]
    facts = dict(mechanism=methods[step], scope=f"0 ≤ x < {n}", falsifier=f"find x ≥ {n}",
                 observedBreak="coverage excludes " + missing[step], survives=f"checked subset below {n}",
                 unresolved=[missing[step], "derive universal bound"],
                 nextTest=f"evaluate {missing[step]} then apply predecessor rule",
                 evidence=f"{key}/trace/{step}", level="sampled",
                 brief=f"Test {methods[step]} against the exact strict bound {n}. "
                       "Report coverage and the first missing input. Stop if the domain is incomplete.")
    return dict(v=1, target=pin, actor=worker, facts=facts, artifact=digest(data),
                usage=dict(input=None, output=None, cached=None))


def payloads(encode=None):
    out = Payloads(encode)
    with TemporaryDirectory() as tmp, archive(Path(tmp)/"data", "vault", create=True) as db:
        for i in range(70001, 70021):
            n = 2*i + SEED
            records = [fixture(i, step=j) for j in range(4)]
            for item in records:
                ref = db.append(item, b"proof trace")
            latest = records[-1]
            summary = db.resume(ref, latest["target"])
            delta = handoff(latest, latest["actor"], records[-2])
            for answer in (summary, records[-2]["facts"] | delta["changes"], latest["facts"]):
                require(answer["scope"] == f"0 ≤ x < {n}" and answer["level"] == "sampled"
                        and answer["survives"] == f"checked subset below {n}"
                        and answer["observedBreak"] == f"coverage excludes boundary {n-1}"
                        and answer["nextTest"] == f"evaluate boundary {n-1} then apply predecessor rule"
                        and answer["mechanism"] == "inspect interior"
                        and answer["evidence"] == f"synthetic/{i}/trace/3", "Lost coverage.")
            require(summary["first"] == f"boundary {n-1}" and summary["artifact"] == delta["artifact"],
                    "Wrong dependency or source.")
            out.add("history", records)
            out.add("plan_report_declaration", dict(plan=[r["facts"]["brief"] for r in records],
                    report=[{k: v for k, v in r["facts"].items() if k != "brief"} for r in records],
                    declaration=latest["target"], artifact=latest["artifact"]))
            out.add("summary", summary)
            out.add("delta", delta)
            out.add("rehydrate", latest["target"])
            out.add("shared", db.blob(summary["artifact"]))
            out.add("shared", dict(test=summary["nextTest"], avoid=summary["mechanism"]))
    return out


def verify():
    t = payloads().verify(AUDIT)
    require(2*t["summary"] <= t["plan_report_declaration"] and
            4*(t["summary"] + t["rehydrate"] + t["shared"]) <=
            3*(t["plan_report_declaration"] + t["shared"]), "Handoff gate.")
    return dict(seed=SEED, correct=20, retries=0, audit=AUDIT)


def cold(path):
    code = """from lts_research.memory.vault import archive
from tools.studies.vault_bench import fixture, Path, sys, fingerprint
item = fixture(9999, b'x' * 1048576)
with archive(Path(sys.argv[1]), 'vault-read') as db:
    assert db.resume(fingerprint(item), item['target'])['status'] == 'matched'
"""
    subprocess.run([sys.executable, "-B", "-c", code, str(path)], check=True)


def compare():
    measurements = {}
    for size in (1000, 10000):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"data"
            data = b"x"*1048576
            with archive(path, "vault", create=True) as db:
                for i in range(size-1):
                    db.append(fixture(i), b"proof trace")
                prev = fixture(size-1, step=2)
                item = fixture(size-1, data)
                ref = db.append(item, data)
                db.rebuild()
            with archive(path, "vault", write=True) as db:
                cases = dict(lookup=gated(lambda: samples(lambda: db.search("interior")), 50),
                             resume=gated(lambda: samples(lambda: db.resume(ref, item["target"])), 500),
                             rebuild=gated(lambda: samples(db.rebuild, 20), 30000))
                stats = dict(stored={p.name:p.stat().st_size for p in path.glob("*.sqlite")},
                             resumePayloadBytes=len(canonical(item)) + len(data),
                             full=samples(lambda: handoff(db.read(ref), item["actor"])),
                             delta=samples(lambda: handoff(db.read(ref), item["actor"], prev)))
            if size == 1000:
                stats["cases"] = cases
            else:
                stats["cold"] = samples(lambda: cold(path), 20)
            measurements[str(size)] = stats
    return cases, measurements
