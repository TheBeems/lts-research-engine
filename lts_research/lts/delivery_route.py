"""Explicit lead-operated GitHub-first delivery; journal before every public write."""
from contextlib import closing
from pathlib import Path
import re
from math import ceil
import sqlite3
from time import sleep, time
from urllib.parse import quote, urlencode, urlsplit, parse_qs

from lts_research.lts import delivery_cli, network, site_transport
from lts_research import onboarding, project
from lts_research.config import ConfigError, check, fields, fingerprint, parse
from lts_research.ledger import canonical, digest
from lts_research.lts.verification import UPSTREAM

POLICY = ".lts/delivery-routing-v1.json"
MODE = ("github-only", "github-then-site")
RETRY = 120
HOLD_STAGES = frozenset({"github-check", "github-unknown", "site-signing", "site-unknown",
                         "site-shadow", "site-held", "site-refused", "blocked"})


def mode(root):
    p = project.local(root, POLICY)
    if not p.is_file():
        return "github-only"
    saved = parse(p.read_bytes())
    fields(saved, ("version","mode"))
    check(saved["version"] == 1 and saved["mode"] in MODE, "Invalid delivery routing setting.")
    return saved["mode"]


def _read_access(root):
    from lts_research.store import Store
    from lts_research.lts.github_evidence import authorize_read
    with Store(project.settings(root), readonly=True) as db:
        run = db.bind({})
    check(run["permissions"]["storage"] == "vault", "Enable private delivery journaling.")
    authorize_read(run["permissions"])
    return run


def _approved(root):
    delivery_cli.require_public(root)
    return _read_access(root)


def permissions(root):
    check(mode(root) == "github-then-site","Explicitly enable GitHub-then-site.")
    return _approved(root)


def configure(root, value):
    from lts_research.research import campaign
    from lts_research import journey
    campaign.require_owner(root)
    onboarding.require_closed(root, restricting=value == "github-only")
    check(value in MODE, "Unknown delivery route.")
    if value == "github-then-site":
        _approved(root)
    journey.write(root, POLICY, dict(version=1, mode=value))
    return dict(mode=value, submitted=False)


def dbpath(root):
    return project.local(root, "vault/delivery.sqlite")


def status(root):
    path = dbpath(root)
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='routed'").fetchone():
            return []
        return [parse(row[0]) for row in db.execute("SELECT data FROM routed ORDER BY rowid")]


def reserved(root, path):
    return any(r["path"] == path for r in status(root))


def _table(db):
    db.execute("CREATE TABLE IF NOT EXISTS routed(path TEXT PRIMARY KEY, id TEXT UNIQUE, data BLOB)")
    db.execute("CREATE TABLE IF NOT EXISTS dispatch(path TEXT PRIMARY KEY, job TEXT UNIQUE)")


def start(root, initial):
    """Atomically reserve the exact path alongside existing automatic dispatches."""
    with closing(sqlite3.connect(dbpath(root))) as db, db:
        db.execute("BEGIN IMMEDIATE")
        _table(db)
        prior = db.execute("SELECT data FROM routed WHERE path=?", (initial["path"],)).fetchone()
        if prior:
            saved = parse(prior[0])
            check(saved["id"] == initial["id"] and saved["packetDigest"] == initial["packetDigest"],
                  "An earlier exact route must be reconciled; do not replace its evidence.")
            return saved
        check(not db.execute("SELECT 1 FROM dispatch WHERE path=?", (initial["path"],)).fetchone(),
              "Prior delivery dispatch exists. Reconcile before attempting any route.")
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='individual'").fetchone():
            for (raw,) in db.execute("SELECT summary FROM individual"):
                row=parse(raw)
                check(row.get("path")!=initial["path"] or row.get("stage")=="released",
                      "Previous automatic attempt may hold this assignment.")
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='jobs'").fetchone():
            for (raw,) in db.execute("SELECT state FROM jobs"):
                row = parse(raw)
                check(row["path"] != initial["path"] or (
                    not row["pr"] and row["stage"] not in ("closed","monitor","await-sync","conflict","unavailable")),
                    "An earlier GitHub delivery may exist. Reconcile it before routing.")
        db.execute("INSERT INTO dispatch VALUES(?,?)", (initial["path"], "route:"+initial["id"]))
        db.execute("INSERT INTO routed VALUES(?,?,?)", (initial["path"],initial["id"],canonical(initial)))
    return initial


def update(root, state, **changes):
    next_state = state | changes
    if "stage" in changes and changes["stage"] in ("ready","site-ready","github-check","github-received","site-received"):
        if "reason" not in changes and "reason" in next_state:
            next_state["lastFailure"]=next_state.pop("reason")
    return replace_state(root,state,next_state)


def replace_state(root,state,next_state):
    # Used for exact rollback to a prior unsent snapshot only when admission
    # explicitly confirms no transport was invoked. CAS retains the journal fence.
    with closing(sqlite3.connect(dbpath(root))) as db, db:
        changed = db.execute("UPDATE routed SET data=? WHERE path=? AND data=?",
                             (canonical(next_state),state["path"],canonical(state)))
        check(changed.rowcount == 1, "Concurrent delivery change. Reload without sending.")
    return next_state


