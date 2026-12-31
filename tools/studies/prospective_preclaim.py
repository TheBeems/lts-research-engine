"""Durable offline preclaim intent/receipt journal for the named original route.

No transport, credentials, retries or authority. Canonical digests bind
normalized request descriptors and verified adapter attestations, not remote
truth. An adapter alone must match actual requests and authenticate responses.
"""
from contextlib import contextmanager
from dataclasses import dataclass, replace
import os
from pathlib import Path
import re
import stat

from lts_research import project
from tools.studies import prospective_attempt as machine, prospective_journal as storage
from lts_research.config import ConfigError, MODELS, check, fields, parse
from lts_research.ledger import canonical, digest

MAX_EVENTS = 16
PRECLAIM = ("attemptId","target","main","pin","path","candidateSha256","candidateBlob","holder","agent","model",
            "observedAt","sourceComparisonDigest","sourceVerified","registrationVerified","duplicateClear","deskClear",
            "translationVerified","protocolCurrent","authorized","stop","verified")
WIKI = ("attemptId","target","node","holder","claimId","leaseDigest","operation","requestDigest","receiptDigest",
        "requestedAt","issuedAt","observedAt","until","accepted","verified","ready","preclaimDigest")
DESK = ("attemptId","target","node","path","holder","agent","model","operation","wikiClaimDigest","leaseDigest",
        "leasePrefix","requestDigest","receiptDigest","requestedAt","issuedAt","observedAt","until",
        "accepted","verified","exact","degraded")
OPERATIONS = ("wiki_intent","wiki_receipt","desk_intent","desk_receipt","observe_cleanup")
UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"


@dataclass(frozen=True)
class State:
    id: str
    preclaim: dict
    last_event: int
    phase: str = "preclaim"
    wiki_intent: dict | None = None
    wiki_claim: dict | None = None
    wiki_outcome: str = ""
    desk_intent: dict | None = None
    desk_lease: dict | None = None
    desk_outcome: str = ""
    wiki_cleanup: dict | None = None
    desk_cleanup: dict | None = None

    @property
    def node(self):
        return ".".join(self.preclaim["target"].split("/")[1:])


@dataclass(frozen=True)
class Cursor:
    attempt_id: str
    revision: int
    event_hash: str
    state: State


@dataclass(frozen=True)
class Transition:
    cursor: Cursor
    # Only a newly committed intent exposes this normalized descriptor.
    # A read/replay cannot re-emit it; real dispatch remains adapter-owned.
    payload: dict | None


def _initial(attempt_id, preclaim, id_evidence, now):
    machine._time(now)
    fields(preclaim, PRECLAIM)
    machine.target(preclaim["target"])
    check(preclaim["target"].startswith("extra/") and preclaim["attemptId"] == attempt_id,
          "Require one exact registered extra leaf and attempt identity.")
    node = ".".join(preclaim["target"].split("/")[1:])
    check(preclaim["path"] == "proofs/" + node + ".lean"
          and preclaim["agent"] in machine.AGENTS and preclaim["model"] in MODELS
          and isinstance(preclaim["holder"],str)
          and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?",preclaim["holder"])
          and "--" not in preclaim["holder"], "Invalid original named claim binding.")
    machine._random_id(id_evidence, attempt_id, now, preclaim["agent"])
    check(id_evidence["generatedAt"] <= machine._time(preclaim["observedAt"]) <= now
          and now-preclaim["observedAt"] <= 300 and preclaim["stop"] is False
          and all(preclaim[key] is True for key in ("sourceVerified","registrationVerified","duplicateClear",
                  "deskClear","translationVerified","protocolCurrent","authorized","verified")),
          "Require fresh verified preclaim and clear authority before intent.")
    for key, length in (("main",40),("pin",64),("candidateSha256",64),("candidateBlob",40),
                        ("sourceComparisonDigest",64)):
        machine._hex(preclaim[key],length)
    return State(attempt_id, preclaim, now)


