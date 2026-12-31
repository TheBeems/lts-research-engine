"""Offline prospective reporting verifier; NOT a delivery or transport authority.

All external evidence is normalized by a separately trusted adapter. Digests
bind exact supplied bytes, not their authenticity. No I/O or credentials.
"""
from dataclasses import dataclass, replace
import re

from lts_research.config import check, fields, MODELS
from lts_research.ledger import canonical, digest
from lts_research.lts.desk_only_mode import target
from lts_research.lts.verification import UPSTREAM

PROMPT = "join.txt 2026-12-25.3"
# These digests are reviewed for the bounded guide texts; an actual adapter
# must recompute them from fresh official guide bytes and verify the actual
# prompt label. This module does not authorize claims, attempts or delivery.
from lts_research.research.automatic import DESK_ONLY_PROTOCOL_NEXT, DESK_ONLY_WIKI

# The exact normalized current guide pair was independently reviewed for the
# original named manual evidence model only. This is not a public allowlist
# change, a transport permission, or an approval for site/SSH receipts.
PROSPECTIVE_ORIGINAL_PROTOCOL = "febe99e87acc036e7039b39f59e5ba629b7e09ef3fb4f5128b66a6373832d16c"
WIKI_PROMPT = "lefttoask agents.txt 2026-12-22.1"
PLAN = "Prospectively verify an existing candidate against the current registered target and submission requirements. Submit only if independently reviewed and eligible."
AFTER = "Independently reviewed the exact candidate and submitted it for official verification."
AGENTS = frozenset({"codex", "claude-code", "cursor", "gemini-cli", "opencode"})
REVIEW_TTL = 300


def _hex(x, length):
    check(isinstance(x, str) and bool(re.fullmatch(r"[0-9a-f]{%d}" % length, x)), "Invalid exact digest.")
    return x


def _time(x):
    check(type(x) is int and x >= 0, "Require an actual integer observation time.")
    return x


def _identifier(x):
    check(isinstance(x,str) and bool(re.fullmatch(r"[A-Za-z0-9_-]{1,100}",x)), "Invalid private identity token.")
    return x


def _random_id(proof, expected, now, prefix):
    fields(proof,("id","generatedAt","fresh","random","verified"))
    check(proof["id"]==expected and bool(re.fullmatch(re.escape(prefix)+r"-[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}",expected))
          and all(proof[k] is True for k in ("fresh","random","verified"))
          and 0<=now-_time(proof["generatedAt"])<=300,"Require verified fresh random identifier.")