def packet_check(root, packet, confirmed, clock=time):
    """Reuse the complete screening, exact proof receipts and archive validators.

    The trusted coordinator confirms actual owner-scoped public observations,
    not an arbitrary 'verified' flag in the packet. No PR topology is required
    to establish the mathematical candidate's source and eligibility.
    """
    from lts_research.lts import api_delivery_gate as api, screen, preflight, desk_busy
    from lts_research.research import assignment
    from lts_research.lts.problem_inventory import history_matches
    from lts_research.lts.target_cli import read_snapshot
    run = permissions(root)
    check(confirmed is True, "Trusted lead must confirm the actual complete current source, duplicate and claim observations.")
    fields(packet, ("version","owner","agent","model","target","path","file","sha256","review",
                    "lean","archive","screen","claimFile","claimSha256","claimRequest","claimObservedAt","joinFile","joinSha256"),
           ("pr","reductionInventory","siteKeySha256"))
    check(packet["version"] == 1 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}",packet["owner"])
          and all(isinstance(packet[k],str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}",packet[k])
                  for k in ("agent","model")) and packet["model"]!="unknown",
          "Require actual accountable holder, agent and model.")
    target=api.normalize_target(packet["target"])
    check(target == packet["target"] and target.startswith(("catalogue/","extra/"))
          and packet["path"].startswith(("proofs/","reductions/")),
          "Only one new original registered mathematical proof or reduction.")
    api.target_paths(target,packet["path"])
    raw=desk_busy.source_file(root,packet["file"],packet["sha256"],524288)
    check(Path(packet["file"]).name==Path(packet["path"]).name
          and preflight.require_path(raw,packet["path"],packet["owner"])==packet["sha256"],
          "Wrong exact original candidate file.")
    screen_packet=packet["screen"]
    authorize_packet(root, packet, raw, confirmed, clock)
    check(not screen_packet.get("researchOnly") and not screen_packet.get("deskOnly")
          and 0<=clock()-screen_packet["observedAt"]<=300,
          "Require an independently reviewed, complete current public source screen, not desk-only research.")
    desk_busy.checked_lean(root,packet["lean"],packet["sha256"],raw,packet["path"])
    desk_busy.archived(root,packet["archive"],raw)
    reviewed_join=desk_busy.source_file(root,packet["joinFile"],packet["joinSha256"],512*1024)
    check(b"SITE RECEIPTS" in reviewed_join and b"Only the public key is sent" in reviewed_join
          and b"A shadow receipt alone is not live delivery" in reviewed_join,
          "Review the actual current official site protocol before routing.")
    decision,_=assignment.choose(root,run,target,screen_packet)
    check(decision and not history_matches(screen_packet["inventories"][target]),
          "Current exact target or historical contribution blocks delivery.")
    if packet["path"].startswith("reductions/"):
        graph,pin=read_snapshot(Path(decision["snapshot"]))
        inv=packet.get("reductionInventory")
        check(inv and screen.evaluate(graph,decision["target"],pin,inv,
              strategy=run["searchStrategy"],reduction_path=packet["path"])["eligible"]
              and not history_matches(inv),"Require clear exact reduction-file coverage.")
    claim_raw=desk_busy.source_file(root,packet["claimFile"],packet["claimSha256"],2_000_000)
    claim=parse(claim_raw)
    node=".".join(target.split("/")[1:])
    notes=screen_packet["desk"][target]["notes"]
    lease=claim.get("lease")
    req=urlsplit(packet["claimRequest"])
    query=parse_qs(req.query,strict_parsing=True,keep_blank_values=True)
    needed=dict(handle=[packet["owner"]],agent=[packet["agent"]],model=[packet["model"]],problem=[node])
    check(req.scheme=="https" and req.netloc=="lefttosolve.com" and req.path=="/api/desk/next"
          and not req.fragment and all(query.get(k)==v for k,v in needed.items())
          and set(query)<=set(needed)|{"kind","event","exact"} and query.get("event",["0"])==["0"]
          and query.get("exact",["1"])==["1"]
          and query.get("kind",["open"]) in (["open"],["known"],["step"],["impact"])
          and type(packet["claimObservedAt"]) in (int,float) and 0<=packet["claimObservedAt"]<=clock(),
          "Bind the original exact named claim request to the actual requested holder.")
    if "siteKeySha256" in packet:
        desk_busy.hex_sha(packet["siteKeySha256"])
    check(isinstance(lease,str) and re.fullmatch(r"[a-zA-Z0-9._-]{9,512}",lease)
          and not lease.startswith("offline-") and claim.get("degraded",False) is False
          and claim["problem"]["id"]==node and claim["file"]==screen.contribution_path(target)
          and claim["lastNote"]==max((n["id"] for n in notes),default=0)
          and not claim.get("stop") and not claim.get("STOP")
          and all(claim["problem"].get(k) is not None for k in ("statement","lean","module")),
          "Current real named lease and exact registered statement not established.")
    if packet["path"].startswith("proofs/"):
        from lts_research.lts.delivery_session import exact_file
        exact_file(raw,claim)
    else:
        from lts_research.lts.api_delivery_gate import imports
        first=preflight.uncomment(claim["skeleton"]).strip().splitlines()[0].strip()
        actual_first=preflight.uncomment(raw.decode()).strip().splitlines()[0].strip()
        check(first.startswith("import ") and actual_first==first and first.split()[1] in imports(raw),
              "Reduction must begin with the actual registered prerequisite.")
    if "pr" in packet:
        pr=packet["pr"]
        fields(pr,("spec","evidence"))
        delivery_cli.validate(pr["spec"])
        check(all(pr["spec"][k]==packet[k] for k in ("owner","path","file","sha256"))
              and all(pr["evidence"][k]==packet[k] for k in ("target","review","screen"))
              and pr["evidence"]["revision"]==packet["review"]["revision"]
              and not pr["evidence"].get("deskBusy")
              and pr["evidence"]["observedAt"]==screen_packet["observedAt"],
              "GitHub handoff must bind the same exact independently reviewed candidate.")
        if "reductionInventory" in packet:
            check(pr["evidence"].get("reductionInventory")==packet["reductionInventory"],
                  "Different reduction inventory.")
    return raw,claim,run


