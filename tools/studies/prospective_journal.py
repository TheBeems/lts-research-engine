"""Private local CAS journal for the offline prospective state machine.

No network, transport, claim or delivery authority. Replay derives states from
validated events. A local digest cannot authenticate external evidence or
prevent a malicious local actor from replacing the entire coherent database.
"""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import os
from pathlib import Path
import re
import sqlite3

from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import canonical, digest
from tools.studies import prospective_attempt as machine
from lts_research import project

MAX_DB = 2 * 1024 * 1024
MAX_EVENT = 32 * 1024
MAX_EVENTS = 64
ZERO = "0" * 64
SCHEMA = {
    "head": "CREATE TABLE head (singleton INTEGER PRIMARY KEY CHECK(singleton=1), attempt_id TEXT NOT NULL, revision INTEGER NOT NULL, event_hash TEXT NOT NULL, state_hash TEXT NOT NULL)",
    "events": "CREATE TABLE events (revision INTEGER PRIMARY KEY, attempt_id TEXT NOT NULL, previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL, body BLOB NOT NULL)",
}
OPS = {name:getattr(machine,name) for name in (
    "open_request","observe_open","begin_work","record_review","bind_staged_head",
    "bind_pr_dispatch","observe_pr_unknown","observe_pr","close_request","observe_close","observe_cleanup")}


@dataclass(frozen=True)
class Cursor:
    attempt_id: str
    revision: int
    event_hash: str
    state: machine.Attempt
    legacy: bool = False
    preclaim_binding: tuple | None = None


@dataclass(frozen=True)
class Transition:
    cursor: Cursor
    # Only the new committed transition exposes a payload. Read/replay never
    # returns it. An adapter still must ensure at-most-once actual dispatch.
    payload: dict | None


def _path(root,attempt_id):
    check(isinstance(attempt_id,str) and bool(re.fullmatch(r"[a-z0-9-]{1,100}",attempt_id)),"Invalid journal attempt identifier.")
    root=project.project_root(Path(root))
    workspace=project.local(root,"workspace")
    check(workspace.is_dir(),"Missing project workspace.")
    p=project.local(root,"workspace/prospective-"+attempt_id+".sqlite")
    # DELETE journaling only; reject unexpected sidecars rather than switching
    # journal format or reading a redirected database.
    for suffix in ("-journal","-wal","-shm"):
        side=project.local(root,"workspace/"+p.name+suffix)
        check(not side.is_symlink() and (not side.exists() or suffix=="-journal" and side.is_file()),
              "Unexpected prospective journal sidecar.")
        if side.exists():
            check(side.stat().st_size<=MAX_DB,"Oversized prospective journal sidecar.")
    return p


@contextmanager
def _database(path,*,write=False,initialize=False):
    check(path.is_file() and not path.is_symlink() and path.stat().st_size<=MAX_DB,"Missing or oversized prospective journal.")
    db=None
    try:
        db=sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=2,isolation_level=None)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        check(db.execute("PRAGMA journal_mode").fetchone()==("delete",),"Unexpected prospective journal mode.")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if initialize:
            check(db.execute("SELECT name FROM sqlite_master").fetchall()==[],"Prospective journal is not new.")
            for statement in SCHEMA.values():db.execute(statement)
            db.execute("PRAGMA user_version=1")
        else:
            check(db.execute("PRAGMA user_version").fetchone()==(1,),"Unsupported prospective journal version.")
            actual=db.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name").fetchall()
            check(actual==[('table',n,SCHEMA[n]) for n in sorted(SCHEMA)],"Prospective journal schema changed.")
            check(db.execute("PRAGMA quick_check(1)").fetchall()==[("ok",)],"Prospective journal integrity check failed.")
        yield db
        check(db.execute("PRAGMA page_count").fetchone()[0]*db.execute("PRAGMA page_size").fetchone()[0]<=MAX_DB,
              "Prospective journal size cap exceeded.")
        db.execute("COMMIT")
    except sqlite3.Error as exc:
        # A possibly committed transition must be reconciled by load; do not
        # emit a payload or reset/retry automatically.
        raise ConfigError("Prospective journal unavailable or commit uncertain; reconcile locally.") from exc
    finally:
        if db is not None:
            if db.in_transaction:db.rollback()
            db.close()


def _normalize(arguments):
    check(isinstance(arguments,dict),"Expected normalized prospective event arguments.")
    try:
        raw=canonical(arguments)
    except (ValueError,TypeError,RecursionError) as exc:
        raise ConfigError("Invalid prospective event arguments.") from exc
    check(len(raw)<=MAX_EVENT,"Oversized prospective event arguments.")
    value=parse(raw)
    check(canonical(value)==raw,"Noncanonical prospective event arguments.")
    return value


