"""Versioned, local-only proof maps. No allocation, network, or proof authority."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import sys

from lts_research import project
from lts_research.config import check, fields, parse
from lts_research.ledger import canonical, digest
from lts_research.store import Store

READ = {"show", "history", "graph", "progress", "costs", "dashboard", "inventory", "brief", "panel"}
WRITE = {"create", "node", "revise", "route", "review", "link", "charge", "receipt", "reconstruct"}
READ.update(("pilot", "rubric", "ratings"))
WRITE.add("rate")
WRITE.update(("seal", "reveal", "plan", "synthesize", "challenge", "halt"))
LIMIT = 2**20
STUDY_READ = {"questions", "comparison", "design", "analysis"}
STUDY_WRITE = {"sample", "predict", "disclose", "register", "enroll", "observe", "preset"}


def commands(groups):
    cmd = groups.add_parser("proof-map", help="inspect or extend private proof maps from JSON stdin")
    cmd.add_argument("action", choices=sorted(READ | WRITE))
    cmd.add_argument("key", help="local map ID")
    cmd.add_argument("--at", type=int, help="snapshot to read or expected current version to update")
    study = groups.add_parser("proof-study", help="frozen private comparative studies")
    study.add_argument("action", choices=sorted(STUDY_READ | STUDY_WRITE))
    study.add_argument("key")
    study.add_argument("--at", type=int)


def ident(value):
    check(isinstance(value, str) and re.fullmatch("[a-z][a-z0-9_-]{0,63}", value), "Invalid local ID.")
    return value


def note(value):
    check(isinstance(value, str) and value.strip() and len(value) <= 4096 and
          all(c.isprintable() or c == "\n" for c in value), "Expected a short, nonempty statement.")
    return value


def sha(value):
    check(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "Expected SHA-256.")
    return value


def statement(data):
    fields(data, ("target", "revision", "statement"))
    note(data["target"])
    note(data["statement"])
    check(isinstance(data["revision"], str) and re.fullmatch("[0-9a-f]{40}", data["revision"]),
          "Pin the exact source commit.")


def change(state, action, data, root):
    if action == "rate":
        from lts_research.evaluation.proof_rubric import record
        record(state, data)
        return state
    if action in ("plan", "synthesize", "challenge", "halt"):
        from lts_research.evaluation.proof_pilot import advance
        advance(state, action, data)
        return state
    if action in ("seal", "reveal"):
        from lts_research.evaluation.proof_panel import panel
        panel(state, action, data)
        return state
    if action in ("node", "route", "review", "reconstruct"):
        state.pop("panel", None)
        state.pop("pilot", None)
    if action == "reconstruct":
        from lts_research.evaluation.proof_history import reconstruct
        reconstruct(state, data)
        return state
    if action == "receipt":
        from lts_research.evaluation.proof_dashboard import receipt
        receipt(state, data)
        return state
    if action == "charge":
        from lts_research.evaluation.proof_cost import charge
        charge(state, data)
        return state
    if action == "link":
        from lts_research.research.proof_links import link
        link(root, state, data)
        return state
    if action == "create":
        statement(data)
        return dict(schema=1, root=data, nodes={})
    if action == "revise":
        statement(data)
        check(data["target"] == state["root"]["target"] and data != state["root"], "Expected a changed root.")
        # Never carry conclusions or assessments into a different theorem.
        return dict(schema=1, root=data, nodes={})
    if action == "review":
        from lts_research.research.proof_graph import attest
        attest(state, data)
        return state
    state.pop("reviews", None)
    state.pop("receipts", None)
    if action == "route":
        from lts_research.research.proof_graph import connect
        connect(state, data)
        return state
    fields(data, ("id", "claim", "assumptions", "author", "status"), ("reason",))
    key = ident(data["id"])
    check(key != "root", "Reserved theorem ID.")
    ident(data["author"])
    note(data["claim"])
    note(data["assumptions"])
    check(data["status"] in ("open", "working", "partial", "blocked", "candidate", "refuted", "superseded"),
          "Use evidence and review for stronger claims.")
    if data["status"] not in ("open", "working") or "reason" in data:
        note(data.get("reason"))
    state["nodes"][key] = data
    return state


def read(db, key, version):
    row = db.execute("SELECT data, hash FROM snapshots WHERE name=? AND version=?", (key, version)).fetchone()
    check(row and digest(row[0]) == row[1], "Snapshot missing or damaged.")
    return parse(row[0])


def run(root, access, action, key, at=None, data=None):
    ident(key)
    study = action in STUDY_READ | STUDY_WRITE
    if study:
        key = "study/"+key
    write = action in WRITE | STUDY_WRITE
    check(write or action in READ | STUDY_READ, "Unknown proof map action.")
    check(access["storage"] in (("vault",) if write else ("vault", "vault-read")), "Check Vault access.")
    path = project.local(root, "vault/proof-maps.sqlite")
    for suffix in ("-journal", "-shm", "-wal"):
        project.local(root, "vault/proof-maps.sqlite" + suffix)
    check(write or path.is_file(), "No proof maps.")
    with closing(sqlite3.connect(path.as_uri() + ("?mode=rwc" if write else "?mode=ro"),
                                 uri=True, timeout=2)) as db, db:
        if write:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS snapshots(name TEXT, version INTEGER, action TEXT,"
                       "data BLOB, hash TEXT, PRIMARY KEY(name, version))")
        latest = db.execute("SELECT MAX(version) FROM snapshots WHERE name=?", (key,)).fetchone()[0] or 0
        if action == "history":
            check(at is None and latest, "History requires an existing map without --at.")
            return [dict(version=v, action=a, sha256=h) for v, a, h in db.execute(
                "SELECT version, action, hash FROM snapshots WHERE name=? ORDER BY version", (key,))]
        if not write:
            version = latest if at is None else at
            state = read(db, key, version)
            if study:
                if action in ("design", "analysis"):
                    from lts_research.evaluation.proof_study import summary
                    check(state["kind"] == "prospective", "Select a prospective study.")
                    return dict(version=version, **(state if action == "design" else summary(state)))
                from lts_research.evaluation.proof_replay import report
                return dict(version=version, **report(state, action))
            if action in ("rubric", "ratings"):
                from lts_research.evaluation.proof_rubric import ratings, rubric
                return dict(version=version, **(rubric() if action == "rubric" else ratings(state)))
            if action == "pilot":
                from lts_research.evaluation.proof_pilot import status
                return dict(version=version, **status(state))
            if action in ("brief", "panel"):
                from lts_research.evaluation.proof_panel import brief, compare
                return dict(version=version, **(brief if action == "brief" else compare)(state))
            if action == "inventory":
                from lts_research.evaluation.proof_history import inventory
                return dict(version=version, **inventory(state))
            if action == "dashboard":
                from lts_research.evaluation.proof_dashboard import dashboard
                return dict(version=version, **dashboard(state))
            if action == "costs":
                from lts_research.evaluation.proof_cost import costs
                return dict(version=version, **costs(state))
            if action == "progress":
                from lts_research.research.proof_links import summary
                return dict(version=version, **summary(state))
            if action == "graph":
                from lts_research.research.proof_graph import report
                return dict(version=version, **report(state))
            return dict(version=version, state=state)
        if action in ("create", "sample", "register", "preset"):
            check(not latest and at is None, "Map already exists or unexpected --at.")
        else:
            check(latest and at == latest, "Supply --at with the current version. Reload before editing.")
        state = read(db, key, latest) if latest else {}
        if action == "preset":
            from lts_research.evaluation.proof_contrasts import prepare
            updated = prepare(data)
        elif action == "register":
            from lts_research.evaluation.proof_study import register
            updated = register(data)
        elif action in ("enroll", "observe"):
            from lts_research.evaluation.proof_study import enroll, observe, reserve
            check(state["kind"] == "prospective", "Select a prospective study.")
            if action == "enroll":
                enroll(state, data)
                reserve(db, [data["question"]["target"]])
            else:
                observe(state, data)
            updated = state
        elif study:
            from lts_research.evaluation.proof_replay import record, sample
            updated = sample(data) if action == "sample" else state
            if action == "sample":
                from lts_research.evaluation.proof_study import reserve
                reserve(db, [case["question"]["target"] for case in updated["cases"].values()])
            else:
                record(updated, action, data)
        else:
            updated = change(state, action, data, root)
        raw = canonical(updated)
        db.execute("INSERT INTO snapshots VALUES(?,?,?,?,?)", (key, latest+1, action, raw, digest(raw)))
        return dict(version=latest+1, sha256=digest(raw))


def execute(args):
    root = project.project_root(Path(args.project or Path.cwd()))
    with Store(project.settings(root), readonly=True) as db:
        access = db.bind({})["permissions"]
    data = None
    if args.action in WRITE | STUDY_WRITE:
        raw = sys.stdin.buffer.read(LIMIT+1)
        check(len(raw) <= LIMIT, "Maximum map input is one MiB.")
        data = parse(raw)
    return run(root, access, args.action, args.key, args.at, data)