def authorize_packet(root, packet, raw, confirmed, clock):
    screen = packet["screen"]
    delivery_cli.authorize_version(root, packet["path"], raw, packet["review"], screen["main"],
                                  packet["target"], screen["observedAt"], authorized=confirmed,
                                  routed=True, clock=clock)


def local_current(root,packet,clock):
    permissions(root)
    from lts_research.lts.desk_busy import source_file
    raw = source_file(root,packet["file"],packet["sha256"],524288)
    authorize_packet(root, packet, raw, True, clock)


def fresh(root, packet, claim, *, get, request, clock=time, site=False):
    """Fresh official named status, no pending receipt, original lease heartbeat."""
    local_current(root,packet,clock)
    node=claim["problem"]["id"]
    if site:
        problem=parse(get("/api/problems/"+quote(node,safe="")))
        check(problem.get("id")==node and all(problem.get(k) is False for k in ("solved","refuted","blocked"))
              and problem.get("solution") is None
              and not any(problem.get(k) for k in ("pending","proof_pending","flagged","misstated","editorialHold","stop"))
              and problem.get("status") not in ("proof_pending","hold","settled","blocked")
              and all(problem.get(k)==claim["problem"][k] for k in ("statement","lean","module")),
              "Target changed, proof pending, held or settled.")
        brief=get("/p/"+quote(node,safe="")+"/agent.txt")
        check(node.encode() in brief and not any(x in brief.upper() for x in (
              b"PROOF ON HOLD",b"REVIEW ONLY",b"REPORTED SOLVED ELSEWHERE, BEING CHECKED",b"PROOF PENDING")),
              "Exact target held or unavailable.")
        taken=parse(get("/api/desk/taken?"+urlencode(dict(ids=node,by=packet["owner"]))))
        check(isinstance(taken.get("taken"),dict) and node not in taken["taken"],
              "An existing or pending filing must be reconciled.")
        from lts_research.lts.screen import contribution_path
        paths=",".join(sorted({packet["path"],contribution_path(packet["target"])}))
        q=parse(get("/api/queue?"+urlencode(dict(view="earliest",paths=paths))))
        check(q.get("enabled") is True and q.get("live") is True
                  and isinstance(q.get("earliest"),dict) and not q["earliest"],
                  "Site not live or an earlier receipt is pending.")
    from lts_research.lts.public_evidence import DESK
    beat=request(DESK,"beat",query=dict(lease=claim["lease"],since=claim["lastNote"],problem=node))
    check(beat.get("notes")==[] and beat.get("last_note")==claim["lastNote"]
          and not beat.get("STOP") and not beat.get("stop")
          and beat.get("status","active") in ("active","ok")
          and isinstance(beat.get("team"),list), "Desk STOP, HOLD, changed notes or expired lease.")
    permissions(root)
    check(0<=clock()-packet["screen"]["observedAt"]<=300, "Evidence expired during fresh checks.")
    from lts_research.lts.desk_busy import source_file
    raw = source_file(root,packet["file"],packet["sha256"],524288)
    authorize_packet(root, packet, raw, True, clock)
    return True


def gh_probe(root, packet):
    """Actual read only, before any GitHub POST; missing CLI is distinct from 401."""
    from lts_research.lts.github_backoff import gh, Cooldown
    wait=Cooldown(project.local(root,"workspace/github-wait-v1.sqlite"))
    result=parse(wait.call(gh,("--method","GET","user")))
    check(result.get("login")==packet["owner"] and type(result.get("id")) is int and result["id"]>0,
          "Authenticated GitHub holder differs.")


def gh_prepare(root, packet):
    from lts_research.lts.github_evidence import github, authorize_read
    if "pr" not in packet:
        return None
    def read(repo,url):
        authorize_read(permissions(root)["permissions"])
        return parse(github(url,repository=repo))
    return delivery_cli.handoff(root,packet["pr"]["spec"],packet["pr"]["evidence"],read,
                                api_topology=True, route_dispatch=True)


class GitHubWriteRefused(ConfigError):
    """An explicit refusal, not a technical pre-write failure."""
    def __init__(self,status=None):
        self.status=int(status) if status else None
        super().__init__("Official GitHub write refused.")


class GitHubWriteUnknown(ConfigError):
    def __init__(self,status=None):
        self.status=int(status) if status else None
        super().__init__("PR creation unconfirmed.")


def http_status(exc):
    return {"githubHttpStatus":exc.status} if type(getattr(exc,"status",None)) is int else {}


