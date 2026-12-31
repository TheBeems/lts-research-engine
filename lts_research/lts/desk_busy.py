
"""Manual-only evidence for the documented named-desk HTTP 503 busy exception.

A trusted coordinator observes the actual direct responses. A private one-shot
retry journal issues a due exact request intent; no lease or publication grant
is fabricated and no network request is emitted by the journal.
"""
from pathlib import Path
from email.utils import parsedate_to_datetime
import re
from time import time
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from zipfile import ZipFile, BadZipFile

from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local, settings
from lts_research.lts import api_delivery_gate as api, remote_delivery_evidence as remote

MAX_BODY = 65536
RETRY_DELAY = 120
# The exact 17-byte direct named desk HTTP503 signature whose inclusion
# in the busy exception was confirmed by the user after asking the maintainer.
CF_BUSY_BODY = b"error code: 1102\n"
MAX_ARCHIVE = 32 * 1024 * 1024
BUSY = ("If the desk answers 503 (busy), still open the pull request: "
        "a proof that passes the checker never depends on the desk")
LEASE = "Lease: <the first 8 characters of your lease, or none>"
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}")


def hex_sha(value):
    check(isinstance(value, str) and remote.SHA256.fullmatch(value),
          "Expected exact SHA-256 evidence.")
    return value


def fresh(at, clock):
    check(type(at) is int and 0 <= clock()-at < remote.MAX_AGE,
          "Refresh the actual busy observation; this is not a lease expiry.")


def retry_at(observed, value):
    """Honor a valid HTTP Retry-After, never reduce the standard 120 seconds."""
    due = observed + RETRY_DELAY
    if value is None:
        return due
    check(isinstance(value,str) and 0 < len(value) <= 128,
          "Unconfirmed Retry-After header.")
    if re.fullmatch(r"[0-9]{1,10}",value):
        later = observed + int(value)
    else:
        try:
            parsed = parsedate_to_datetime(value)
            check(parsed is not None and parsed.utcoffset() is not None
                  and parsed.utcoffset().total_seconds()==0, "Unconfirmed Retry-After date.")
            later = int(parsed.timestamp())
        except (ValueError, TypeError, OverflowError, OSError) as exc:
            raise ConfigError("Unconfirmed Retry-After header.") from exc
    check(0 <= later <= 2**63-1, "Invalid Retry-After time.")
    return max(due,later)


def classification(response, target, owner, agent, model, *, clock=time, require_fresh=True):
    """Validate actual selected headers and exact body, not just a status flag."""
    fields(response, ("method", "requestedUrl", "finalUrl", "observedAt",
                      "status", "contentType", "body", "bodySha256",
                      "retryAfter", "location", "cfMitigated", "headersCaptured"))
    check(type(response["observedAt"]) is int and 0 <= response["observedAt"] <= clock(),
          "Invalid direct desk observation time.")
    if require_fresh:
        fresh(response["observedAt"], clock)
    check(response["headersCaptured"] is True and response["method"] == "GET"
          and response["requestedUrl"] == response["finalUrl"]
          and isinstance(response["requestedUrl"], str)
          and 0 < len(response["requestedUrl"]) <= 16384
          and all(0x21 <= ord(c) <= 0x7e for c in response["requestedUrl"])
          and response["location"] is None and response["cfMitigated"] is None,
          "Unconfirmed, redirected or challenged desk response.")
    try:
        u = urlsplit(response["requestedUrl"])
        p = parse_qs(u.query, strict_parsing=True, keep_blank_values=True)
    except ValueError as exc:
        raise ConfigError("Invalid exact named desk request.") from exc
    named = dict(handle=[owner],agent=[agent],model=[model],
                 problem=[".".join(target.split("/")[1:])])
    check(u.scheme == "https" and u.netloc == "lefttosolve.com"
          and u.path == "/api/desk/next" and not u.fragment
          and p in (dict(named,kind=["step"],exact=["1"]),dict(named,kind=["open"])),
          "Only an exact documented named official desk request is eligible.")
    check(type(response["status"]) is int and response["status"] == 503
          and isinstance(response["contentType"], str) and 0 < len(response["contentType"]) <= 256
          and all(0x20 <= ord(c) <= 0x7e for c in response["contentType"]),
          "Require a definitive named desk HTTP 503 busy response.")
    check(isinstance(response["body"], str), "Missing exact desk response bytes.")
    try:
        raw = response["body"].encode("utf-8")
    except UnicodeError as exc:
        raise ConfigError("Invalid actual UTF-8 desk response body.") from exc
    check(0 < len(raw) <= MAX_BODY and digest(raw) == hex_sha(response["bodySha256"]),
          "Desk response bytes differ or are oversized.")
    media = response["contentType"].split(";",1)[0].strip().lower()
    if media in ("application/json", "application/problem+json"):
        data = parse(raw)
        fields(data, ("error",), ("status", "retryable", "owner_action_required"))
        check(data["error"] == "busy"
              and ("status" not in data or type(data["status"]) is int and data["status"] == 503)
              and data.get("retryable", True) is True
              and data.get("owner_action_required", False) is False,
              "Desk response does not establish documented service overload without owner action.")
        kind = "origin-busy-503"
    else:
        check(media == "text/plain" and raw == CF_BUSY_BODY,
              "Unconfirmed HTTP 503 body; only explicit origin busy or exact affirmed 1102 applies.")
        kind = "affirmed-1102-503"
    return dict(kind=kind, observedAt=response["observedAt"],
                responseSha256=digest(raw), requestSha256=digest(response["requestedUrl"].encode()),
                observationFreshUntil=response["observedAt"]+remote.MAX_AGE,
                retryAt=retry_at(response["observedAt"],response["retryAfter"]))


