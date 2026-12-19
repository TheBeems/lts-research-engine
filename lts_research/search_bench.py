"""S04 literal reference, read sharing and opt-in real local provider timing."""
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import tracemalloc

from . import fixtures
from .benchmark import distribution
from .catalogue import Catalogue, SQLite, build, from_snapshot
from .config import fingerprint, parse
from .ledger import canonical, require
from .reads import Reads
from .search import Search
from .store import Store
from .target_fixture import population, record
from .trials import Payloads, gated, samples, time_call

LIMITS = {"4000": (20, 320), "40000": (75, 320)}
AUDIT = dict(sha256="503ebea949375417ede64f7e8fef1692e750152660a69ec4b92c072c6185d67a",
             tokens=dict(full=13744, adaptiveAll=13766, compact0=2191, compact1=5584,
                         compact2=8708, compact3=11844, compact4=14951, compact5=18064))


def corpus(n):
    rows = []
    for i, original in enumerate(fixtures.catalogue()):
        rows.append(dict(original, status="open",
                         record=record("catalogue/" + original["id"], claim=original["text"])))
    for i in range(len(rows), n):
        base = rows[i % 4000]
        key = f"p{i:04}"
        value = base["text"].split(" unique-")[0] + f" unique-{i:04}"
        rows.append(dict(id=key, text=value, decl=f"Decl.{i}", source=f"source/{i}", status="open",
                         record=record("catalogue/" + key, claim=value)))
    return Catalogue(fixtures.REVISION, rows[:n])


def session(source, run, reads, mode):
    access = dict(run["permissions"], output=mode)
    settings = dict(run, permissions=access, moduleDigest=fingerprint(access))
    return Search(source, settings, "researcher", "public", reads)


def payloads(encode=None):
    audit = Payloads(encode)
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store, Reads() as reads:
        flat = corpus(4000)
        full, compact, adaptive = [session(flat, store.bind({}), reads, mode)
                                   for mode in ("full", "compact", "adaptive")]
        for query in fixtures.QUERIES:
            args = dict(query=query)
            page = full.call("search", args)
            audit.add("full", page)
            audit.add("adaptiveAll", adaptive.call("search", dict(query=query, details=5)))
            small = compact.call("search", args)
            for k in (0, 1, 2, 3, 4, 5):
                label = "compact" + str(k)
                audit.add(label, small)
                for row in small["rows"][:k]:
                    audit.add(label, compact.call("detail", {"id": row[0]}))
    return audit


def parity(source, flat):
    answers = []
    for q in fixtures.QUERIES:
        for offset in (0, 5):
            actual = source.search(q, offset, 5)
            require(actual == flat.search(q, offset, 5), "Search mismatch.")
            answers.append(actual)
    return fingerprint(answers)


def verify():
    tokens = payloads().verify(AUDIT)
    require(2 * tokens["compact1"] <= tokens["full"]
            and tokens["adaptiveAll"] * 100 <= tokens["full"] * 105, "Projection regression.")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "demo.sqlite"
        flat = corpus(4000)
        build(path, flat)
        return dict(verified=True, seed=fixtures.SEED, catalogue=flat.pin, audit=AUDIT,
                    answer=parity(SQLite(path), flat), queries=len(fixtures.QUERIES))


def replay(search):
    for query in fixtures.QUERIES:
        for _ in range(5):
            search(query)
    return distribution([time_call(lambda: search(q))[1] for _ in range(20) for q in fixtures.QUERIES])


def contention(source, run, shared):
    with Reads() as reads:
        run["permissions"]["performance"].update(cache=False, shareReads=shared)
        clients = [session(source, run, reads, "full") for _ in range(5)]
        original = source.search
        gate = Event()

        def wait(*args):
            require(gate.wait(5), "Barrier timed out.")
            return original(*args)

        def group():
            gate.clear()
            tickets = [client.submit("search", dict(query="graph")) for client in clients]
            gate.set()
            result = [t.result() for t in tickets]
            require(all(r == result[0] for r in result), "Inconsistent shared result.")

        source.search = wait
        try:
            elapsed = samples(group)
            tracemalloc.start()
            try:
                group()
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
        finally:
            source.search = original
        expected = 1 if shared else 5
        require(reads.fetches == 106 * expected, "Wrong underlying fetch count.")
        return dict(fetchesPerGroup=expected, latency=elapsed, peakPythonBytes=peak)