def _gh_create(packet,claim,payload):
    from lts_research.lts.github_backoff import GitHubCliUnavailable, refusal
    import subprocess
    body=f"Lease: {claim['lease'][:8]}\nAgent: {packet['agent']}\nModel: {packet['model']}"
    request=dict(title=claim["problem"]["id"],body=body,head=payload["head"],base="main")
    try:
        result=network.github_cli(["gh","api","--hostname","github.com","--include","--method","POST",
                               "repos/"+UPSTREAM+"/pulls","--input","-"],
                              invoke=subprocess.run,operation="write",preserve_include=True,
                              input=canonical(request),capture_output=True,timeout=30)
    except FileNotFoundError:
        raise GitHubCliUnavailable() from None  # No process, no write.
    except (OSError,subprocess.SubprocessError):
        raise ConfigError("PR creation unconfirmed.") from None
    raw,headers=result.stdout,{}
    if raw.startswith(b"HTTP/"):
        split=re.search(br"\r?\n\r?\n",raw[:65536])
        check(split,"PR response unconfirmed.")
        first,*lines=raw[:split.start()].decode("iso-8859-1").splitlines()
        status=re.match(r"HTTP/\S+ (\d{3})\b",first)
        check(status,"PR response unconfirmed.")
        headers={k.lower():v.strip() for k,v in (line.split(":",1) for line in lines if ":" in line)}
        headers[":status"]=status[1]
        raw=raw[split.end():]
    denied=refusal(result.stderr,headers,time())
    if denied:
        raise denied
    if headers.get(":status") in ("400","401","403","404","422"):
        raise GitHubWriteRefused(headers.get(":status"))
    if result.returncode and not headers and re.search(
          rb"(?:to get started with GitHub CLI, please run:\s+gh auth login|you are not logged into any GitHub hosts)",
          result.stderr,re.I):
        raise GitHubCliUnavailable()
    if not (result.returncode==0 and headers.get(":status")=="201" and 0<len(raw)<=2_000_000):
        raise GitHubWriteUnknown(headers.get(":status"))
    received=parse(raw)
    check(type(received.get("number")) is int and received["number"]>0,"PR creation unconfirmed.")
    return received["number"]


def gh_create(root,packet,claim,payload):
    from lts_research.lts.github_backoff import Cooldown
    permissions(root)
    wait=Cooldown(project.local(root,"workspace/github-wait-v1.sqlite"))
    def send():
        permissions(root)
        check(0<=time()-packet["screen"]["observedAt"]<=300 and time()<packet["pr"]["evidence"]["leaseUntil"],
              "Exact authority expired before PR creation.")
        with network.guarded(lambda: check(
            permissions(root) and 0<=time()-packet["screen"]["observedAt"]<=300
            and time()<packet["pr"]["evidence"]["leaseUntil"],"Exact authority expired during local admission.")):
            return _gh_create(packet,claim,payload)
    return wait.call(send)


def gh_readback(root, packet, number=None):
    from lts_research.lts.github_evidence import github, authorize_read
    if "pr" not in packet:
        return None
    spec=packet["pr"]["spec"]
    def read(repo,url):
        authorize_read(_read_access(root)["permissions"])
        value=parse(github(url,repository=repo))
        if repo==UPSTREAM and re.fullmatch(r"pulls/[1-9][0-9]*",url):
            check(value["user"]["login"]==packet["owner"] and value["title"]==".".join(packet["target"].split("/")[1:]),
                  "GitHub PR bound to another author or target.")
        return value
    stage,pr=delivery_cli.inspect(spec,delivery_cli.blob(root,spec),dict(pr=number),read)
    if stage in ("monitor","closed") and pr and (number is None or pr==number):
        return dict(stage="github-received",submitted=True,pr=pr,official=None,credit=None,
                    receipt=f"https://github.com/{UPSTREAM}/pull/{pr}")
    return None


def site_readback(root, state, get):
    _read_access(root)
    return site_transport.readback(parse(get("/api/submissions/"+state["submission"])),state)


def _release(root,state,claim,request):
    # Receipt is already durable. Release is separate and never re-dispatches.
    from lts_research.lts.public_evidence import DESK
    try:
        _read_access(root)
        request(DESK,"release",query=dict(lease=claim["lease"],reason="submitted"))
    except (ConfigError,OSError):
        return update(root,state,deskRelease="unknown")
    return update(root,state,deskRelease="confirmed")