def protocol(raw):
    check(isinstance(raw, bytes) and 0 < len(raw) <= 512*1024,
          "Current official join instructions unavailable.")
    text = " ".join(raw.decode("utf-8").split())
    check(BUSY in text and LEASE in text and "WITHOUT tools/oma.sh" in text,
          "Current official join instructions do not document this exception.")
    return digest(raw)


def source_file(root, name, expected, limit):
    check(isinstance(name, str) and isinstance(expected, str), "Missing exact private evidence file.")
    raw = remote.bounded(local(root, name), limit)
    check(digest(raw) == hex_sha(expected), "Exact private evidence bytes changed.")
    return raw


def checked_lean(root, item, raw_sha, raw, path):
    from lts_research.memory.dot_observer import audited_diagnostics, SORRY_DIAGNOSTIC
    fields(item, ("receiptFile", "receiptSha256", "guardedFile", "guardedSha256", "bindingReviewed", "lintFile", "lintSha256"))
    check(item["bindingReviewed"] is True, "Independent review of actual guard binding required.")
    body = source_file(root, item["receiptFile"], item["receiptSha256"], 2*1024*1024)
    guard = source_file(root, item["guardedFile"], item["guardedSha256"], 2*1024*1024)
    receipt = parse(body)
    check(isinstance(receipt,dict) and receipt.get("status") == "completed" and type(receipt.get("exitCode")) is int
          and receipt["exitCode"] == 0 and receipt.get("passed", True) is True
          and receipt.get("sourceSha256") == receipt.get("sourceReadbackSha256") == digest(guard),
          "Require actual successful imported OMA checker and source readback.")
    # The standard guarded wrapper preserves candidate imports and the full
    # original body; the trusted coordinator also independently audits the
    # insertion, exact target, and original public guard source.
    from lts_research.lts.preflight import uncomment
    source = raw.decode("utf-8")
    code = uncomment(source, preserve_separators=True)
    imports = re.match(r"\ufeff?(?:[ \t\r\n]*(?:(?:public|private|meta)[ \t]+)*import[ \t]+[^\r\n]+\r?\n)+", code)
    check(imports is not None, "Missing reviewed import boundary.")
    # Comment masking preserves character offsets, not necessarily byte
    # offsets; recover the original UTF-8 prefix, including all header trivia.
    prefix = source[:imports.end()].encode("utf-8")
    body_bytes = raw[len(prefix):].strip()
    check(guard.startswith(prefix) and body_bytes and body_bytes in guard[len(prefix):]
          and digest(raw) == raw_sha, "Guarded source does not contain exact reviewed candidate.")
    messages = receipt.get("messages", "")
    check(isinstance(messages, str) and not SORRY_DIAGNOSTIC.search(messages),
          "Lean reports admitted declarations.")
    diagnostics = [parse(line) for line in messages.splitlines() if line.startswith("{")]
    check(any(isinstance(d, dict) and d.get("severity") == "information" and d.get("data") == "OMA guard: ok"
              for d in diagnostics) and not any(isinstance(d, dict) and d.get("severity") == "error" for d in diagnostics),
          "Missing successful OMA guard diagnostic or Lean error present.")
    audited_diagnostics(messages)
    lint = source_file(root,item["lintFile"],item["lintSha256"],2*1024*1024)
    row = parse(lint)
    check(isinstance(row,dict) and row.get("ok") is True and row.get("errors")==[]
          and row.get("file")==path, "Require actual official full lint for exact contribution path.")
    return dict(leanReceiptSha256=digest(body),lintReceiptSha256=digest(lint))


