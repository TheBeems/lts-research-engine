"""A small private shortlist. Saved rows are hints, never eligibility evidence."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
from time import time
from urllib.parse import quote

from lts_research import project
from lts_research.lts.collection_targets import exact
from lts_research.config import check
from lts_research.lts.public_evidence import DESK, PublicEvidence
from lts_research.lts.screen import sha

CATALOGUE = "https://github.com/google-deepmind/formal-conjectures"
PATH = "workspace/live-shortlist.sqlite"
LIMIT = 12
PAGE = 40
LOOKAHEAD = LIMIT


def public_id(value):
    check(isinstance(value, str) and 0 < len(value) <= 200, "Invalid public target ID.")
    return exact(value)


def observation(row, expected):
    """Verify identity and fresh status; never infer availability from missing fields."""
    check(isinstance(row, dict) and row.get("id") == expected, "Wrong live problem.")
    check(all(type(row.get(k)) is bool for k in ("solved", "blocked"))
          and type(row.get("liveAgents")) is int and row["liveAgents"] >= 0
          and "solution" in row, "Incomplete live problem status.")
    check(row.get("proofFile") == f"proofs/{expected}.lean", "Unexpected live proof path.")
    if row["solved"] or row["solution"] is not None:
        return "solved"
    if row["blocked"] or row["liveAgents"] or any(row.get(k) for k in
            ("claimed", "pending", "flagged", "misstated", "editorialHold", "held")):
        return "unavailable"
    return "open"


def fetch_status(public, node):
    return observation(public.json(DESK, "/api/problems/" + quote(public_id(node), safe="")), node)


def candidates(public, kind, offset, observed_at):
    check(kind in ("known", "open") and type(offset) is int and 0 <= offset <= 100_000,
          "Invalid shortlist discovery window.")
    page = public.json(DESK, "/api/problems", kind=kind, offset=offset, limit=PAGE)
    check(isinstance(page, dict), "Invalid live catalogue page.")
    upstream = page.get("upstream")
    check(isinstance(upstream, dict) and upstream.get("repo") == CATALOGUE, "Unexpected listing repository.")
    revision = sha(upstream.get("commit"))
    total, items = page.get("total"), page.get("items")
    check(type(total) is int and total >= 0 and isinstance(items, list)
          and len(items) == min(PAGE, max(0, total-offset))
          and page.get("offset", offset) == offset, "Incomplete shortlist discovery page.")
    seen, rows = set(), []
    for item in items:
        check(isinstance(item, dict), "Invalid live catalogue entry.")
        node = public_id(item.get("id"))
        check(node not in seen and all(type(item.get(k)) is bool for k in ("solved", "pending", "claimed"))
              and type(item.get("liveAgents")) is int and item["liveAgents"] >= 0,
              "Inconsistent live catalogue page.")
        seen.add(node)
        if (item.get("kind") not in ("open", "known", "warmup", "step")
                or any(item.get(k) for k in ("solved", "pending", "claimed", "liveAgents",
                                             "blocked", "flagged", "misstated", "editorialHold"))):
            continue
        difficulty = item.get("difficulty")
        check(type(difficulty) is int and difficulty >= 0, "Invalid difficulty.")
        rows.append((node, difficulty, f"live-{kind}", revision, observed_at))
    return sorted(rows, key=lambda row: (row[1], row[0]))[:LIMIT]


def save(root, rows):
    path = project.local(root, PATH)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS queue (id TEXT PRIMARY KEY, difficulty INTEGER, "
                   "source TEXT NOT NULL, revision TEXT, observed_at INTEGER NOT NULL)")
        db.executemany("INSERT INTO queue VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                       "difficulty=excluded.difficulty, source=excluded.source, revision=excluded.revision, "
                       "observed_at=excluded.observed_at WHERE excluded.observed_at>=queue.observed_at "
                       "AND (queue.source!='exact' OR excluded.source='exact')", rows)
        db.execute("DELETE FROM queue WHERE id NOT IN (SELECT id FROM queue ORDER BY "
                   "source='exact' DESC, difficulty, observed_at DESC, id LIMIT ?)", (LIMIT,))


def read(root):
    path = project.local(root, PATH)
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(
            "SELECT * FROM queue ORDER BY source='exact' DESC, difficulty, observed_at DESC, id LIMIT ?", (LIMIT,))]


def drop(root, node):
    node = public_id(node)
    path = project.local(root, PATH)
    if path.exists():
        with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db, db:
            db.execute("DELETE FROM queue WHERE id=?", (node,))


def next_candidate(root, public):
    """A bounded, live read of the head only; never claim, reserve or launch."""
    skipped = []
    for row in read(root)[:LOOKAHEAD]:
        node = public_id(row["id"])
        status = fetch_status(public, node)
        if status == "open":
            return dict(status="candidate", candidate=row, checkedAt=int(time()), skipped=skipped,
                        eligible=False, next="Pin the exact declaration and check desk and PR evidence.")
        skipped.append(dict(id=node, status=status))
    return dict(status="empty", candidate=None, skipped=skipped, eligible=False)


def commands(groups):
    parser = groups.add_parser("queue", help="keep a short local list from live LTS; never start research")
    sub = parser.add_subparsers(dest="action", required=True)
    refresh = sub.add_parser("refresh", help="read one bounded page from the live LTS catalogue")
    refresh.add_argument("--kind", choices=("known", "open"), default="known")
    refresh.add_argument("--offset", type=int, default=0)
    sub.add_parser("list", help="list saved candidates without calling LTS")
    sub.add_parser("next", help="check shortlisted candidates until the first available one, without taking a lease")
    for action in ("add", "drop"):
        sub.add_parser(action).add_argument("id")


def execute(args):
    from lts_research.store import Store
    check(args.config_dir is None and args.project is not None, "Choose a private project with --project.")
    root = project.project_root(Path(args.project))
    with Store(project.settings(root)) as db:
        access = db.bind({})["permissions"]
    if args.action == "drop":
        drop(root, args.id)
    if args.action in ("list", "drop"):
        return dict(candidates=read(root), current=False, eligible=False)
    public = PublicEvidence(access)
    if args.action == "next":
        return next_candidate(root, public)
    if args.action == "add":
        node = public_id(args.id)
        check(fetch_status(public, node) == "open", "Exact problem is no longer available.")
        rows = [(node, None, "exact", None, int(time()))]
    else:
        rows = candidates(public, args.kind, args.offset, int(time()))
    save(root, rows)
    return dict(candidates=read(root), discovered=len(rows), current=False, eligible=False)