def dispatch(root,packet,confirmed,public_key,*,wait=False,clock=time,pause=sleep,
             probe=None,prepare=None,create=None,read_pr=None,
             signer=None,post=None,get=None,request=None):
    from lts_research.lts.github_backoff import GitHubCliUnavailable,GitHubTransient,RateLimited,GitHubLoginRequired,GitHubReadUnavailable,GitHubLocalCaptureFailure
    from lts_research.lts.public_evidence import desk_get
    from lts_research.lts.individual import request as desk_request
    get=get or desk_get
    request=request or desk_request
    probe,prepare,create,read_pr=probe or gh_probe,prepare or gh_prepare,create or gh_create,read_pr or gh_readback
    signer,post=signer or site_transport.sign_agent,post or site_transport.post
    raw,claim,_=packet_check(root,packet,confirmed,clock)
    core=dict(owner=packet["owner"],path=packet["path"],sha256=packet["sha256"],target=packet["target"])
    initial=core | dict(id=fingerprint(core),packetDigest=fingerprint({k:v for k,v in packet.items() if k!="pr"}),
        revision=packet["review"]["revision"],claimSha256=packet["claimSha256"],
        stage="ready",attempts=0,submitted=False)
    state=start(root,initial)
    if state["stage"]=="github-preparation-required" and "pr" not in packet:
        return state | dict(nextAction="Prepare the exact single-file GitHub branch first.")
    if state["stage"] in HOLD_STAGES or state["submitted"] is True:
        return state | dict(nextAction="Reconcile existing delivery; do not send again.")
    if state["stage"] in ("github-wait","site-wait") or (state["stage"]=="site-ready" and "retryAt" in state):
        if clock()<state["retryAt"]:
            delay=state["retryAt"]-clock()
            if not wait or delay>RETRY or state["retryAt"]>=packet["screen"]["observedAt"]+300:
                return state
            pause(max(0,delay))
        check(clock()>=state["retryAt"],"Retry not due.")
    check(state["stage"] in ("ready","github-wait","github-preparation-required","site-ready","site-wait"),
          "Existing route requires reconciliation.")
    if state["stage"] not in ("site-ready","site-wait"):
        permissions(root)
        check(0<=clock()-packet["screen"]["observedAt"]<=300,"Refresh exact evidence before retry.")
        state=update(root,state,stage="github-check",attempts=state["attempts"]+1)
        try:
            with network.guarded(lambda:local_current(root,packet,clock)), network.retrying(state["attempts"]>1):
                probe(root,packet)
                payload=prepare(root,packet)
            if payload is None:
                return update(root,state,stage="github-preparation-required",attempts=state["attempts"]-1)
        except network.Deferred as exc:
            # The shared coordinator did not dispatch the deferred transport.
            # A deferral is not another actual failure or a fallback trigger.
            return update(root,state,stage="github-wait",attempts=state["attempts"]-1,
                          retryAt=ceil(max(clock(),exc.until or 0)))
        except GitHubCliUnavailable:
            # No HTTP access refusal, and no public dispatch yet.
            state=update(root,state,stage="site-ready",githubFailure="cli-unavailable")
        except GitHubLocalCaptureFailure as exc:
            state=update(root,state,stage="site-ready",githubFailure="local-http-capture-unavailable",**http_status(exc))
        except RateLimited as exc:
            return update(root,state,stage="blocked",reason="github-rate-limit",
                          retryAt=max(clock()+900,exc.until,ceil(network.provider_hold("github"))),**http_status(exc))
        except GitHubTransient as exc:
            now=clock()
            if exc.status is None:
                # Read/launch failed locally without an observed provider HTTP
                # status. Complete independent current site evidence is still
                # required; no artificial provider cooldown.
                state=update(root,state,stage="site-ready",githubFailure="local-read-transport-unavailable")
            elif state["attempts"]==1:
                retry_at=max(now+RETRY,ceil(exc.retry_at or 0),ceil(network.provider_hold("github")))
                state=update(root,state,stage="github-wait",retryAt=retry_at,**http_status(exc))
                if wait and retry_at<=now+RETRY and retry_at<packet["screen"]["observedAt"]+300:
                    return dispatch(root,packet,confirmed,public_key,wait=True,clock=clock,pause=pause,
                                    probe=probe,prepare=prepare,create=create,read_pr=read_pr,
                                    signer=signer,post=post,get=get,request=request)
                return state
            else:
                shared_hold=network.provider_hold("github")
                if shared_hold>now or (exc.retry_at is not None and exc.retry_at>now+RETRY):
                    return update(root,state,stage="blocked",reason="github-retry-after",
                                  retryAt=ceil(max(shared_hold,exc.retry_at or 0)),**http_status(exc))
                state=update(root,state,stage="site-ready",githubFailure="two-technical-read-failures",**http_status(exc))
        except (GitHubLoginRequired,GitHubReadUnavailable) as exc:
            return update(root,state,stage="blocked",reason="github-preflight-not-clear",**http_status(exc))
        except (ConfigError,OSError,ValueError,KeyError,TypeError):
            return update(root,state,stage="blocked",reason="github-preflight-not-clear")
        else:
            try:
                with network.guarded(lambda:local_current(root,packet,clock)):
                    fresh(root,packet,claim,get=get,request=request,clock=clock)
            except network.Deferred as exc:
                return update(root,state,stage="github-wait",attempts=state["attempts"]-1,
                              retryAt=ceil(max(clock(),exc.until or 0)))
            except (ConfigError,OSError,ValueError,KeyError,TypeError):
                return update(root,state,stage="blocked",reason="current-target-or-lease-not-clear")
            # Write the unknown state first; no retry/site route even after a crashed POST.
            unsent=state
            state=update(root,state,stage="github-unknown",submitted=None,
                         branch=packet["pr"]["spec"]["branch"],head=packet["pr"]["spec"]["head"])
            try:
                with network.guarded(lambda:local_current(root,packet,clock)), network.retrying(state["attempts"]>1):
                    number=create(root,packet,claim,payload)
            except network.Deferred as exc:
                # Admission specifically proves this POST did not run.
                return replace_state(root,state,unsent | dict(stage="github-wait",attempts=unsent["attempts"]-1,
                                                              retryAt=ceil(max(clock(),exc.until or 0))))
            except GitHubCliUnavailable:
                # Observed local login prompt or missing executable, not HTTP denial.
                # The actual local login prompt proves no POST was sent.
                state=update(root,state,stage="site-ready",submitted=False,githubFailure="cli-unavailable")
            except RateLimited as exc:
                return update(root,state,stage="blocked",submitted=False,reason="github-rate-limit",
                              retryAt=max(clock()+900,exc.until,ceil(network.provider_hold("github"))),**http_status(exc))
            except GitHubWriteRefused as exc:
                return update(root,state,stage="blocked",submitted=False,reason="github-write-refused",**http_status(exc))
            except GitHubWriteUnknown as exc:
                details=http_status(exc)
                return update(root,state,**details) if details else state
            except (ConfigError,OSError,ValueError,KeyError,TypeError):
                return state
            else:
                state=update(root,state,pr=number)
                try:
                    result=read_pr(root,packet,number)
                except (ConfigError,OSError,ValueError,KeyError,TypeError):
                    return state
                if result:
                    return _release(root,update(root,state,**result),claim,request)
                return state
    # A local capture/launch failure is not a new provider incident. But it
    # cannot bypass an already-active, separately configured coordination hold.
    if state["stage"]=="site-ready":
        hold=network.provider_hold("github")
        if hold>clock():
            return update(root,state,retryAt=ceil(max(hold,state.get("retryAt",0))))
    # Site-only fallback requires fresh complete common evidence, not a GitHub branch comparison.
    unsent=state
    try:
        permissions(root)
        check("siteKeySha256" in packet and public_key is not None
              and site_transport.public_key_digest(public_key)==packet["siteKeySha256"],
              "Select the independently confirmed registered public signing key.")
        if state.get("siteAttempts",0):
            check(state["siteAttempts"]==1 and state.get("siteNonreceiptReason") in
                  ("main_index_unavailable","busy","blob_store_unavailable","store_size_unknown")
                  and 0<=clock()-state["signedAt"]<900,
                  "No valid same-manifest retry for this site attempt.")
            identity=site_transport.manifest(packet["owner"],packet["agent"],packet["model"],packet["path"],raw,
                clock=lambda:state["signedAt"],nonce=lambda _:state["siteNonce"])
            check(identity["submission"]==state["submission"] and
                  digest(identity["manifest"].encode())==state["manifestSha256"],
                  "Same deterministic signed manifest required for site retry.")
        else:
            identity=site_transport.manifest(packet["owner"],packet["agent"],packet["model"],packet["path"],raw,clock=clock)
        state=update(root,state,stage="site-signing")
        signature=signer(public_key,identity["manifest"])
        check(site_transport.signing_key_digest(signature)==packet["siteKeySha256"],
              "Signer differs from the independently confirmed registered public key.")
        payload=site_transport.body(identity,signature,packet["path"],raw)
        # Sign first; check STOP and current authority immediately before the actual request.
        with network.guarded(lambda:local_current(root,packet,clock)):
            fresh(root,packet,claim,get=get,request=request,clock=clock,site=True)
        permissions(root)
    except network.Deferred as exc:
        return replace_state(root,state,unsent | dict(retryAt=ceil(max(clock(),exc.until or 0,unsent.get("retryAt",0)))))
    except (ConfigError,OSError,ValueError,KeyError,TypeError):
        return update(root,state,stage="blocked",reason="current-site-evidence-or-signer-not-clear")
    state=update(root,state,stage="site-unknown",submitted=None,submission=identity["submission"],
                 manifestSha256=digest(identity["manifest"].encode()),gitBlob=identity["gitBlob"],
                 sigDigest=site_transport.signature_digest(signature),siteNonce=identity["siteNonce"],
                 signedAt=identity["signedAt"],siteAttempts=state.get("siteAttempts",0)+1)
    try:
        permissions(root)
    except ConfigError:
        return update(root,state,stage="blocked",submitted=False,reason="public-authority-revoked")
    try:
        def site_current():
            local_current(root,packet,clock)
            check(0<=clock()-identity["signedAt"]<900,"Signed manifest expired during local admission.")
        try:
            with network.guarded(site_current), network.retrying(state["siteAttempts"]>1):
                response=post(payload)
        except network.Deferred as exc:
            # Only this pre-POST admission proves no write. A later receipt
            # GET deferral must leave the actual write unknown.
            return replace_state(root,state,unsent | dict(retryAt=ceil(max(clock(),exc.until or 0,unsent.get("retryAt",0)))))
        code,reply=response[:2]
        retry_at=response[2] if len(response)==3 else None
        hint=site_transport.receipt_hint(code,reply,state)
        if hint["stage"]=="site-retryable":
            reason=hint["reason"]
            if state["siteAttempts"]==1 and retry_at is not False:
                retry=max(clock()+RETRY,ceil(retry_at or 0),ceil(network.provider_hold("desk")))
                state=update(root,state,stage="site-wait",submitted=False,retryAt=retry,
                             siteHttpStatus=code,siteNonreceiptReason=reason)
                if wait and retry<=clock()+RETRY and retry<packet["screen"]["observedAt"]+300:
                    return dispatch(root,packet,confirmed,public_key,wait=True,clock=clock,pause=pause,
                                    probe=probe,prepare=prepare,create=create,read_pr=read_pr,
                                    signer=signer,post=post,get=get,request=request)
                return state
            return update(root,state,stage="site-refused",submitted=False,siteHttpStatus=code,
                          reason=reason,siteNonreceiptReason=reason)
        state=update(root,state,siteHttpStatus=code,**hint)
        if state["stage"] in ("site-refused","site-shadow","site-held"):
            return update(root,state,submitted=False)
        result=site_readback(root,state,get)
    except site_transport.SiteWriteUnknown as exc:
        return update(root,state,siteHttpStatus=exc.status) if type(exc.status) is int else state
    except (ConfigError,OSError,ValueError,KeyError,TypeError):
        return state
    if result:
        return _release(root,update(root,state,**result),claim,request)
    return state