def _derive(prior,operation,arguments,*,legacy_replay=False):
    try:
        if prior is None:
            check(operation=="prepare","Journal must start with preparation.")
            data=dict(arguments)
            binding=data.pop("preclaimJournalBinding",None)
            if binding is not None:
                _binding(binding)
                check(not legacy_replay,"Legacy attempts cannot attach new preclaim authority.")
            result=(machine._prepare_legacy_replay if legacy_replay else machine.prepare)(**data)
        else:
            check(operation in OPS,"Unsupported prospective transition.")
            result=OPS[operation](prior,**arguments)
    except (TypeError,KeyError,AttributeError) as exc:
        raise ConfigError("Invalid prospective transition evidence.") from exc
    if isinstance(result,tuple):state,payload=result
    else:state,payload=result,None
    check(isinstance(state,machine.Attempt) and (prior is None or state.id==prior.id),"Mixed prospective attempt identity.")
    return state,payload


def _binding(value):
    fields(value,("revision","eventHash"))
    check(type(value["revision"]) is int and 1 <= value["revision"] <= 16,
          "Invalid preclaim journal revision.")
    return value["revision"],machine._hex(value["eventHash"],64)


def _public_policy(root):
    from lts_research import onboarding
    check(project.local(project.project_root(Path(root)),onboarding.POLICY).is_file()
          and onboarding.policy(project.project_root(Path(root)))["publicSubmission"] is True,
          "Explicit public submission policy required; keep this attempt private.")


def _event(attempt_id,revision,previous,operation,args,state,payload):
    record=dict(attemptId=attempt_id,revision=revision,previous=previous,operation=operation,arguments=args,
                stateHash=digest(canonical(asdict(state))),payloadHash=None if payload is None else digest(canonical(payload)))
    raw=canonical(record)
    check(len(raw)<=MAX_EVENT,"Oversized prospective journal event.")
    return raw,digest(raw),record["stateHash"]


def _replay(db,attempt_id):
    heads=db.execute("SELECT singleton,attempt_id,revision,event_hash,state_hash FROM head").fetchall()
    check(len(heads)==1 and heads[0][0]==1 and heads[0][1]==attempt_id,"Missing or mixed prospective journal head.")
    _,_,revision,head_hash,state_hash=heads[0]
    check(type(revision) is int and 1<=revision<=MAX_EVENTS,"Invalid prospective journal revision.")
    rows=db.execute("SELECT revision,attempt_id,previous_hash,event_hash,body FROM events ORDER BY revision LIMIT ?",(MAX_EVENTS+1,)).fetchall()
    check(len(rows)==revision,"Missing or extra prospective journal events.")
    previous=ZERO; state=None; final_state_hash=None; legacy=False; binding=None
    for i,row in enumerate(rows,1):
        number,identity,prev,event_hash,raw=row
        check(number==i and identity==attempt_id and prev==previous and isinstance(raw,bytes) and len(raw)<=MAX_EVENT
              and digest(raw)==event_hash,"Damaged or mixed prospective journal event.")
        event=parse(raw)
        fields(event,("attemptId","revision","previous","operation","arguments","stateHash","payloadHash"))
        check(event["attemptId"]==identity and type(event["revision"]) is int and event["revision"]==number
              and event["previous"]==prev and isinstance(event["operation"],str),"Prospective event identity changed.")
        args=_normalize(event["arguments"])
        if number==1:
            legacy=(args.get("guides",{}).get("protocolDigest")==machine.DESK_ONLY_PROTOCOL_NEXT)
            if "preclaimJournalBinding" in args: binding=_binding(args["preclaimJournalBinding"])
        state,payload=_derive(state,event["operation"],args,legacy_replay=legacy and number==1)
        check(state.id==attempt_id,"Mixed derived prospective attempt identity.")
        expected,expected_hash,final_state_hash=_event(identity,number,prev,event["operation"],args,state,payload)
        check(expected==raw and expected_hash==event_hash,"Prospective event does not derive the recorded state/payload.")
        previous=event_hash
    check(previous==head_hash and final_state_hash==state_hash,"Prospective head digest differs from replay.")
    return Cursor(attempt_id,revision,head_hash,state,legacy,binding)


def initialize(root,attempt_id,arguments):
    """Offline evidence prototype only; never dispatches or authenticates receipts."""
    check(isinstance(arguments,dict) and "preclaimJournalBinding" not in arguments,
          "Use the explicit bound preclaim handoff.")
    return _initialize(root,attempt_id,arguments)