def _current(facts, state, now):
    """Trusted snapshot attestation; cannot authenticate remote evidence itself."""
    fields(facts,("attemptId","author","target","main","pin","candidateSha256","candidateBlob","leaseDigest","leaseIssuedAt","leaseUntil",
                  "holder","agent","model","observedAt","sourceVerified","registrationVerified","duplicateClear",
                  "deskClear","protocolCurrent","stop","authorized","identityVerified","metadataAuthorized",
                  "wikiClaimDigest","wikiClaimUntil","wikiClaimVerified","wikiClaimStop","wikiClaimHolder","wikiClaimTarget",
                  "wikiClaimIssuedAt","wikiClaimObservedAt","wikiClaimReceiptDigest","deskLeaseReceiptDigest","sourceComparisonDigest",
                  "wikiClaimObservationDigest","deskLeaseObservationDigest"))
    check(facts["attemptId"]==state.id and facts["author"]==state.author
          and facts["target"]==state.target and facts["main"]==state.main and facts["pin"]==state.pin
          and facts["candidateSha256"]==state.candidate and facts["candidateBlob"]==state.blob
          and facts["leaseDigest"]==state.lease and _time(facts["leaseIssuedAt"])==state.lease_issued
          and facts["holder"]==state.holder and facts["agent"]==state.agent and facts["model"]==state.model,
          "Current evidence differs from immutable source, candidate, identity or lease.")
    check(facts["wikiClaimDigest"]==state.wiki_claim and facts["wikiClaimHolder"]==state.holder
          and facts["wikiClaimTarget"]==state.target and _time(facts["wikiClaimIssuedAt"])==state.wiki_issued
          and facts["wikiClaimReceiptDigest"]==state.wiki_receipt and facts["deskLeaseReceiptDigest"]==state.desk_receipt
          and facts["sourceComparisonDigest"]==state.source_comparison
          and facts["wikiClaimVerified"] is True and facts["wikiClaimStop"] is False,
          "Require the same independently verified original Wiki claim and desk lease receipts.")
    seen=_time(facts["observedAt"]); expiry=_time(facts["leaseUntil"])
    # Conservative offline rule: a lease interval may be extended only by a
    # newer authenticated snapshot while the last verified interval is still
    # live. Once that interval expires, this attempt cannot resume, even if a
    # later service readback claims a renewed expiry.
    wiki_seen=_time(facts["wikiClaimObservedAt"]);wiki_expiry=_time(facts["wikiClaimUntil"])
    wo=_hex(facts["wikiClaimObservationDigest"],64);do=_hex(facts["deskLeaseObservationDigest"],64)
    check(state.wiki_observed<=wiki_seen<=now and now-wiki_seen<=300 and now<wiki_expiry<=wiki_seen+900
          and wiki_expiry>=state.wiki_until and now<state.wiki_until
          and (wiki_expiry==state.wiki_until or wiki_seen>state.wiki_observed and wo!=state.wiki_observation),
          "Require fresh same Wiki claim; cannot revive an expired claim or renew from an old snapshot.")
    if state.lease_until:
        check(_time(now)<state.lease_until and (expiry==state.lease_until or seen>state.last_snapshot and do!=state.desk_observation),
              "Cannot revive an expired lease or extend it from an old snapshot.")
    check(_time(now)>=state.last_event and state.last_snapshot<=seen<=now and now-seen<=300
          and state.lease_issued<=seen and now<expiry and expiry>=state.lease_until
          and facts["stop"] is False and all(facts[k] is True for k in (
              "sourceVerified","registrationVerified","duplicateClear","deskClear","protocolCurrent","authorized",
              "identityVerified","metadataAuthorized")),
          "Require monotonic fresh source, identity, authority, duplicate, desk, protocol and live lease/STOP evidence.")
    return replace(state,last_snapshot=seen,last_event=now,lease_until=expiry,wiki_observed=wiki_seen,wiki_until=wiki_expiry,wiki_observation=wo,desk_observation=do)


@dataclass(frozen=True)
class Attempt:
    id: str
    target: str
    main: str
    pin: str
    candidate: str
    blob: str
    lease: str
    agent: str
    model: str
    forecast_bp: int
    forecast_minutes: int
    forecast_at: int
    holder: str
    author: str
    lease_issued: int
    prepared_at: int
    identity_at: int
    last_snapshot: int
    last_event: int
    lease_until: int
    wiki_claim: str
    wiki_claim_id: str
    wiki_receipt: str
    wiki_request: str
    wiki_issued: int
    wiki_observed: int
    wiki_until: int
    desk_receipt: str
    desk_request: str
    lease_prefix: str
    preclaim_digest: str
    source_comparison: str
    wiki_observation: str
    desk_observation: str
    phase: str = "prepared"
    request: str = ""
    response: str = ""
    request_at: int = -1
    receipt_at: int = -1
    started: int = -1
    reviewed: int = -1
    review_digest: str = ""
    reviewer: str = ""
    review_performed: int = -1
    staged: int = -1
    head: str = ""
    staged_lease_until: int = -1
    head_repo: str = ""
    head_ref: str = ""
    dispatch_id: str = ""
    dispatch_digest: str = ""
    dispatch_at: int = -1
    dispatch_expiry: int = -1
    pr: int = 0
    pr_url: str = ""
    pr_receipt: str = ""
    pr_observed: int = -1
    wiki_cleanup: str = ""
    desk_cleanup: str = ""

    @property
    def node(self):
        return ".".join(self.target.split("/")[1:])

    @property
    def path(self):
        return "proofs/" + self.node + ".lean"