def _intent(state, operation, now, current, claim_id=None):
    check(machine._time(now)>=state.last_event and now-state.preclaim["observedAt"]<=300,
          "Stale preclaim intent evidence.")
    p=state.preclaim
    fields(current, PRECLAIM)
    check(all(current[key]==p[key] for key in PRECLAIM if key!="observedAt")
          and current["stop"] is False
          and all(current[key] is True for key in ("sourceVerified","registrationVerified","duplicateClear",
                  "deskClear","translationVerified","protocolCurrent","authorized","verified"))
          and state.last_event<=machine._time(current["observedAt"])<=now
          and now-current["observedAt"]<=60,
          "Require fresh same verified preclaim, source and authority before dispatch intent.")
    current_digest=digest(canonical(current))
    if operation=="wiki_intent":
        check(state.phase=="preclaim" and isinstance(claim_id,str) and re.fullmatch(UUID,claim_id),
              "Wiki intent already recorded or invalid public claim identity.")
        # Normalized original claim descriptor; no generic URL/HTTP arguments.
        # The adapter independently maps and authenticates this exact operation.
        request=dict(operation="frontier.claim",attemptId=state.id,node=state.node,holder=p["holder"],
                     claimId=claim_id,ready=False,preclaimDigest=digest(canonical(p)),currentDigest=current_digest)
        intent=dict(requestDigest=digest(canonical(request)),requestedAt=now,claimId=claim_id)
        return replace(state,phase="wiki-pending",wiki_intent=intent,wiki_outcome="pending",last_event=now),request
    check(operation=="desk_intent" and claim_id is None and state.phase=="wiki-accepted"
          and state.wiki_claim is not None and now<state.wiki_claim["until"],
          "Require a current accepted original Wiki claim before exact desk intent.")
    # The existing individual desk route uses GET, including event=0.
    request=dict(operation="desk.next",method="GET",attemptId=state.id,
                 wikiClaimDigest=state.wiki_claim["leaseDigest"],currentDigest=current_digest,
                 query=dict(handle=p["holder"],agent=p["agent"],model=p["model"],problem=state.node,exact=1,event=0))
    intent=dict(requestDigest=digest(canonical(request)),requestedAt=now)
    return replace(state,phase="desk-pending",desk_intent=intent,desk_outcome="pending",last_event=now),request


def _failure(state, which, intent, observation, now):
    fields(observation,("kind","attemptId","target","operation","requestDigest","observedAt","verified","reason"),
           ("requestSent",))
    kind=observation["kind"]; sent=observation.get("requestSent")
    check(observation["attemptId"]==state.id and observation["target"]==state.preclaim["target"]
          and observation["operation"]==("frontier.claim" if which=="wiki" else "desk.next")
          and observation["requestDigest"]==intent["requestDigest"] and observation["verified"] is True
          and intent["requestedAt"]<=machine._time(observation["observedAt"])<=now
          and (sent is None or type(sent) is bool),"Unverified or mismatched preclaim failure observation.")
    reasons={"unavailable":("dns-unavailable","connection-unavailable","provider-offline-before-send"),
             "denied":("permission-denied","rate-limited","protocol-denied"),
             "unknown":("response-lost","unconfirmed-response")}
    check(isinstance(kind,str) and kind in reasons and observation["reason"] in reasons[kind]
          and (kind!="unavailable" or sent is False),"Invalid preclaim failure classification.")
    return replace(state,phase=which+"-"+kind,last_event=now,**{which+"_outcome":kind})


def _accepted(state, which, intent, receipt, now, reconciled):
    p=state.preclaim
    fields(receipt,WIKI if which=="wiki" else DESK)
    check(receipt["attemptId"]==state.id and receipt["target"]==p["target"] and receipt["node"]==state.node
          and receipt["holder"]==p["holder"] and receipt["requestDigest"]==intent["requestDigest"]
          and receipt["requestedAt"]==intent["requestedAt"] and type(receipt["requestedAt"]) is int
          and receipt["accepted"] is True and receipt["verified"] is True
          and receipt["requestedAt"]<=machine._time(receipt["issuedAt"])<=machine._time(receipt["observedAt"])<=now
          and receipt["observedAt"]<machine._time(receipt["until"])
          and (reconciled or now<receipt["until"] and now-receipt["observedAt"]<=300),
          "Require an exact accepted receipt for the committed intent.")
    for key in ("requestDigest","receiptDigest","leaseDigest"):
        machine._hex(receipt[key],64)
    if which=="wiki":
        check(receipt["operation"]=="frontier.claim" and receipt["ready"] is False
              and receipt["claimId"]==intent["claimId"] and receipt["until"]<=receipt["issuedAt"]+900
              and receipt["preclaimDigest"]==digest(canonical(p)),"Not the same accepted original Wiki claim.")
        return replace(state,phase="wiki-reconciled-hold" if reconciled else "wiki-accepted",
                       wiki_claim=receipt,wiki_outcome="accepted",last_event=now)
    check(receipt["operation"]=="desk.next" and receipt["path"]==p["path"] and receipt["agent"]==p["agent"]
          and receipt["model"]==p["model"] and receipt["wikiClaimDigest"]==state.wiki_claim["leaseDigest"]
          and receipt["exact"] is True and receipt["degraded"] is False
          and isinstance(receipt["leasePrefix"],str) and re.fullmatch(r"[A-Za-z0-9._-]{8}",receipt["leasePrefix"])
          and state.wiki_claim["observedAt"]<=receipt["requestedAt"]<state.wiki_claim["until"]
          and (reconciled or now<state.wiki_claim["until"]),
          "Not the same accepted exact nondegraded desk lease.")
    return replace(state,phase="desk-reconciled-hold" if reconciled else "complete",
                   desk_lease=receipt,desk_outcome="accepted",last_event=now)


