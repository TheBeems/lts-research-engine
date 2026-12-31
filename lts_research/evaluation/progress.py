"""Local operational measurements. Never infer scientific credit from a private record."""
from contextlib import closing
import sqlite3

from lts_research import project
from lts_research.research import sessions
from lts_research.config import parse


def progress(root):
    path = project.local(root, "vault/sessions.sqlite")
    rows = []
    if path.exists() and path.stat().st_size:
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            for (raw,) in db.execute("SELECT data FROM research_sessions ORDER BY rowid"):
                state = parse(raw)
                row = sessions.report(state)
                charge = row["tokens"]
                review = [task for task in row["tasks"].values() if task["role"] == "proof_reviewer"]
                drop = row["opening"]-row["closing"] if row["closed"] and row["closing"] is not None else None
                rows.append(dict(session=row["session"], profile=row["profile"], team=row["team"],
                                 mode=row["mode"], strategy=row["strategy"], closed=row["closed"],
                                 usageKnown=charge is not None, netTokens=charge, cachedTokens=row["cached"],
                                 grossTokens=charge+row["cached"] if charge is not None else None,
                                 observedDrop=drop if drop is not None and drop >= 0 else None,
                                 reviewResponses=sum(t["status"] == "ok" for t in review),
                                 interrupted=bool(row["coverage"]["transportLosses"])))
    known = all(row["usageKnown"] and row["closed"] for row in rows)
    return dict(rounds=len(rows), sessions=rows, closed=sum(row["closed"] for row in rows),
                grossTokens=sum(row["grossTokens"] for row in rows) if known else None,
                missingUsage=sum(not row["usageKnown"] for row in rows),
                official=None, points=None, mode="observe", changedSettings=False,
                nextAction="Use verified outcome receipts to compare scientific yield." if known else
                           "Reconcile missing usage before comparing efficiency.")


def commands(groups):
    groups.add_parser("learning").add_subparsers(dest="action", required=True).add_parser("progress")


def execute(args):
    from lts_research.config import check
    from lts_research.evaluation.decisions import enabled
    from lts_research.store import Store
    check(args.project, "Use a private project.")
    with Store(project.settings(args.project), readonly=True) as db:
        run = db.bind({})
    check(enabled(run), "Learning disabled.")
    return progress(args.project) | dict(mode=run["permissions"]["learning"])
