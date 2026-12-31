"""Private, one-shot retry budget for a directly observed named desk busy incident.

No network dispatch, sleeps, publication or lease credentials. Returning a
new retry intent is atomic; reading or replaying this journal cannot reissue it.
"""
from contextlib import contextmanager, closing
from pathlib import Path
import re
import secrets
import sqlite3
import stat

from lts_research.config import ConfigError, check
from lts_research.ledger import canonical, digest
from lts_research.project import local, project_root

MAX_DB = 16 * 1024 * 1024
TABLE = """CREATE TABLE IF NOT EXISTS retry (
    key TEXT PRIMARY KEY, binding TEXT NOT NULL, first_digest TEXT NOT NULL,
    first_kind TEXT NOT NULL, holder_id INTEGER NOT NULL, due INTEGER NOT NULL,
    state TEXT NOT NULL, intent TEXT, issued INTEGER, second_digest TEXT)"""


@contextmanager
def transaction(root):
    root = project_root(Path(root))
    path = local(root, "workspace/desk-busy-retry-v2.sqlite")
    check(path.parent.is_dir(), "Missing private workspace.")
    for suffix in ("", "-journal", "-wal", "-shm"):
        candidate = local(root, "workspace/" + path.name + suffix)
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        check(suffix in ("", "-journal") and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
              and info.st_size <= MAX_DB, "Invalid or oversized private retry journal or sidecar.")
    try:
        with closing(sqlite3.connect(path, timeout=5, isolation_level=None)) as db:
            db.row_factory = sqlite3.Row
            db.execute(TABLE)
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                check(db.execute("PRAGMA page_count").fetchone()[0]*db.execute("PRAGMA page_size").fetchone()[0]
                      <= MAX_DB, "Private retry journal too large; stop and reconcile.")
            except BaseException:
                db.rollback()
                raise
            else:
                db.commit()
    except sqlite3.Error:
        raise ConfigError("Private retry journal unavailable. Reconcile; do not issue another request.") from None


def identity(packet, target, holder_id):
    # No private proof/body/lease bytes in the journal. A candidate cannot
    # obtain another retry budget by changing its review or first response.
    # The actual desk node, owner and candidate identify the incident.
    # Changing model, agent, catalogue qualifier or review cannot mint a
    # second retry budget; all remain part of the stronger binding below.
    key = digest(canonical(dict(node=".".join(target.split("/")[1:]),
                                **{k:packet[k] for k in ("owner","path","sha256")})))
    bound = {k:v for k,v in packet.items() if k not in ("response","retryResponse","retryIntent")}
    binding = digest(canonical(dict(packet=bound, target=target, holderId=holder_id)))
    first = digest(canonical(packet["response"]))
    return key, binding, first


def row_for(db, key, binding, first, holder_id):
    row = db.execute("SELECT * FROM retry WHERE key=?", (key,)).fetchone()
    check(row is not None and row["binding"] == binding and row["first_digest"] == first
          and row["holder_id"] == holder_id, "No matching exact persisted first desk response.")
    state=row["state"]
    check(row["first_kind"] in ("origin-busy-503","affirmed-1102-503")
          and type(row["due"]) is int and row["due"]>=0 and type(holder_id) is int and holder_id>0
          and state in ("waiting","issued","busy","stopped"), "Invalid private retry journal state.")
    if state=="waiting":
        check(all(row[k] is None for k in ("intent","issued","second_digest")),
              "Invalid unissued private retry journal.")
    else:
        check(isinstance(row["intent"],str) and re.fullmatch(r"[0-9a-f]{32}",row["intent"])
              and type(row["issued"]) is int and row["issued"]>=row["due"],
              "Invalid committed private retry intent.")
        check(row["second_digest"] is None if state=="issued" else
              isinstance(row["second_digest"],str) and re.fullmatch(r"[0-9a-f]{64}",row["second_digest"]),
              "Invalid private retry outcome.")
    return row


def start(root, packet, target, holder_id, evidence):
    key,binding,first = identity(packet,target,holder_id)
    with transaction(root) as db:
        row = db.execute("SELECT * FROM retry WHERE key=?", (key,)).fetchone()
        if row is None:
            db.execute("INSERT INTO retry VALUES (?,?,?,?,?,?,?,NULL,NULL,NULL)",
                       (key,binding,first,evidence["kind"],holder_id,evidence["retryAt"],"waiting"))
        else:
            row = row_for(db,key,binding,first,holder_id)
            check(row["state"] == "waiting", "This exact candidate already used its desk retry intent.")
            check(row["due"] == evidence["retryAt"] and row["first_kind"] == evidence["kind"],
                  "Persisted desk retry classification changed.")
    return dict(status="desk-busy-wait", retryAt=evidence["retryAt"], retryBudget=1)


def lookup(root, packet, target):
    """Read the exact local binding; no live reads or dispatch token returned."""
    key,_,_ = identity(packet,target,0)
    with transaction(root) as db:
        prior = db.execute("SELECT * FROM retry WHERE key=?", (key,)).fetchone()
        check(prior is not None, "No matching exact persisted first desk response.")
        holder_id=prior["holder_id"]
        key,binding,first=identity(packet,target,holder_id)
        row=row_for(db,key,binding,first,holder_id)
        return dict(holderId=holder_id, retryAt=row["due"], firstKind=row["first_kind"], state=row["state"])


def issue(root, packet, target, holder_id, now):
    key,binding,first = identity(packet,target,holder_id)
    with transaction(root) as db:
        row = row_for(db,key,binding,first,holder_id)
        check(row["state"] == "waiting", "This exact candidate already used its desk retry intent.")
        check(now >= row["due"], "The sole desk retry is not due yet.")
        token = secrets.token_hex(16)
        db.execute("UPDATE retry SET state='issued', intent=?, issued=? WHERE key=?",
                   (token,now,key))
    # Identifier is a local dispatch intent, never a lease or publication grant.
    return dict(status="desk-busy-retry-intent", retryIntent=token, issuedAt=now,
                method="GET", url=packet["response"]["requestedUrl"], retryBudget=0,
                publicAuthorized=False, leaseAssigned=False)


def observe(root, packet, target, holder_id, second_kind, now):
    """Commit a terminal observed outcome before deciding on attribution."""
    key,binding,first = identity(packet,target,holder_id)
    second = digest(canonical(packet["retryResponse"]))
    observed = packet["retryResponse"].get("observedAt") if isinstance(packet["retryResponse"],dict) else None
    with transaction(root) as db:
        row = row_for(db,key,binding,first,holder_id)
        check(row["state"] in ("issued","busy","stopped") and row["intent"] == packet["retryIntent"],
              "No matching one-shot desk retry intent.")
        if row["state"] != "issued":
            check(row["second_digest"] == second, "The sole desk retry outcome is already recorded.")
            return row["state"] == "busy"
        # Even a malformed or different observed outcome consumes this
        # intent. It cannot be replaced with a more favourable response.
        accepted = (type(observed) is int and row["issued"] <= observed <= now
                    and second_kind in ("origin-busy-503","affirmed-1102-503"))
        state = "busy" if accepted else "stopped"
        db.execute("UPDATE retry SET state=?, second_digest=? WHERE key=?", (state,second,key))
    return accepted