def _receipt(state, which, observation, now, reconciled=False):
    check(type(reconciled) is bool and machine._time(now)>=state.last_event,
          "Invalid preclaim observation chronology.")
    intent=state.wiki_intent if which=="wiki" else state.desk_intent
    outcome=state.wiki_outcome if which=="wiki" else state.desk_outcome
    check(intent is not None and (state.phase==which+"-pending" or
          (reconciled and outcome in ("pending","unknown"))),"No pending matching preclaim intent.")
    check(isinstance(observation,dict),"Expected normalized preclaim receipt.")
    if "kind" in observation:
        check(state.phase==which+"-pending","An unresolved request may only reconcile exact acceptance.")
        return _failure(state,which,intent,observation,now)
    return _accepted(state,which,intent,observation,now,reconciled)


def _cleanup(state, observation, now):
    # Cleanup observations bind known accepted leases only. No endpoint,
    # dispatch token, retry, or assertion of absence is generated here.
    fields(observation,("attemptId","target","holder","kind","leaseDigest","outcome","observedAt","receiptDigest","verified"))
    kind=observation["kind"]
    check(kind in ("wiki","desk"),"Unsupported cleanup observation.")
    lease=state.wiki_claim if kind=="wiki" else state.desk_lease
    prior=state.wiki_cleanup if kind=="wiki" else state.desk_cleanup
    check(lease is not None and (prior is None or
          prior["outcome"] in ("unknown","denied") and observation["outcome"] in ("released","expired"))
          and observation["attemptId"]==state.id
          and observation["target"]==state.preclaim["target"] and observation["holder"]==state.preclaim["holder"]
          and observation["leaseDigest"]==lease["leaseDigest"] and observation["verified"] is True
          and observation["outcome"] in ("released","expired","unknown","denied")
          and machine._time(now)>=state.last_event
          and state.last_event<=machine._time(observation["observedAt"])<=now
          and (observation["outcome"]!="expired" or observation["observedAt"]>=lease["until"]),
          "Require exact independently verified cleanup observation.")
    machine._hex(observation["receiptDigest"],64)
    return replace(state,phase="cleanup-hold",last_event=now,**{kind+"_cleanup":observation})


def _derive(state, operation, args):
    try:
        if state is None:
            check(operation=="preclaim","Journal must begin with preclaim evidence.")
            return _initial(**args),None
        if operation in ("wiki_intent","desk_intent"):
            return _intent(state,operation,**args)
        if operation in ("wiki_receipt","desk_receipt"):
            return _receipt(state,operation.split("_")[0],**args),None
        check(operation=="observe_cleanup","Unsupported preclaim transition.")
        return _cleanup(state,**args),None
    except (TypeError,KeyError,AttributeError) as exc:
        raise ConfigError("Invalid normalized preclaim transition evidence.") from exc


def _path(root):
    root=project.project_root(Path(root))
    path=project.local(root,"workspace/prospective-preclaim-v1.sqlite")
    check(path.parent.is_dir(),"Missing project workspace.")
    for suffix in ("","-journal","-wal","-shm"):
        file=project.local(root,"workspace/"+path.name+suffix)
        try: info=file.lstat()
        except FileNotFoundError: continue
        check(suffix in ("","-journal") and stat.S_ISREG(info.st_mode) and info.st_nlink==1
              and info.st_size<=storage.MAX_DB,"Invalid preclaim journal or sidecar.")
    return path