def initialize_from_preclaim(root,attempt_id,arguments,*,expected_revision,expected_hash,now):
    """Bind an accepted preclaim CAS journal before preparing a prospective attempt.

    This local boundary is not a transport: it cannot verify external responses or
    real model identity. A separately trusted host must supply the remaining
    fresh actual attestations and must recheck authorization before each write.
    """
    from tools.studies import prospective_preclaim as preclaim
    _public_policy(root)
    check(isinstance(arguments,dict) and not any(key in arguments for key in
          ("preclaim","wiki_claim","desk_lease","preclaimJournalBinding","now")),
          "Only the durable accepted journal may supply claim receipts.")
    binding=dict(revision=expected_revision,eventHash=expected_hash)
    expected=_binding(binding)
    with preclaim.locked_cursor(root,attempt_id) as cursor:
        check((cursor.revision,cursor.event_hash)==expected,"Stale preclaim handoff.")
        claims=preclaim.accepted_from_cursor(cursor,now=now)
        # Hold the read lock through the local commit. No dispatch token or
        # authority is returned and no external request occurs under the lock.
        return _initialize(root,attempt_id,dict(arguments,**claims,now=now,preclaimJournalBinding=binding))


def _initialize(root,attempt_id,arguments):
    """Exclusive local journal creation; no reset of existing/partial DB."""
    path=_path(root,attempt_id)
    args=_normalize(arguments)
    state,payload=_derive(None,"prepare",args)
    check(state.id==attempt_id and payload is None,"Initial prospective attempt identity changed.")
    raw,event_hash,state_hash=_event(attempt_id,1,ZERO,"prepare",args,state,payload)
    try:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
    except OSError as exc:
        raise ConfigError("Prospective journal already exists or cannot be exclusively created.") from exc
    # Any failure leaves the exclusive file in place for investigation.
    with _database(path,write=True,initialize=True) as db:
        db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(1,attempt_id,ZERO,event_hash,raw))
        db.execute("INSERT INTO head VALUES(1,?,?,?,?)",(attempt_id,1,event_hash,state_hash))
    binding=_binding(args["preclaimJournalBinding"]) if "preclaimJournalBinding" in args else None
    return Cursor(attempt_id,1,event_hash,state,False,binding)


def load(root,attempt_id):
    """Read/replay only; never returns a previously generated request payload."""
    with _database(_path(root,attempt_id)) as db:
        return _replay(db,attempt_id)


def advance(root,attempt_id,*,expected_revision,expected_hash,operation,arguments):
    """Single writer CAS, exact derived transition, committed before output."""
    check(type(expected_revision) is int and isinstance(expected_hash,str) and bool(re.fullmatch(r"[0-9a-f]{64}",expected_hash))
          and isinstance(operation,str) and operation in OPS,"Invalid prospective CAS or operation.")
    args=_normalize(arguments)
    # Inspect the binding first, then acquire locks in one order: preclaim read,
    # prospective write. Recheck the immutable cursor in the write transaction.
    with _database(_path(root,attempt_id)) as db:
        snapshot=_replay(db,attempt_id)
    check((snapshot.revision,snapshot.event_hash)==(expected_revision,expected_hash),"Stale prospective journal CAS.")
    if snapshot.preclaim_binding is not None:
        from tools.studies import prospective_preclaim as preclaim
        with preclaim.locked_cursor(root,attempt_id) as bound:
            check((bound.revision,bound.event_hash)==snapshot.preclaim_binding,
                  "Bound preclaim journal changed; reconcile without dispatch.")
            return _advance(root,attempt_id,snapshot,operation,args)
    return _advance(root,attempt_id,snapshot,operation,args)


def _advance(root,attempt_id,snapshot,operation,args):
    with _database(_path(root,attempt_id),write=True) as db:
        cursor=_replay(db,attempt_id)
        check(not cursor.legacy,"Legacy prospective journal is read-only; reconcile the original attempt before any new operation.")
        check(cursor==snapshot,"Stale prospective journal CAS.")
        if cursor.preclaim_binding is not None and operation in (
                "open_request","begin_work","record_review","bind_staged_head","bind_pr_dispatch"):
            _public_policy(root)
        check(cursor.revision<MAX_EVENTS,"Prospective journal event cap reached.")
        state,payload=_derive(cursor.state,operation,args)
        check(state.id==attempt_id,"Mixed prospective attempt transition.")
        revision=cursor.revision+1
        raw,event_hash,state_hash=_event(attempt_id,revision,cursor.event_hash,operation,args,state,payload)
        db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(revision,attempt_id,cursor.event_hash,event_hash,raw))
        changed=db.execute("UPDATE head SET revision=?,event_hash=?,state_hash=? WHERE singleton=1 AND attempt_id=? AND revision=? AND event_hash=?",
                           (revision,event_hash,state_hash,attempt_id,cursor.revision,cursor.event_hash))
        check(changed.rowcount==1,"Concurrent prospective journal change.")
    return Transition(Cursor(attempt_id,revision,event_hash,state,False,cursor.preclaim_binding),payload)
