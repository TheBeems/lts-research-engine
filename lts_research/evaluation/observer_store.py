"""Private observations of actual research and measured costs."""
from collections import Counter
from contextlib import closing, contextmanager
import sqlite3

from lts_research.config import parse
from lts_research.ledger import canonical
from lts_research.project import local


@contextmanager
def database(root, *, write=False):
    path = local(root, "vault/observer.sqlite")
    if not write and not path.exists():
        yield None
        return
    with closing(sqlite3.connect(path.as_uri()+("?mode=rwc" if write else "?mode=ro"),
                                 uri=True, timeout=1)) as db, db:
        if write:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS samples(id TEXT PRIMARY KEY, scope TEXT, problem TEXT, data BLOB)")
            db.execute("CREATE INDEX IF NOT EXISTS roots ON samples(problem)")
            db.execute("CREATE INDEX IF NOT EXISTS cohort ON samples(scope)")
        yield db


def load(db, table, scope=None):
    if db is None:
        return []
    if table == "versions" and not db.execute("SELECT 1 FROM sqlite_master WHERE name='versions'").fetchone():
        return []
    sql = "SELECT data FROM "+table
    if scope is not None:
        sql += " WHERE scope=?"
    return [parse(raw) for raw, in db.execute(sql+" ORDER BY rowid", () if scope is None else (scope,))]


def seen(db, problem):
    return db.execute("SELECT 1 FROM samples WHERE problem=? LIMIT 1", (problem,)).fetchone()


def record(root, row):
    scope = row["scope"]
    with database(root, write=True) as db:
        if seen(db, row["problem"]):
            row["usable"] = False
            row["repeatedProblem"] = True
        db.execute("INSERT INTO samples VALUES(?,?,?,?)", (row["session"], scope, row["problem"], canonical(row)))


def metrics(rows):
    n = len(rows)
    reviewed = sum(r["lesson"] == "reviewed" for r in rows)
    seconds = sum(r["seconds"] for r in rows)
    gross = sum(r["gross"] for r in rows) if all(r["gross"] is not None for r in rows) else None
    return dict(attempts=n, reviewed=reviewed, seconds=seconds, gross=gross,
                perHour=3600*reviewed/seconds if seconds else None,
                perMillion=1_000_000*reviewed/gross if gross else None)


def status(root, mode):
    if mode == "off":
        return dict(mode=mode, enabled=False)
    with database(root) as db:
        rows = load(db, "samples")
    roles = {}
    for row in rows:
        for turn in row["turns"]:
            data = roles.setdefault(turn["role"], dict(turns=0, seconds=0, gross=0))
            data["turns"] += 1
            data["seconds"] += turn["seconds"]
            data["gross"] += turn["gross"]
    from lts_research.research.proof_progress import metrics as progress_metrics, sample
    progress = []
    for row in rows:
        if row["family"] == "desk":
            p = row.get("proofProgress")
            progress.append(sample(round_id=row["round"], target=row.get("proofProgressTarget", row["problem"]),
                revision=row.get("proofProgressRevision"), comparable=None, progress=p,
                seconds=p.get("researchSeconds") if p else None, reviewed=row.get("proofProgressReviewed", False)))
    return dict(mode=mode, enabled=True, metrics=metrics(rows), roles=roles,
                signals=dict(Counter(signal for row in rows for signal in row["signals"])),
                recent=rows[-5:], proofProgress=progress_metrics(progress))
