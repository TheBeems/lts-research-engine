"""Exercise the local engine for one hour. All inputs and settings are synthetic."""
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time

from tools.studies.benchmark import peak_rss
from lts_research.lts.catalogue import Catalogue
from lts_research.ledger import canonical, require
from lts_research.lts.reads import Reads
from lts_research.research.scheduler import simulate
from lts_research.lts.search import Search
from lts_research.store import Store
from lts_research.evaluation.target_fixture import demo
from lts_research.lts.targets import Graph


def exercise(seconds=3600, interval=1):
    original = set(threading.enumerate())
    graph = Graph(demo())
    rows = [dict(id=str(n), decl=f"Demo.{n}", source="synthetic", status="open",
                 text=f"fixture-{n:03}") for n in range(256)]
    source = Catalogue("synthetic-v1", rows)
    started = time.monotonic()
    samples = []
    cycles = peak = 0
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store, Reads(capacity=64) as reads:
        runs = [store.bind(dict(profileId="deep-research", teamId=team))
                for team in ("solo", "balanced", "advanced")]
        sessions = [Search(source, run, "scout", "private-test", reads) for run in runs]
        while time.monotonic()-started < seconds:
            i = cycles % 3
            q = f"fixture-{cycles%256:03}"
            tickets = [sessions[i].submit("search", {"query":q}) for _ in range(5)]
            require(all(t.result()["total"] == 1 for t in tickets), "Lost synthetic match.")
            report = simulate(graph, runs[i], "catalogue/alpha/r/x", 6000, 900,
                              cancel="gap" if cycles % 7 == 0 else None)
            require(not report["active"] and not report["ledger"]["held"], "Leaked simulation.")
            cycles += 1
            peak = max(peak, len(reads.cache))
            require(peak <= reads.capacity, "Cache limit exceeded.")
            elapsed = time.monotonic()-started
            if elapsed >= len(samples)*60:
                samples.append(dict(elapsed=round(elapsed, 2), cycles=cycles, cache=len(reads.cache),
                                    threads=len(set(threading.enumerate())-original), peakBytes=peak_rss()))
            time.sleep(min(interval, max(0, seconds-elapsed)))
    workers = len(set(threading.enumerate())-original)
    require(not workers and not reads.pending and cycles > 0, "Workers still running.")
    return dict(elapsed=time.monotonic()-started, cycles=cycles, fetches=reads.fetches,
                peakCache=peak, peakBytes=peak_rss(), orphanThreads=workers, errors=0, series=samples)


if __name__ == "__main__":
    print(canonical(exercise()).decode())