def refresh(root, packet, confirmed, *, clock=time):
    """Refresh a genuinely unsent route after a stale screen or corrected signing setup.

    A write of unknown outcome is never refreshable. Existing provider cooldown
    remains binding and the original one-retry budget is not reset.
    """
    packet_check(root,packet,confirmed,clock)
    core={k:packet[k] for k in ("owner","path","sha256","target")}
    rows=[r for r in status(root) if r["id"]==fingerprint(core)]
    check(len(rows)==1,"Unknown exact routed candidate.")
    state=rows[0]
    stage=state["stage"]
    changes={}
    check(state["submitted"] is False and
          (stage in ("ready","github-wait","github-preparation-required","site-ready","site-wait")
           or stage=="blocked"), "A prior public dispatch may exist; reconcile it.")
    if stage=="blocked":
        reason=state.get("reason")
        if reason=="current-site-evidence-or-signer-not-clear":
            check(state.get("githubFailure") in ("cli-unavailable","local-read-transport-unavailable","local-http-capture-unavailable","two-technical-read-failures"),
                  "Need a verified pre-dispatch technical failure.")
            stage="site-wait" if state.get("siteAttempts")==1 and state.get("siteNonreceiptReason") else "site-ready"
        elif reason=="github-rate-limit":
            check(state["attempts"]==1 and clock()>=max(state["retryAt"],network.provider_hold("github")),
                  "Provider cooldown or retry budget still blocks this route.")
            stage="github-wait"
        elif reason=="github-retry-after":
            # This hold follows the second actual transient *read* failure.
            # The full provider delay must expire, but another GitHub attempt
            # would exceed our budget. Fresh independent site checks still
            # run at dispatch, including key registration and the lease beat.
            check(state["attempts"]==2 and state.get("githubHttpStatus") in (502,503,504)
                  and clock()>=max(state["retryAt"],network.provider_hold("github"))
                  and not any(k in state for k in ("branch","head","submission")),
                  "Provider cooldown or prior dispatch still blocks this route.")
            stage="site-ready"
            changes["githubFailure"]="two-technical-read-failures"
        else:
            raise ConfigError("Prior refusal is not refreshable; reconcile its underlying issue separately.")
    check(not any(k in state for k in ("pr","receipt")) and
          ("submission" not in state or (stage=="site-wait" and state.get("siteAttempts")==1
              and state.get("siteNonreceiptReason") in ("main_index_unavailable","busy","blob_store_unavailable","store_size_unknown"))),
          "Prior dispatch must be reconciled instead of refreshed.")
    return update(root,state,stage=stage,revision=packet["review"]["revision"],
                  packetDigest=fingerprint({k:v for k,v in packet.items() if k!="pr"}),
                  claimSha256=packet["claimSha256"],**changes)


