"""Fresh-process and warm local shortlist timing after import. Only synthetic files."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import fixtures
from .benchmark import distribution, peak_rss
from .catalogue import Catalogue, SQLite, build
from .config import fingerprint, parse
from .evaluation import ARMS, TEAMS, trial
from .holdout import COUNT
from .ledger import canonical, require
from .reads import Reads
from .search import Search
from .store import Store
from .trials import Payloads, gated, samples, time_call


def lookup(directory, arm, n=1):
    """Cold means a fresh interpreter. Filesystem caches remain in their normal state."""
    if arm == "full":
        source = Catalogue(fixtures.REVISION, parse((directory/"flat.json").read_bytes()))
    else:
        source = SQLite(directory/"index.sqlite")
    with Store(directory/"config") as db, Reads() as reads:
        run = db.bind({})
        run["permissions"]["output"] = arm
        # Keep the plain-file reference on the frozen uncached full scan.
        run["permissions"]["performance"]["cache"] = arm != "full"
        run["moduleDigest"] = fingerprint(run["permissions"])
        search = Search(source, run, "researcher", "synthetic", reads)

        def first():
            page = search.call("search", dict(query="graph"))
            ids = [row["id"] if arm == "full" else row[0] for row in page["rows"]]
            require(len(ids) == 5, "Missing results.")
            return dict(pin=page["pin"], ids=ids, total=page["total"], more=page["more"])
        result = first()
        if n > 1:
            def repeat():
                require(first() == result, "Stale cached result.")
            timings = samples(repeat, n)
            require(reads.fetches == (n+6 if arm == "full" else 1), "Unexpected warm reads.")
            return timings
        return dict(answer=result, peak=peak_rss())


def child(*args):
    return parse(subprocess.check_output([sys.executable, "-B", "-m", "lts_research.evaluation_timing", *args],
                                         timeout=90))


def shortlists():
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        rows = [dict(r, status="open") for r in fixtures.catalogue()]
        flat = Catalogue(fixtures.REVISION, rows)
        (directory/"flat.json").write_bytes(canonical(rows))
        build(directory/"index.sqlite", flat)
        with Store(directory/"config") as db:
            db.bind({})
        expected = lookup(directory, "full")["answer"]
        require(lookup(directory, "adaptive")["answer"] == expected, "Unequal shortlist.")
        peaks = {a: 0 for a in ARMS}
        baseline = []

        def cold():
            times = {a: [] for a in ARMS}
            for i in range(20):
                for arm in (ARMS if i % 2 == 0 else ARMS[::-1]):
                    result, ns = time_call(lambda: child("shortlist", arm, tmp))
                    require(result["answer"] == expected, "Cold result mismatch.")
                    times[arm].append(ns)
                    peaks[arm] = max(peaks[arm], result["peak"])
            baseline.append(distribution(times["full"]))
            return distribution(times["adaptive"])

        cases = dict(cold=gated(cold, 2000),
                     warm=gated(lambda: lookup(directory, "adaptive", 100), 100))
        return cases, dict(rows=len(rows), answer=expected, referenceCold=baseline, peakBytes=peaks,
                           referenceWarm=lookup(directory, "full", 100), externalReads=0,
                           bytes={f.name: f.stat().st_size for f in directory.iterdir() if f.is_file()})


def resources():
    return {t+"."+a: child("peak", a, t) for t in TEAMS for a in ARMS}


if __name__ == "__main__":
    op, arm, arg = sys.argv[1:]
    if op == "shortlist":
        result = lookup(Path(arg), arm)
    elif op == "peak":
        out = Payloads()
        for i in range(COUNT):
            trial(i, arg, arm, out)
        result = peak_rss()
    else:
        raise ValueError("Unknown measurement.")
    print(canonical(result).decode())