def _replay(db, attempt_id):
    heads=db.execute("SELECT singleton,attempt_id,revision,event_hash,state_hash FROM head").fetchall()
    check(len(heads)==1 and heads[0][:2]==(1,attempt_id),"Missing or mixed preclaim journal head.")
    _,_,revision,head_hash,state_hash=heads[0]
    check(type(revision) is int and 1<=revision<=MAX_EVENTS,"Invalid preclaim journal revision.")
    rows=db.execute("SELECT revision,attempt_id,previous_hash,event_hash,body FROM events ORDER BY revision LIMIT ?",
                    (MAX_EVENTS+1,)).fetchall()
    check(len(rows)==revision,"Missing or extra preclaim journal events.")
    previous=storage.ZERO; state=None; derived_hash=None
    for i,(number,identity,prev,event_hash,raw) in enumerate(rows,1):
        check(number==i and identity==attempt_id and prev==previous and isinstance(raw,bytes)
              and len(raw)<=storage.MAX_EVENT and digest(raw)==event_hash,"Damaged or mixed preclaim journal event.")
        event=parse(raw)
        fields(event,("attemptId","revision","previous","operation","arguments","stateHash","payloadHash"))
        args=storage._normalize(event["arguments"])
        state,payload=_derive(state,event["operation"],args)
        check(state.id==attempt_id,"Mixed derived preclaim identity.")
        expected,expected_hash,derived_hash=storage._event(identity,number,prev,event["operation"],args,state,payload)
        check(expected==raw and expected_hash==event_hash,"Preclaim event does not derive recorded state/payload.")
        previous=event_hash
    check(previous==head_hash and derived_hash==state_hash,"Preclaim journal head differs from replay.")
    return Cursor(attempt_id,revision,head_hash,state)


def initialize(root, attempt_id, *, preclaim, id_evidence, now):
    """Never reset or replace an existing project claim journal."""
    path=_path(root)
    args=storage._normalize(dict(attempt_id=attempt_id,preclaim=preclaim,id_evidence=id_evidence,now=now))
    state,payload=_derive(None,"preclaim",args)
    raw,event_hash,state_hash=storage._event(attempt_id,1,storage.ZERO,"preclaim",args,state,payload)
    try:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    except OSError as exc:
        raise ConfigError("Preclaim journal already exists or cannot be exclusively created.") from exc
    with storage._database(path,write=True,initialize=True) as db:
        db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(1,attempt_id,storage.ZERO,event_hash,raw))
        db.execute("INSERT INTO head VALUES(1,?,?,?,?)",(attempt_id,1,event_hash,state_hash))
    return Cursor(attempt_id,1,event_hash,state)


@contextmanager
def locked_cursor(root, attempt_id):
    """Hold the verified preclaim read transaction through a local handoff commit.

    No external call belongs inside this short lock.
    """
    with storage._database(_path(root)) as db:
        yield _replay(db,attempt_id)


def load(root, attempt_id):
    """Read and validate durable history, with no dispatch descriptor."""
    with locked_cursor(root,attempt_id) as cursor:
        return cursor


def advance(root, attempt_id, *, expected_revision, expected_hash, operation, arguments):
    check(type(expected_revision) is int and isinstance(operation,str) and operation in OPERATIONS,
          "Invalid preclaim CAS or operation.")
    machine._hex(expected_hash,64)
    args=storage._normalize(arguments)
    with storage._database(_path(root),write=True) as db:
        cursor=_replay(db,attempt_id)
        check((cursor.revision,cursor.event_hash)==(expected_revision,expected_hash),"Stale preclaim journal CAS.")
        check(cursor.revision<MAX_EVENTS,"Preclaim journal event cap reached.")
        state,payload=_derive(cursor.state,operation,args)
        revision=cursor.revision+1
        raw,event_hash,state_hash=storage._event(attempt_id,revision,cursor.event_hash,operation,args,state,payload)
        db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(revision,attempt_id,cursor.event_hash,event_hash,raw))
        changed=db.execute("UPDATE head SET revision=?,event_hash=?,state_hash=? WHERE singleton=1 AND attempt_id=? AND revision=? AND event_hash=?",
                           (revision,event_hash,state_hash,attempt_id,expected_revision,expected_hash))
        check(changed.rowcount==1,"Concurrent preclaim journal change.")
    return Transition(Cursor(attempt_id,revision,event_hash,state),payload)


def accepted_from_cursor(cursor, *, now):
    """Validate a cursor already loaded by the trusted local journal reader."""
    state=cursor.state
    check(state.phase=="complete" and state.wiki_claim is not None and state.desk_lease is not None
          and state.last_event<=machine._time(now)<min(state.wiki_claim["until"],state.desk_lease["until"])
          and now-state.preclaim["observedAt"]<=300,
          "Preclaim remains unresolved, stopped, or expired.")
    return dict(preclaim=state.preclaim,wiki_claim=state.wiki_claim,desk_lease=state.desk_lease)


def accepted(root, attempt_id, *, now):
    """Supply matching normalized inputs for prospective_attempt.prepare only."""
    with locked_cursor(root,attempt_id) as cursor:
        return accepted_from_cursor(cursor,now=now)
