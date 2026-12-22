"""Private append-only evidence, versioned proposals and reversible prompt trials."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import re
from contextlib import closing, contextmanager
import sqlite3

from . import evolution
from .config import check, parse
from .ledger import canonical
from .project import local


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
            db.execute("CREATE TABLE IF NOT EXISTS versions(id TEXT PRIMARY KEY, scope TEXT, data BLOB)")
        yield db


def load(db, table, scope=None):
    if db is None:
        return []
    sql = "SELECT data FROM "+table
    if scope is not None:
        sql += " WHERE scope=?"
    return [parse(raw) for raw, in db.execute(sql+" ORDER BY rowid", () if scope is None else (scope,))]


def change(db, version, status):
    if status != version["status"]:
        version["history"].append(status)
        version["status"] = status
    db.execute("UPDATE versions SET data=? WHERE id=?", (canonical(version), version["version"]))


def seen(db, problem):
    return db.execute("SELECT 1 FROM samples WHERE problem=? LIMIT 1", (problem,)).fetchone()


def schedule(root, scope, problem):
    with database(root) as db:
        versions = load(db, "versions", scope)
        if not versions:
            return None, None
        version = versions[-1]
        if version["status"] not in ("proposed", "testing", "active"):
            return None, None
        if seen(db, problem):
            return None, None
        if version["status"] == "active":
            return version, "active"
        rows = load(db, "samples", scope)
        count = sum(r["version"] == version["version"] and r["usable"] for r in rows)
        return version, ("control", "candidate", "candidate", "control")[count % 4]


def record(root, row, mode):
    scope = row["scope"]
    with database(root, write=True) as db:
        if seen(db, row["problem"]):
            row["usable"] = False
        db.execute("INSERT INTO samples VALUES(?,?,?,?)", (row["session"], scope, row["problem"], canonical(row)))
        if mode != "evolve":
            return None
        rows = load(db, "samples", scope)
        versions = load(db, "versions", scope)
        if versions and versions[-1]["status"] in ("proposed", "testing", "active"):
            version = versions[-1]
            if row["version"] == version["version"]:
                change(db, version, evolution.decision(version, rows))
            return version
        version = evolution.propose(rows, {v["signal"] for v in versions})
        if version:
            db.execute("INSERT INTO versions VALUES(?,?,?)", (version["version"], scope, canonical(version)))
            return version


def rollback(root, version_id):
    with database(root, write=True) as db:
        row = db.execute("SELECT data FROM versions WHERE id=?", (version_id,)).fetchone()
        check(row, "Unknown proposal version.")
        version = parse(row[0])
        check(version["status"] in ("active", "proposed", "testing"), "Version already retired.")
        change(db, version, "rolled-back")
        return version


def recommendations(root):
    """On-demand analysis only. Never enroll these proposals in an experiment."""
    groups = defaultdict(list)
    retired = defaultdict(set)
    proposals = []
    with database(root) as db:
        for row in load(db, "samples"):
            groups[row["scope"]].append(row)
        for version in load(db, "versions"):
            retired[version["scope"]].add(version["signal"])
    for scope, rows in groups.items():
        proposal = evolution.propose(rows, retired[scope])
        if proposal:
            proposals.append(proposal)
    return dict(suggestions=proposals, minimumDistinctProblems=3, applied=False)


def journal(root, row):
    stamp = datetime.fromtimestamp(row["end"], timezone.utc)
    name = f"vault/observer/{stamp:%Y-%m-%d}.md"
    path = local(root, name)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    costs = {}
    for turn in row["turns"]:
        role = turn["role"]
        cost = costs.setdefault(role, [0, 0])
        cost[0] += turn["seconds"]
        cost[1] += turn["gross"]
    steps = []
    for role, (seconds, gross) in costs.items():
        task = row["tasks"].get(role, "")[:6]
        skill = row["skills"].get(role)
        guide = f" {skill.split('/')[-1]}@{row['skillVersions'][role][:6]}" if skill else ""
        steps.append(f"{role}{'@'+task if task else ''}{guide} {seconds:.1f}s/{gross}")
    key = re.sub(r"[^a-zA-Z0-9._/-]", "_", row["key"])
    tag = (row["arm"]+"@"+row["version"][:8]) if row["arm"] else "baseline"
    if not row["usable"]:
        tag += " (excluded)"
    signal = ", ".join(row["signals"]) or "no signal"
    line = (f"- {stamp:%H:%M} `{key}` d{row['difficulty']} · {' → '.join(steps)} · "
            f"{row['seconds']:.1f}s/{row['gross']} · {row['lesson']} · {signal} · {tag} · "
            f"`{row['session'][:8]}`\n")
    header = f"# {stamp:%Y-%m-%d} UTC · task and skill versions · seconds/gross tokens\n\n"
    with path.open("a", encoding="utf8") as stream:
        stream.write(("" if stream.tell() else header)+line)
    return name


def status(root, mode):
    if mode == "off":
        return dict(mode=mode, enabled=False)
    with database(root) as db:
        rows = load(db, "samples")
        versions = load(db, "versions") if mode != "observe" else []
    roles = {}
    for row in rows:
        for turn in row["turns"]:
            data = roles.setdefault(turn["role"], dict(turns=0, seconds=0, gross=0))
            data["turns"] += 1
            data["seconds"] += turn["seconds"]
            data["gross"] += turn["gross"]
    return dict(mode=mode, enabled=True, metrics=evolution.metrics(rows), roles=roles,
                signals=dict(Counter(signal for row in rows for signal in row["signals"])),
                versions=versions, recent=rows[-5:])