def _prepare(*, expected_protocol_digest, attempt_id, key, main, pin, candidate_sha256, candidate_blob, lease_digest,
            identity, expected_agent, expected_model, expected_holder, id_evidence, forecast_bp, forecast_minutes, forecast_at, forecast_evidence,
            now, current, guides, preclaim, wiki_claim, desk_lease):

    """Record actual authorized identity and forecast before any new work/POST."""
    target(key)
    check(key.startswith("extra/"), "Only an exact registered extra leaf is supported.")
    _time(now); _identifier(attempt_id)
    fields(identity, ("agent", "model", "holder", "author", "observedAt", "verified", "metadataAuthorized"))
    check(identity["agent"] == expected_agent and expected_agent in AGENTS and identity["model"] == expected_model
          and expected_model in MODELS and identity["holder"]==expected_holder
          and bool(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?",_identifier(expected_holder))) and "--" not in expected_holder
          and identity["verified"] is True and identity["metadataAuthorized"] is True
          and 0 <= _time(now)-_time(identity["observedAt"]) <= 300,
          "Require an observed configured agent/model and authority for public metadata.")
    _random_id(id_evidence,attempt_id,now,expected_agent)
    fields(guides,("protocolDigest","wikiDigest","protocolPrompt","wikiPrompt","observedAt","verified","routeReviewed"))
    check(guides["protocolDigest"]==expected_protocol_digest and guides["wikiDigest"]==DESK_ONLY_WIKI
          and guides["protocolPrompt"]==PROMPT and guides["wikiPrompt"]==WIKI_PROMPT
          and 0<=now-_time(guides["observedAt"])<=300 and guides["verified"] is True
          and guides["routeReviewed"] is True, "Review exact current guides and original named route.")
    node=".".join(key.split("/")[1:]);path="proofs/"+node+".lean"
    fields(preclaim,("attemptId","target","main","pin","path","candidateSha256","candidateBlob","holder","agent","model",
                     "observedAt","sourceComparisonDigest","sourceVerified","registrationVerified","duplicateClear","deskClear",
                     "translationVerified","protocolCurrent","authorized","stop","verified"))
    check(preclaim["attemptId"]==attempt_id and preclaim["target"]==key and preclaim["main"]==main
          and preclaim["pin"]==pin and preclaim["path"]==path and preclaim["candidateSha256"]==candidate_sha256
          and preclaim["candidateBlob"]==candidate_blob and preclaim["holder"]==expected_holder
          and preclaim["agent"]==expected_agent and preclaim["model"]==expected_model
          and max(_time(guides["observedAt"]),identity["observedAt"],id_evidence["generatedAt"])<=_time(preclaim["observedAt"])<=now
          and now-preclaim["observedAt"]<=300 and preclaim["stop"] is False
          and all(preclaim[k] is True for k in ("sourceVerified","registrationVerified","duplicateClear","deskClear",
                   "translationVerified","protocolCurrent","authorized","verified")),
          "Require exact current source, independent translation, no duplicate and authority before a named claim.")
    pc=digest(canonical(preclaim));sc=_hex(preclaim["sourceComparisonDigest"],64)
    fields(wiki_claim,("attemptId","target","node","holder","claimId","leaseDigest","operation","requestDigest","receiptDigest",
                       "requestedAt","issuedAt","observedAt","until","accepted","verified","ready","preclaimDigest"))
    check(wiki_claim["attemptId"]==attempt_id and wiki_claim["target"]==key and wiki_claim["node"]==node
          and wiki_claim["holder"]==expected_holder and wiki_claim["operation"]=="frontier.claim"
          and wiki_claim["preclaimDigest"]==pc
          and wiki_claim["accepted"] is True and wiki_claim["verified"] is True and wiki_claim["ready"] is False
          and isinstance(wiki_claim["claimId"],str) and re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",wiki_claim["claimId"])
          and preclaim["observedAt"]<=_time(wiki_claim["requestedAt"])<=_time(wiki_claim["issuedAt"])<=_time(wiki_claim["observedAt"])<=now
          and now<_time(wiki_claim["until"])<=wiki_claim["issuedAt"]+900,
          "Require accepted original, non-reuse Wiki claim before named desk lease.")
    wc=_hex(wiki_claim["leaseDigest"],64);wr=_hex(wiki_claim["receiptDigest"],64);wq=_hex(wiki_claim["requestDigest"],64)
    fields(desk_lease,("attemptId","target","node","path","holder","agent","model","operation","wikiClaimDigest",
                       "leaseDigest","leasePrefix","requestDigest","receiptDigest","requestedAt","issuedAt","observedAt","until",
                       "accepted","verified","exact","degraded"))
    check(desk_lease["attemptId"]==attempt_id and desk_lease["target"]==key and desk_lease["node"]==node
          and desk_lease["path"]==path and desk_lease["holder"]==expected_holder and desk_lease["agent"]==expected_agent
          and desk_lease["model"]==expected_model and desk_lease["operation"]=="desk.next"
          and desk_lease["wikiClaimDigest"]==wc and desk_lease["leaseDigest"]==lease_digest
          and isinstance(desk_lease["leasePrefix"],str) and re.fullmatch(r"[A-Za-z0-9._-]{8}",desk_lease["leasePrefix"])
          and desk_lease["accepted"] is True and desk_lease["verified"] is True and desk_lease["exact"] is True
          and desk_lease["degraded"] is False
          and wiki_claim["observedAt"]<=_time(desk_lease["requestedAt"])<=_time(desk_lease["issuedAt"])<=_time(desk_lease["observedAt"])<=now
          and now<_time(desk_lease["until"]) and desk_lease["issuedAt"]==current.get("leaseIssuedAt")
          and desk_lease["until"]==current.get("leaseUntil") and wiki_claim["until"]==current.get("wikiClaimUntil")
          and _time(current.get("observedAt"))>desk_lease["observedAt"]
          and _time(current.get("wikiClaimObservedAt"))>=wiki_claim["observedAt"],
          "Require same exact accepted HTTP desk lease only after accepted Wiki claim.")
    dr=_hex(desk_lease["receiptDigest"],64);dq=_hex(desk_lease["requestDigest"],64)

    fields(forecast_evidence,("attemptId","author","holder","agent","model","target","main","pin",
                              "candidateSha256","candidateBlob","leaseDigest","wikiClaimDigest","forecastBp","forecastMinutes",
                              "recordedAt","verified","prospective"))
    check(forecast_evidence["attemptId"]==attempt_id and forecast_evidence["author"]==identity["author"]
          and forecast_evidence["holder"]==expected_holder and forecast_evidence["agent"]==expected_agent
          and forecast_evidence["model"]==expected_model and forecast_evidence["target"]==key
          and forecast_evidence["main"]==main and forecast_evidence["pin"]==pin
          and forecast_evidence["candidateSha256"]==candidate_sha256 and forecast_evidence["candidateBlob"]==candidate_blob
          and forecast_evidence["leaseDigest"]==lease_digest and forecast_evidence["wikiClaimDigest"]==wc
          and type(forecast_evidence["forecastBp"]) is int and forecast_evidence["forecastBp"]==forecast_bp
          and type(forecast_evidence["forecastMinutes"]) is int and forecast_evidence["forecastMinutes"]==forecast_minutes
          and _time(forecast_evidence["recordedAt"])==forecast_at and forecast_evidence["verified"] is True
          and forecast_evidence["prospective"] is True,"Require a verified prospective forecast from the actual author.")
    check(type(forecast_bp) is int and 0 <= forecast_bp <= 10000 and type(forecast_minutes) is int
          and 0<forecast_minutes<=1440 and 0<=now-_time(forecast_at)<=300
          and forecast_at>=max(identity["observedAt"],id_evidence["generatedAt"],desk_lease["observedAt"]),
          "Require a real prospective forecast recorded before work.")
    state = Attempt(attempt_id, key, _hex(main,40), _hex(pin,64), _hex(candidate_sha256,64),
                    _hex(candidate_blob,40), _hex(lease_digest,64), expected_agent, expected_model,
                    forecast_bp, forecast_minutes, forecast_at,expected_holder,_identifier(identity["author"]),
                    _time(current.get("leaseIssuedAt")),now,identity["observedAt"],id_evidence["generatedAt"],now,0,
                    wc,wiki_claim["claimId"],wr,wq,wiki_claim["issuedAt"],wiki_claim["observedAt"],wiki_claim["until"],
                    dr,dq,desk_lease["leasePrefix"],pc,sc,
                    _hex(current["wikiClaimObservationDigest"],64),_hex(current["deskLeaseObservationDigest"],64))
    return _current(current,state,now)


def prepare(**arguments):
    """Current reviewed original named manual *offline* evidence preparation."""
    return _prepare(expected_protocol_digest=PROSPECTIVE_ORIGINAL_PROTOCOL, **arguments)


def _prepare_legacy_replay(**arguments):
    """Only to reconstruct a historical journal for read-only inspection."""
    return _prepare(expected_protocol_digest=DESK_ONLY_PROTOCOL_NEXT, **arguments)


def open_request(state, *, current, now):
    check(state.phase == "prepared" and 0<=now-state.forecast_at<=300 and now-state.identity_at<=300, "Attempt already dispatched or invalid forecast order.")
    state=_current(current,state,now)
    payload = dict(id=state.id,target=state.node,agent=state.agent,model=state.model,prompt=PROMPT,
                   plan_before=PLAN,forecast_success=state.forecast_bp/10000,forecast_minutes=state.forecast_minutes)
    return replace(state,phase="open-pending",request=digest(canonical(payload)),request_at=now), payload


def _receipt(state, observation, which):
    """Trusted normalized observation. Unknown delivery is never auto-retried."""
    fields(observation,("kind","id","target","requestDigest","observedAt","verified"),
           ("responseDigest","reason","requestSent","agent","model","operation","outcome","finalSha","prUrl"))
    check(observation["id"]==state.id and observation["target"]==state.node
          and observation["requestDigest"]==state.request and observation["verified"] is True
          and _time(observation["observedAt"]) >= max(state.request_at,state.receipt_at,state.last_event),
          "Mismatched or unverified attempt observation.")
    kind=observation["kind"]
    check(kind in ("accepted","unavailable","denied","unknown"), "Invalid attempt receipt classification.")
    if kind=="accepted":
        fields(observation,("kind","id","target","requestDigest","observedAt","verified","responseDigest","agent","model","operation"), ("outcome","finalSha","prUrl"))
        check(observation["operation"]==which,"Receipt operation mismatch.")
        if which=="close":
            check(observation.get("outcome")=="submitted" and observation.get("finalSha")==state.candidate
                  and observation.get("prUrl")==state.pr_url,"Accepted close receipt must establish the actual submitted outcome.")
        else:
            check(not any(k in observation for k in ("outcome","finalSha","prUrl")),"Unexpected outcome on open receipt.")
        check(observation["agent"]==state.agent and observation["model"]==state.model,
              "Accepted receipt does not identify the same actual agent and model.")
        response=_hex(observation["responseDigest"],64)
        return replace(state,phase="opened" if which=="open" else "closed",response=response,receipt_at=observation["observedAt"],last_event=observation["observedAt"])
    fields(observation,("kind","id","target","requestDigest","observedAt","verified","reason"),("requestSent",))
    check("requestSent" not in observation or observation["requestSent"] is None or type(observation["requestSent"]) is bool,
          "Invalid transport send status.")
    # Only a confirmed pre-dispatch outage can be called unavailable. A lost
    # POST response is unknown even if the provider itself appears offline.
    if kind=="unavailable":
        check(observation.get("requestSent") is False and observation.get("reason") in
              ("dns-unavailable","connection-unavailable","provider-offline-before-send"),
              "A possibly sent request is unresolved, not a genuine pre-dispatch outage.")
    if kind=="denied":
        check(observation.get("reason") in ("permission-denied","rate-limited","protocol-denied"),
              "Require an explicit denial classification.")
    if kind=="unknown":
        check(observation.get("reason") in ("response-lost","unconfirmed-response"),
              "Require an unresolved response classification.")
    check("responseDigest" not in observation,"Do not fabricate a successful response receipt.")
    return replace(state,phase=which+"-"+kind,receipt_at=observation["observedAt"],last_event=observation["observedAt"])


def observe_open(state, observation):
    # Unknown can be reconciled by a verified accepted readback of the same ID;
    # not by issuing a second open request.
    check(state.phase in ("open-pending","open-unknown") and
          (state.phase!="open-unknown" or observation.get("kind")=="accepted"),"No pending open request to observe.")
    return _receipt(state,observation,"open")


def begin_work(state, *, current, now):
    check(state.phase=="opened" and now>=state.receipt_at and 0<now-state.forecast_at<=300,"Require an accepted prospective open before work.")
    state=_current(current,state,now)
    return replace(state,phase="working",started=now)


def record_review(state, *, current, now, review):
    check(state.phase=="working" and now>=state.started,"No prospective verification work to review.")
    state=_current(current,state,now)
    fields(review,("attemptId","target","main","pin","candidateSha256","candidateBlob","reviewDigest","performedAt","observedAt","reviewer","author","independent","approved","verified"))
    check(review["attemptId"]==state.id and review["pin"]==state.pin and review["candidateBlob"]==state.blob
          and review["author"]==state.author and _identifier(review["reviewer"])!=state.author and review["verified"] is True
          and review["target"]==state.target and review["main"]==state.main and review["candidateSha256"]==state.candidate
          and state.started<=_time(review["performedAt"])<=_time(review["observedAt"])<=now and now-review["performedAt"]<=REVIEW_TTL
          and review["independent"] is True and review["approved"] is True,
          "Require independent exact review after prospective work begins.")
    return replace(state,phase="reviewed",reviewed=now,review_digest=_hex(review["reviewDigest"],64),reviewer=review["reviewer"],review_performed=review["performedAt"])


def bind_staged_head(state, *, current, now, staged):
    """Validate supplied pre-push evidence, not permission to push or create a PR."""
    check(state.phase=="reviewed" and 0<=now-state.reviewed<=REVIEW_TTL
          and 0<=now-state.review_performed<=REVIEW_TTL,"No fresh performed prospective review.")
    state=_current(current,state,now)
    fields(staged,("attemptId","main","head","path","blob","candidateSha256","changedFiles","reviewDigest","verified","observedAt","creator","headRepository","headRef"))
    check(staged["attemptId"]==state.id and staged["creator"]==state.holder
          and staged["headRepository"]==state.holder+"/open-math-agents"
          and staged["headRef"]=="lts-proof-"+state.candidate[:24]
          and state.reviewed<=_time(staged["observedAt"])<=now and now-staged["observedAt"]<=300
          and staged["main"]==state.main and staged["path"]==state.path and staged["blob"]==state.blob
          and staged["candidateSha256"]==state.candidate and staged["reviewDigest"]==state.review_digest
          and type(staged["changedFiles"]) is int and staged["changedFiles"]==1 and staged["verified"] is True,
          "Staged one-file evidence does not match the exact review.")
    return replace(state,phase="staged",staged=now,head=_hex(staged["head"],40),staged_lease_until=current["leaseUntil"],head_repo=staged["headRepository"],head_ref=staged["headRef"])


def manual_body_digest(state):
    # The only allowed metadata text in this offline minimal route. A trusted
    # adapter checks the actual PR body, not an assertion about its contents.
    return digest(("Lease: "+state.lease_prefix+"\nAgent: "+state.agent+"\nModel: "+state.model).encode())


def bind_pr_dispatch(state, *, current, now, dispatch, id_evidence):
    """Bind the actual pre-dispatch attestation; adapter must CAS before POST."""
    check(state.phase=="staged" and 0<=now-state.staged<=300,"No fresh exact staged head.")
    check(0<=now-state.review_performed<=REVIEW_TTL,"No fresh performed prospective review at dispatch.")
    state=_current(current,state,now)
    fields(dispatch,("id","attemptId","creator","repository","base","baseSha","headRepository","headRef","headSha",
                     "path","blob","fileSha256","reviewDigest","observedAt","verified","prepushClear","prTitle","prBodyDigest",
                     "checkerReceiptDigest","checkerVerified","prepushReceiptDigest","archiveReceiptDigest","archiveVerified",
                     "sourceComparisonDigest"))
    ident=_identifier(dispatch["id"]); _random_id(id_evidence,ident,now,"dispatch")
    check(ident!=state.id and id_evidence["generatedAt"]>=state.staged and dispatch["attemptId"]==state.id and dispatch["creator"]==state.holder
          and dispatch["repository"]==UPSTREAM and dispatch["base"]=="main" and dispatch["baseSha"]==state.main
          and dispatch["headRepository"]==state.head_repo and dispatch["headRef"]==state.head_ref
          and dispatch["headSha"]==state.head and dispatch["path"]==state.path and dispatch["blob"]==state.blob
          and dispatch["fileSha256"]==state.candidate and dispatch["reviewDigest"]==state.review_digest
          and max(state.staged,id_evidence["generatedAt"])<=_time(dispatch["observedAt"])<=now and now-dispatch["observedAt"]<=300
          and dispatch["verified"] is True and dispatch["prepushClear"] is True
          and dispatch["prTitle"]==state.node and dispatch["prBodyDigest"]==manual_body_digest(state)
          and dispatch["checkerVerified"] is True and dispatch["archiveVerified"] is True
          and dispatch["sourceComparisonDigest"]==state.source_comparison
          and all(_hex(dispatch[k],64) for k in ("checkerReceiptDigest","prepushReceiptDigest","archiveReceiptDigest")),
          "Require exact creator, branch, review and fresh pre-push/STOP attestation.")
    return replace(state,phase="pr-create-pending",dispatch_id=ident,dispatch_digest=digest(canonical(dispatch)),
                   dispatch_at=now,dispatch_expiry=min(state.lease_until,state.wiki_until))


def observe_pr_unknown(state, observation):
    check(state.phase=="pr-create-pending","No pending dispatch to classify.")
    fields(observation,("dispatchId","dispatchDigest","attemptId","observedAt","verified","reason"))
    check(observation["dispatchId"]==state.dispatch_id and observation["dispatchDigest"]==state.dispatch_digest
          and observation["attemptId"]==state.id and observation["verified"] is True
          and _time(observation["observedAt"])>=state.last_event and observation["reason"] in
          ("response-lost","unconfirmed-response"),"Require verified unresolved same-dispatch evidence.")
    return replace(state,phase="pr-create-unknown",last_event=observation["observedAt"])


def observe_pr(state, receipt):
    """Record actual PR creation/readback bound to verified dispatch, not identical PR alone."""
    check(state.phase in ("pr-create-pending","pr-create-unknown"),"No actual dispatch awaiting receipt.")
    fields(receipt,("dispatchId","dispatchDigest","attemptId","creator","headRepository","headRef","createdByDispatch",
                   "number","url","repository","base","baseSha","headSha","path","blob","fileSha256",
                    "changedFiles","createdAt","observedAt","responseDigest","verified","prTitle","prBodyDigest"))
    n=receipt["number"]
    check(receipt["dispatchId"]==state.dispatch_id and receipt["dispatchDigest"]==state.dispatch_digest
          and receipt["attemptId"]==state.id and receipt["creator"]==state.holder and receipt["headRepository"]==state.head_repo
          and receipt["headRef"]==state.head_ref and receipt["createdByDispatch"] is True
          and type(n) is int and n>0 and receipt["url"]==f"https://github.com/{UPSTREAM}/pull/{n}"
          and receipt["repository"]==UPSTREAM and receipt["base"]=="main" and receipt["baseSha"]==state.main
          and receipt["headSha"]==state.head and receipt["path"]==state.path and receipt["blob"]==state.blob
          and receipt["fileSha256"]==state.candidate and type(receipt["changedFiles"]) is int and receipt["changedFiles"]==1
          and receipt["prTitle"]==state.node and receipt["prBodyDigest"]==manual_body_digest(state)
          and state.dispatch_at<=_time(receipt["createdAt"])<state.dispatch_expiry
          and receipt["createdAt"]-state.review_performed<=REVIEW_TTL
          and _time(receipt["observedAt"])>=max(receipt["createdAt"],state.last_event) and receipt["verified"] is True,
          "Actual PR receipt does not establish this dispatch and reviewed exact file and head.")
    return replace(state,phase="submitted",pr=n,pr_url=receipt["url"],pr_receipt=_hex(receipt["responseDigest"],64),
                   pr_observed=receipt["observedAt"],last_event=receipt["observedAt"])


def close_request(state, *, now, reporting):
    """Only truthful submitted closure; failed/released reporting requires separate review."""
    check(state.phase=="submitted" and state.pr>0 and _time(now)>=state.last_event,"No verified actual PR to report.")
    fields(reporting,("attemptId","target","holder","agent","model","observedAt","authorized","revoked","verified"))
    check(reporting["attemptId"]==state.id and reporting["target"]==state.target and reporting["holder"]==state.holder
          and reporting["agent"]==state.agent and reporting["model"]==state.model
          and state.last_event<=_time(reporting["observedAt"])<=now and now-reporting["observedAt"]<=300
          and reporting["authorized"] is True and reporting["revoked"] is False and reporting["verified"] is True,
          "Require fresh independent reporting authority, even after lease release.")
    payload=dict(id=state.id,target=state.node,agent=state.agent,outcome="submitted",plan_after=AFTER,
                 final_sha=state.candidate,pr_url=state.pr_url)
    return replace(state,phase="close-pending",request=digest(canonical(payload)),request_at=now,last_event=now),payload


def observe_close(state, observation):
    check(state.phase in ("close-pending","close-unknown") and
          (state.phase!="close-unknown" or observation.get("kind")=="accepted") and
          _time(observation.get("observedAt"))>=state.pr_observed,"No matching pending close request.")
    return _receipt(state,observation,"close")


def observe_cleanup(state, *, wiki, desk, now):
    """Record verified actual cleanup of both leases after the PR, without dispatch.

    The guide's exact named-leaf cleanup endpoint must be independently confirmed
    by the adapter. A missing/unknown receipt is not represented as released.
    """
    check(state.phase in ("submitted","close-pending","close-unknown","closed") and not state.wiki_cleanup
          and not state.desk_cleanup and _time(now)>=state.last_event,
          "Require a submitted attempt and previously unrecorded actual cleanup.")
    for item,kind,lease in ((wiki,"wiki",state.wiki_claim),(desk,"desk",state.lease)):
        fields(item,("attemptId","target","holder","kind","leaseDigest","outcome","prUrl","observedAt","receiptDigest","verified"))
        check(item["attemptId"]==state.id and item["target"]==state.target and item["holder"]==state.holder
              and item["kind"]==kind and item["leaseDigest"]==lease and item["prUrl"]==state.pr_url
              and item["outcome"] in (("submitted","released") if kind=="wiki" else ("submitted","settled"))
              and state.pr_observed<=_time(item["observedAt"])<=now and item["verified"] is True,
              "Require exact confirmed cleanup receipt; unknown is unresolved.")
    return replace(state,wiki_cleanup=_hex(wiki["receiptDigest"],64),desk_cleanup=_hex(desk["receiptDigest"],64),last_event=now)