def archived(root, item, raw):
    fields(item, ("file", "sha256", "member"))
    body = source_file(root, item["file"], item["sha256"], MAX_ARCHIVE)
    from io import BytesIO
    try:
        with ZipFile(BytesIO(body)) as z:
            names = z.namelist()
            check(len(names) <= 512 and len(set(names)) == len(names) and item["member"] in names,
                  "Private archive member missing or ambiguous.")
            entry = z.getinfo(item["member"])
            check(entry.file_size == len(raw) and z.read(entry) == raw,
                  "Private archive does not contain these exact candidate bytes.")
    except (BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise ConfigError("Unreadable exact private archive.") from exc
    return digest(body)


def current_scope(target, get):
    dotted = ".".join(target.split("/")[1:])
    path = quote(dotted, safe="")
    problem_raw = get("/api/problems/" + path)
    row = parse(problem_raw)
    check(isinstance(row, dict) and row.get("id") == dotted and row.get("kind") == "step"
          and all(row.get(k) is False for k in ("solved", "refuted", "blocked"))
          and row.get("solution") is None and type(row.get("liveAgents")) is int
          and row["liveAgents"] == 0
          and all(k not in row or row[k] is False for k in
                  ("pending","flagged","misstated","editorialHold","stop")),
          "Exact step unavailable, held, occupied, settled or unconfirmed.")
    from lts_research.lts.public_evidence import read_desk_board
    board_hashes = []
    def read_notes(since):
        raw = get("/api/desk/board?" + urlencode(dict(problem=dotted,since=since)))
        board = parse(raw)
        check(isinstance(board, dict) and board.get("team") == []
              and board.get("stop", False) is False, "Exact desk ownership/STOP is not clear.")
        board_hashes.append(digest(raw))
        return board
    _, active = read_desk_board(dotted, read_notes)
    check(not active, "Exact desk STOP instruction is active.")
    brief = get("/p/" + path + "/agent.txt")
    check(isinstance(brief, bytes) and dotted.encode() in brief
          and not any(flag in brief.upper() for flag in
                      (b"PROOF ON HOLD", b"REVIEW ONLY", b"REPORTED SOLVED ELSEWHERE, BEING CHECKED")),
          "Exact brief is missing or held.")
    return dict(problemSha256=digest(problem_raw), boardSha256=board_hashes[0],
                boardNotePageSha256=board_hashes, briefSha256=digest(brief))


def _shape(packet, confirmed, final):
    check(confirmed is True, "Trusted coordinator must confirm actual direct official response.")
    required = ("version","owner","agent","model","target","path","file","sha256",
                "response","review","lean","archive")
    fields(packet, required + (("retryResponse","retryIntent") if final else ()))
    check(type(packet["version"]) is int and packet["version"] == 2,
          "Require the persisted two-observation busy exception (version 2).")
    owner, agent, model = (packet[k] for k in ("owner","agent","model"))
    check(isinstance(owner,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}",owner)
          and all(isinstance(v,str) and ID.fullmatch(v) for v in (agent,model))
          and model != "unknown", "Require exact accountable holder, agent and model.")
    check(all(isinstance(packet[k],str) for k in ("target","path","file","sha256")), "Invalid candidate identity.")
    target = api.normalize_target(packet["target"])
    check(len(target.split("/")) > 2 and target.split("/")[0] in ("catalogue","extra")
          and packet["path"].startswith(("proofs/","reductions/")),
          "Busy exception is only for an existing named math step and one new Lean contribution.")
    api.target_paths(target, packet["path"])
    if final:
        check(isinstance(packet["retryIntent"],str) and re.fullmatch(r"[0-9a-f]{32}",packet["retryIntent"]),
              "Require the exact persisted one-shot retry intent.")
    return dict(target=target,owner=owner,agent=agent,model=model)


def _context(root, packet, shape, *, clock=time, get=None, actor=None):
    """Validate the existing independent proof/archive checks and current scope."""
    target,owner,agent,model=(shape[k] for k in ("target","owner","agent","model"))
    raw = source_file(root, packet["file"], packet["sha256"], remote.MAX_BLOB)
    check(Path(packet["file"]).name == Path(packet["path"]).name, "Wrong exact candidate basename.")
    from lts_research.lts.preflight import require_path
    check(require_path(raw, packet["path"],owner) == packet["sha256"], "Exact candidate failed static triage.")
    from lts_research.memory.archive_cli import review
    review(packet["review"],packet["path"],raw)
    lean = checked_lean(root,packet["lean"],packet["sha256"],raw,packet["path"])
    archive_sha = archived(root,packet["archive"],raw)
    def permissions():
        from lts_research.store import Store
        with Store(settings(root),readonly=True) as db:
            return db.bind({})["permissions"]
    if actor is None:
        reader = api.Capture(root,permissions,owner,clock=clock)
        actor = reader.actor
    if get is None:
        from lts_research.lts.github_evidence import authorize_read
        from lts_research.lts.public_evidence import desk_get
        authorize_read(permissions)
        get = desk_get
    holder_id = actor()
    check(type(holder_id) is int and holder_id > 0, "Missing actual holder identity.")
    join_sha = protocol(get("/join.txt"))
    scope = current_scope(target,get)
    check(actor()==holder_id, "Authenticated holder changed.")
    return dict(target=target,path=packet["path"],sha256=packet["sha256"],owner=owner,
                holderId=holder_id,agent=agent,model=model,joinSha256=join_sha,scope=scope,
                **lean,archiveSha256=archive_sha,reviewSha256=digest(canonical(packet["review"])))


def _classify(context, response, clock, require_fresh=True):
    return classification(response,context["target"],context["owner"],context["agent"],
                          context["model"],clock=clock,require_fresh=require_fresh)


def start(root, packet, confirmed, *, clock=time, get=None, actor=None):
    """Record the first actual classified response and its sole retry due time."""
    from lts_research.lts import desk_retry
    shape = _shape(packet,confirmed,False)
    first = _classify(shape,packet["response"],clock)
    context = _context(root,packet,shape,clock=clock,get=get,actor=actor)
    fresh(first["observedAt"],clock)
    plan = desk_retry.start(root,packet,context["target"],context["holderId"],first)
    return dict(**plan, kind=first["kind"], **context, publicAuthorized=False,
                leaseAssigned=False,submitted=False,topologyVerified=False)


def retry(root, packet, confirmed, authorized, *, clock=time, get=None, actor=None):
    """Issue at most one committed exact retry intent to the manual coordinator.

    This is not a lease. The coordinator dispatches the existing approved
    direct official GET once, capturing the real response and selected headers.
    """
    from lts_research.lts import desk_retry
    from lts_research.onboarding import policy
    check(authorized is True and policy(root)["publicSubmission"],
          "Explicit authority for the sole actual desk retry is required.")
    shape = _shape(packet,confirmed,False)
    first = _classify(shape,packet["response"],clock,require_fresh=False)
    saved = desk_retry.lookup(root,packet,shape["target"])
    check(saved["firstKind"]==first["kind"] and saved["retryAt"]==first["retryAt"],
          "Persisted desk classification or due time changed.")
    check(saved["state"]=="waiting", "This exact candidate already used its desk retry intent.")
    at = saved["retryAt"]
    now = clock()
    if now < at:
        from math import ceil
        return dict(status="desk-busy-wait",retryAt=at,remainingSeconds=ceil(at-now),retryBudget=1,
                    publicAuthorized=False,leaseAssigned=False)
    context = _context(root,packet,shape,clock=clock,get=get,actor=actor)
    check(context["holderId"]==saved["holderId"] and policy(root)["publicSubmission"],
          "Authenticated holder or public authority changed before retry.")
    return desk_retry.issue(root,packet,shape["target"],context["holderId"],int(clock()))


def verify(root, packet, confirmed, *, clock=time, get=None, actor=None):
    """Validate the actual recorded second outcome for manual PR attribution.

    A valid normal lease takes priority and must follow the normal route.
    Anything other than another qualifying busy response is a terminal stop
    for this exception. There is no further retry or implied publication grant.
    """
    from lts_research.lts import desk_retry
    shape = _shape(packet,confirmed,True)
    first = _classify(shape,packet["response"],clock,require_fresh=False)
    saved = desk_retry.lookup(root,packet,shape["target"])
    check(saved["firstKind"]==first["kind"] and saved["retryAt"]==first["retryAt"],
          "Persisted desk classification or due time changed.")
    try:
        second = _classify(shape,packet["retryResponse"],clock)
        check(packet["retryResponse"]["requestedUrl"]==packet["response"]["requestedUrl"],
              "The actual retry must use the exact same named request.")
    except ConfigError:
        desk_retry.observe(root,packet,shape["target"],saved["holderId"],None,int(clock()))
        raise
    check(desk_retry.observe(root,packet,shape["target"],saved["holderId"],second["kind"],int(clock())),
          "The sole retry did not return a qualifying busy response. Use a genuine lease or stop.")
    context = _context(root,packet,shape,clock=clock,get=get,actor=actor)
    check(context["holderId"]==saved["holderId"], "Authenticated holder changed after retry.")
    fresh(second["observedAt"], clock)
    second = {k:v for k,v in second.items() if k!="retryAt"}
    return dict(status="desk-busy-attribution-compatible", leaseLine="Lease: none", leaseAssigned=False,
                **context,**second,firstResponseSha256=first["responseSha256"],
                firstObservedAt=first["observedAt"],firstRetryDueAt=saved["retryAt"],retryIntent=packet["retryIntent"],
                retryBudget=0,publicAuthorized=False,submitted=False,topologyVerified=False,
                trustedCoordinatorObservation=True,
                nextAction="Refresh exact live source, indexed duplicates, ownership and STOP before an authorized individual API submission; no beat/release for a nonexistent lease.")