def target_reuse(tmp):
    snapshot = population()
    path = Path(tmp) / "targets.json"
    db = Path(tmp) / "targets.sqlite"
    path.write_bytes(canonical(dict(snapshot=snapshot, sha256=fingerprint(snapshot))))
    flat = from_snapshot(path)
    build(db, flat)
    key = "extra/2499/R1/R2"

    def cold():
        out = subprocess.check_output([sys.executable, "-B", "-m", "lts_research",
                                       "--config-dir", tmp, "catalogue", "detail", db, key, "--pin", flat.pin])
        require(parse(out)["item"] == flat.detail(key), "Wrong indexed declaration.")

    return dict(cold=samples(cold, 20), bytes=db.stat().st_size, pin=flat.pin)


def compare():
    cases, notes = {}, {}
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store, Reads() as reads:
        run = store.bind({})
        run["permissions"]["performance"]["cache"] = False
        for label, (limit, _) in LIMITS.items():
            path = Path(tmp) / (label + ".sqlite")
            flat = corpus(int(label))
            _, duration = time_call(lambda: build(path, flat))
            native = SQLite(path)
            answer = parity(native, flat)
            sql, params = native.where("graph")
            with closing(sqlite3.connect(path)) as db:
                def explain():
                    return [r[3] for r in db.execute(
                        "EXPLAIN QUERY PLAN " + native.page_sql(sql), params + (5, 0))]
                before = explain()
                db.execute("ANALYZE")
                after = explain()
            client = session(native, run, reads, "compact")
            def search(q):
                return client.call("search", {"query": q})
            cases[label] = gated(lambda: replay(search), limit)
            notes[label] = dict(build_ns=duration, answer=answer, bytes=path.stat().st_size,
                                before=before, after=after, pin=flat.pin,
                                scan=replay(lambda q: flat.search(q, 0, 5)))
            def cold():
                data = subprocess.check_output([sys.executable, "-B", "-m", "lts_research",
                                                "--config-dir", tmp, "catalogue", "detail", path, "p0197"])
                require(parse(data)["item"] == flat.detail("p0197"), "Cold ID mismatch.")
            notes[label]["cold"] = samples(cold, 20)
        notes["shared"] = contention(native, run, True)
        notes["isolated"] = contention(native, run, False)
        notes["s03"] = target_reuse(tmp)
    return cases, notes


def hawktalk():
    """Optional experiment. Run in an isolated environment with the external lts-mcp package installed."""
    from lts_mcp import __version__, db
    from .hawktalk import Hawktalk
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "hawk.sqlite"
        flat = corpus(4000)
        with closing(db.connect(path)) as conn:
            db.upsert_problems(conn, [dict(id=r["id"], title=r["text"], source=r["source"],
                                           kind="open") for r in flat.rows], now=1)

        def launch():
            with Hawktalk(path):
                pass

        startup = samples(launch, 20)
        with Hawktalk(path) as hawk:
            shared = ("prime", "graph", "bounded", "sparse", "absent")
            for query in shared:
                for offset in (0, 5):
                    a, b = hawk.search(query, offset, 5), flat.search(query, offset, 5)
                    def keys(page):
                        return (page["total"], page["more"],
                                [(r["id"], r["source"], r["status"]) for r in page["rows"]])
                    require(keys(a) == keys(b), "Provider mismatch on shared subset.")
            warm = replay(lambda q: hawk.search(q, 0, 5))
            return dict(version=__version__, startup=startup, warm=warm, shared=shared, pin=flat.pin)


if __name__ == "__main__":
    print(canonical(hawktalk()).decode())