def reconcile(root, key, packet=None, *, get=None, read_pr=gh_readback):
    """Read only; a missing or conflicting receipt preserves uncertainty."""
    from lts_research.lts.public_evidence import desk_get
    _read_access(root)
    rows=[r for r in status(root) if r["id"]==key]
    check(len(rows)==1,"Unknown routed delivery.")
    state=rows[0]
    if state["stage"] not in ("site-unknown","github-unknown"):
        return state
    try:
        if state["stage"]=="site-unknown":
            result=site_readback(root,state,get or desk_get)
        else:
            check(packet and packet.get("pr") and
                  all(packet[k]==state[k] for k in ("owner","path","sha256","target")) and
                  all(packet["pr"]["spec"][k]==state[k] for k in ("branch","head","owner","path","sha256"))
                  and packet["pr"]["spec"]["origin"]=="original"
                  and packet["pr"]["spec"]["file"]==packet["file"],
                  "Supply exact original PR handoff for reconciliation.")
            result=read_pr(root,packet,state.get("pr"))
    except (ConfigError,OSError,ValueError,KeyError,TypeError):
        return state
    # No guessed release or retry. The operator can use the known receipt to close its attempt.
    return update(root,state,**result,deskRelease="unknown") if result else state


def _binding(root):
    from lts_research.memory import shared
    from lts_research.store import Store
    with Store(project.settings(root),readonly=True) as db:
        run=db.bind({})
        profile=db.get("profile",run["profileId"])["settings"]
        team=db.get("team",run["teamId"])["settings"]
    check(run["permissions"]["storage"]=="vault","Private delivery journal required.")
    # Settings content, not installation-generated profile/team IDs or paths.
    return fingerprint(dict(profile=profile,team=team,researchMode=run["researchMode"],
                            searchStrategy=run["searchStrategy"],archive=shared.config(root)))


def export(root):
    """Explicit private recovery material: routes and public identities, no secrets."""
    return dict(version=1, binding=_binding(root), routes=status(root))


def _restored_state(row):
    fields(row,("owner","path","sha256","target","id","packetDigest","revision","claimSha256",
                "stage","attempts","submitted"),
           ("retryAt","reason","lastFailure","githubFailure","githubHttpStatus","branch","head","pr","submission","manifestSha256",
            "gitBlob","sigDigest","seq","entryHash","receivedAt","receiptState","receipt","official","credit","deskRelease",
            "siteNonce","signedAt","siteAttempts","siteNonreceiptReason","siteHttpStatus"))
    from lts_research.lts.api_delivery_gate import target_paths
    target_paths(row["target"],row["path"])
    check(row["path"].startswith(("proofs/","reductions/")) and
          re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}",row["owner"]) and
          row["id"]==fingerprint({k:row[k] for k in ("owner","path","sha256","target")})
          and all(isinstance(row[k],str) and re.fullmatch("[a-f0-9]{64}",row[k])
                  for k in ("sha256","packetDigest","claimSha256"))
          and re.fullmatch("[a-f0-9]{40}",row["revision"])
          and row["stage"] in HOLD_STAGES|{"ready","github-wait","github-preparation-required","site-ready",
                                          "github-received","site-received","site-wait"}
          and type(row["attempts"]) is int and 0<=row["attempts"]<=2
          and (row["submitted"] is None or type(row["submitted"]) is bool),
          "Invalid routed journal recovery record.")
    for k in ("manifestSha256","sigDigest","entryHash"):
        check(k not in row or isinstance(row[k],str) and re.fullmatch("[a-f0-9]{64}",row[k]),"Invalid receipt hash.")
    for k in ("gitBlob","head"):
        check(k not in row or isinstance(row[k],str) and re.fullmatch("[a-f0-9]{40}",row[k]),"Invalid Git identity.")
    if "submission" in row:
        check(re.fullmatch("[a-f0-9]{24}",row["submission"])
              and isinstance(row.get("siteNonce"),str) and re.fullmatch("[a-f0-9]{32}",row["siteNonce"])
              and row["submission"]==digest((row["owner"]+" "+row["siteNonce"]).encode())[:24]
              and type(row.get("signedAt")) is int and row["signedAt"]>0
              and type(row.get("siteAttempts")) is int and 1<=row["siteAttempts"]<=2,
              "Invalid exact site submission identity.")
    check("siteNonreceiptReason" not in row or row["siteNonreceiptReason"] in
          ("main_index_unavailable","busy","blob_store_unavailable","store_size_unknown"),"Invalid official nonreceipt reason.")
    check("siteHttpStatus" not in row or type(row["siteHttpStatus"]) is int and 100<=row["siteHttpStatus"]<=599,
          "Invalid safe site HTTP status.")
    if row["stage"]=="site-wait":
        check(row.get("siteAttempts")==1 and row.get("siteNonreceiptReason") and row["submitted"] is False,
              "A site retry requires an explicit verified nonreceipt.")
    check("branch" not in row or re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.\-/]{0,149}",row["branch"]),"Invalid branch.")
    for k in ("pr","seq"):
        check(k not in row or type(row[k]) is int and row[k]>0,"Invalid receipt number.")
    check("retryAt" not in row or type(row["retryAt"]) in (int,float) and row["retryAt"]>0,
          "Invalid retry date.")
    check("githubHttpStatus" not in row or type(row["githubHttpStatus"]) is int and 100<=row["githubHttpStatus"]<=599,
          "Invalid safe HTTP status.")
    reasons={"github-rate-limit","github-retry-after","github-preflight-not-clear","github-write-refused","current-target-or-lease-not-clear",
             "current-site-evidence-or-signer-not-clear","public-authority-revoked","rate-limit","main-index-unavailable","official-refusal",
             "main_index_unavailable","busy","blob_store_unavailable","store_size_unknown","not-live","already_on_main","already_received","identical_to_an_earlier_receipt","identical_to_a_queued_receipt",
             "official-rejection"}
    check(all(k not in row or row[k] in reasons for k in ("reason","lastFailure")),"Unknown routed journal reason.")
    check("githubFailure" not in row or row["githubFailure"] in ("cli-unavailable","local-read-transport-unavailable","local-http-capture-unavailable","two-technical-read-failures"),
          "Unknown GitHub route reason.")
    check("deskRelease" not in row or row["deskRelease"] in ("unknown","confirmed"),"Unknown cleanup state.")
    check(row.get("official") is None and row.get("credit") is None,"Receipt is not an official proof verdict.")
    check("receivedAt" not in row or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z",row["receivedAt"]),
          "Invalid receipt timestamp.")
    check("receiptState" not in row or row["receiptState"] in ("queued","accepted","rejected","quarantined","unknown"),
          "Invalid official receipt state.")
    if row["stage"]=="github-received":
        check(row["submitted"] is True and row.get("receipt")==f"https://github.com/{UPSTREAM}/pull/{row.get('pr')}"
              and "pr" in row and "head" in row and "branch" in row,"Incomplete GitHub receipt.")
    elif row["stage"]=="site-received":
        check(row["submitted"] is True and row.get("receipt")=="https://lefttosolve.com/r/"+str(row.get("seq"))
              and all(k in row for k in ("submission","seq","entryHash","sigDigest","manifestSha256","receivedAt")),
              "Incomplete live site receipt.")
    else:
        check(row["submitted"] is not True and "receipt" not in row,"Unconfirmed record cannot assert a receipt.")
    if row["stage"]=="site-unknown":
        check(all(k in row for k in ("submission","manifestSha256","gitBlob","sigDigest")) and row["submitted"] is None,
              "Unknown site write lacks exact recovery identity.")
    if row["stage"]=="github-unknown":
        check(all(k in row for k in ("branch","head")) and row["submitted"] is None,"Unknown GitHub write lacks exact identity.")
    return row


def restore(root, packet, expected):
    """Restore only the exact owner-authorized recovery export; no new dispatch."""
    from lts_research.research.campaign import require_owner
    require_owner(root)
    onboarding.require_closed(root)
    if isinstance(packet,dict) and "export" in packet:
        fields(packet,("export","sha256"))
        check(packet["sha256"]==expected,"Recovery export digest differs.")
        packet=packet["export"]
    check(digest(canonical(packet))==expected,"Recovery export digest differs.")
    fields(packet,("version","binding","routes"))
    check(packet["version"]==1 and packet["binding"]==_binding(root)
          and isinstance(packet["routes"],list) and len(packet["routes"])<=1000,
          "Recovery export belongs to another project configuration.")
    rows=[_restored_state(row) for row in packet["routes"]]
    check(len({row["path"] for row in rows})==len(rows),"Duplicate routed path.")
    with closing(sqlite3.connect(dbpath(root))) as db, db:
        db.execute("BEGIN IMMEDIATE")
        _table(db)
        for row in rows:
            prior=db.execute("SELECT data FROM routed WHERE path=?", (row["path"],)).fetchone()
            dispatch=db.execute("SELECT job FROM dispatch WHERE path=?", (row["path"],)).fetchone()
            check(prior is None or parse(prior[0])==row,"Existing routed journal differs; no overwrite.")
            check(dispatch is None or dispatch[0]=="route:"+row["id"],"Different prior dispatch; no overwrite.")
            db.execute("INSERT OR IGNORE INTO dispatch VALUES(?,?)",(row["path"],"route:"+row["id"]))
            db.execute("INSERT OR IGNORE INTO routed VALUES(?,?,?)",(row["path"],row["id"],canonical(row)))
    return dict(restored=len(rows),submitted=False)
