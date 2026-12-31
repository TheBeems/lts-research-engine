"""Opt-in local request observation and same-user, same-machine admission.

Only fixed operation labels and numeric response metadata leave a transport.
No endpoint, payload, account, credential, route selection or proof authority.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from contextvars import ContextVar, copy_context
from copy import copy
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import logging
import os
from pathlib import Path
import re
import sqlite3
import subprocess
from time import monotonic, sleep, time
from urllib.error import HTTPError
from uuid import uuid4

from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import canonical

POLICY = ".lts/network-v1.json"
MODES = ("off", "observe", "coordinate")
PROVIDERS = ("github", "desk", "wiki", "stackexchange")
OPERATIONS = ("read", "write", "claim", "beat", "release", "attempt", "fetch", "cache")
PURPOSES = ("research", "delivery", "background", "inspection")
ID = re.compile(r"[0-9a-f]{24}|[0-9a-f]{32}")
ACTIVE = ContextVar("lts_network_scope", default=None)
RETRY = ContextVar("lts_network_retry", default=False)
GUARDS = ContextVar("lts_network_guards", default=())
FIRST, REPEAT, SPACING = 300, 900, 3.1
WAIT = 20


class Deferred(ConfigError):
    """No provider request was made; existing workflow must reconcile or wait."""

    def __init__(self, provider, until=None):
        super().__init__(f"{provider} request deferred by local admission; no request sent."
                         + (f" Retry no earlier than {datetime.fromtimestamp(until, timezone.utc):%Y-%m-%d %H:%M:%S UTC}."
                            if until is not None else " Retry later; preserve any lease/dispatch state."))
        self.until = until


def uid():
    return uuid4().hex


def opaque_round(value):
    check(isinstance(value,str) and ID.fullmatch(value),"Invalid actual local round ID.")
    return sha256(("lts-network-round:"+value).encode()).hexdigest()[:32]


def integer(value):
    value = str(value).strip()
    return int(value) if re.fullmatch(r"[0-9]{1,10}", value) else None


def rate_metadata(headers, now):
    try:
        values = {str(k).lower(): v for k, v in (headers or {}).items()}
    except (TypeError,AttributeError,ValueError):
        values = {}
    remaining = integer(values.get("x-ratelimit-remaining"))
    reset = integer(values.get("x-ratelimit-reset"))
    retry = values.get("retry-after")
    delay = integer(retry)
    until = now+delay if delay is not None else None
    if until is None and isinstance(retry, str) and len(retry) <= 128:
        try:
            stamp = parsedate_to_datetime(retry)
            if stamp.tzinfo is not None:
                until = stamp.timestamp()
        except (TypeError, ValueError, OverflowError):
            pass
    # Persist only numeric, explicitly observed header fields. A reset is
    # applicable to cooldown only when the returned remaining count is zero.
    return remaining, reset, int(until) if until is not None and 0 <= until < 10**11 else None


def alive(pid):
    if os.name=="nt":
        # os.kill(pid, 0) is NOT a portable existence probe on Windows.
        # Synchronize-only process handle, never terminate or query contents.
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.OpenProcess.argtypes=(wintypes.DWORD,wintypes.BOOL,wintypes.DWORD)
        k.OpenProcess.restype=wintypes.HANDLE
        k.WaitForSingleObject.argtypes=(wintypes.HANDLE,wintypes.DWORD)
        k.WaitForSingleObject.restype=wintypes.DWORD
        k.CloseHandle.argtypes=(wintypes.HANDLE,)
        handle=k.OpenProcess(0x00100000,False,pid)
        if not handle:
            return ctypes.get_last_error()!=87  # INVALID_PARAMETER: no such PID
        try:
            return k.WaitForSingleObject(handle,0)!=0
        finally:
            k.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except (OSError, ValueError):
        return True  # permission/platform uncertainty must not allow overlap


def default_path():
    from lts_research.store import config_home
    from lts_research.project import project_root
    from lts_research.private_path import outside_git
    path = project_root(config_home().absolute()/"network-coordinator-v1")
    check(outside_git(path), "Choose a private machine configuration location outside Git.")
    return path/"requests.sqlite"


class Coordinator:
    def __init__(self, path, *, clock=time, elapsed=monotonic, pause=sleep, running=alive):
        self._path, self.clock, self.elapsed, self.pause, self.running = path, clock, elapsed, pause, running

    @property
    def path(self):
        return self._path if self._path is not None else default_path()

    @contextmanager
    def open(self):
        from lts_research.project import project_root
        from lts_research.private_path import outside_git
        path = project_root(self.path.absolute())
        check(path == self.path.absolute() and outside_git(path.parent), "Invalid private network coordinator location.")
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        check(path.parent.is_dir() and not path.is_symlink()
              and (os.name == "nt" or (path.parent.stat().st_mode & 0o077) == 0),
              "Network coordinator requires a private local directory.")
        if not path.exists():
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
            except FileExistsError:
                pass
        check(path.is_file() and not path.is_symlink()
              and (os.name == "nt" or (path.stat().st_mode & 0o077) == 0),
              "Network coordinator requires a private SQLite file.")
        with closing(sqlite3.connect(path, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            db.executescript("""
                CREATE TABLE IF NOT EXISTS provider(name TEXT PRIMARY KEY, next REAL NOT NULL DEFAULT 0,
                  cooldown REAL NOT NULL DEFAULT 0, strikes INTEGER NOT NULL DEFAULT 0,
                  incident REAL NOT NULL DEFAULT 0, incidentOp TEXT, active TEXT, activeOp TEXT, pid INTEGER, deadline REAL);
                CREATE TABLE IF NOT EXISTS waiting(token TEXT PRIMARY KEY, provider TEXT NOT NULL,
                  priority INTEGER NOT NULL, queued REAL NOT NULL, expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS metric(project TEXT NOT NULL, scope TEXT NOT NULL,
                  purpose TEXT NOT NULL, scopeKind TEXT NOT NULL, provider TEXT NOT NULL,
                  operation TEXT NOT NULL, outcome TEXT NOT NULL, day INTEGER NOT NULL,
                  count INTEGER NOT NULL, durationMs INTEGER NOT NULL, retries INTEGER NOT NULL,
                  remaining INTEGER, reset INTEGER, retryAfter INTEGER,lastSeen REAL NOT NULL,
                  PRIMARY KEY(project,scope,purpose,scopeKind,provider,operation,outcome,day));
            """)
            yield db

    def acquire(self, provider, priority, timeout, *, operation="read"):
        check(provider in PROVIDERS and operation in OPERATIONS and operation!="cache" and priority in (0,1,2),"Invalid local network admission.")
        token = uid()
        # The full provider interval, waiting queue and active fence are local
        # to this provider; no transaction is held across sleep or transport.
        now = self.clock()
        until = now + WAIT
        end = self.elapsed()+WAIT
        with self.open() as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO provider(name) VALUES (?)", (provider,))
            db.execute("INSERT INTO waiting VALUES (?,?,?,?,?)", (token, provider, priority, now, until+5))
        admitted = False
        try:
            while True:
                with self.open() as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    now = self.clock()
                    db.execute("DELETE FROM waiting WHERE expires < ?", (now,))
                    row = db.execute("SELECT * FROM provider WHERE name=?", (provider,)).fetchone()
                    if row["active"] and now >= row["deadline"] and not self.running(row["pid"]):
                        # Crash during a request leaves the outcome UNKNOWN.
                        # No auto-replay; wait a fresh cooldown before probing.
                        cool = max(row["cooldown"], now+FIRST)
                        db.execute("UPDATE provider SET active=NULL,activeOp=NULL,pid=NULL,deadline=NULL,cooldown=?,incident=?,incidentOp=coalesce(incidentOp,activeOp),strikes=max(strikes,1) WHERE name=?",
                                   (cool, now, provider))
                        row = db.execute("SELECT * FROM provider WHERE name=?", (provider,)).fetchone()
                    if row["cooldown"] > now:
                        db.commit()  # preserve a stale crash fence before deferring
                        raise Deferred(provider, row["cooldown"])
                    # After an elapsed hold, ordinary authorized prerequisite
                    # reads and cleanup remain possible; they cannot clear a
                    # claim incident. Exactly one transport may run at a time.
                    # Blocking pre-claim reads would make real recovery impossible.
                    # An older background waiter eventually shares delivery
                    # priority; beat/release keep highest urgency.
                    first = db.execute("""SELECT token FROM waiting WHERE provider=?
                        ORDER BY CASE WHEN priority=2 AND queued<=? THEN 1 ELSE priority END,queued,token LIMIT 1""",
                        (provider, now-10)).fetchone()
                    if (not row["active"] and row["next"] <= now and first and first[0] == token):
                        db.execute("UPDATE provider SET active=?,activeOp=?,pid=?,deadline=?,next=? WHERE name=?",
                                   (token,operation,os.getpid(),now+timeout+30,now+(SPACING if provider=="desk" else 0),provider))
                        db.execute("DELETE FROM waiting WHERE token=?", (token,))
                        admitted = True
                        return token
                if self.elapsed() >= end:
                    raise Deferred(provider)
                self.pause(min(.25, max(0, end-self.elapsed())))
        finally:
            if not admitted:
                with self.open() as db, db:
                    db.execute("DELETE FROM waiting WHERE token=?", (token,))

    def cancel(self, provider, token):
        """No dispatch occurred: release the reservation without inferring an incident."""
        if token is None:
            return
        with self.open() as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE provider SET active=NULL,activeOp=NULL,pid=NULL,deadline=NULL WHERE name=? AND active=?",
                       (provider,token))

    def finish(self, provider, token, sample):
        if token is None:
            return
        with self.open() as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM provider WHERE name=?", (provider,)).fetchone()
            if row is None or row["active"] != token:
                return  # no stale ownership may clear another admission
            now = self.clock()
            cooldown,strikes,incident,incident_op = row["cooldown"],row["strikes"],row["incident"],row["incidentOp"]
            operation=row["activeOp"]
            limited = sample.rate or sample.status in (429,503)
            # A successful unrelated cleanup is useful, but it does not settle
            # a claim incident. For a claim probe require actual named lease
            # confirmation, not merely a transport-level HTTP 200.
            relevant = (provider!="desk" or incident_op not in ("claim","beat","release")
                        or operation=="claim" or operation==incident_op)
            recovered = (sample.complete and sample.process is not False and sample.status is not None
                         and 200 <= sample.status < 300 and (operation!="claim" or sample.claim_accepted))
            if limited or (cooldown and relevant and not recovered):
                strikes = (strikes if now-incident<3600 else 0)+1
                remaining, reset, retry = sample.headers
                delay = 900*2**min(strikes-1,2) if provider=="github" else FIRST if strikes==1 else REPEAT
                cooldown = max(cooldown, now+delay, retry or 0,reset if remaining==0 and reset else 0)
                incident = now
                # An unrelated cleanup failure cannot erase a claim incident.
                incident_op = "claim" if provider=="desk" and incident_op=="claim" else operation
            elif cooldown and relevant and recovered:
                cooldown = 0  # retain recent strikes for renewed incidents
                incident_op = None
            db.execute("UPDATE provider SET active=NULL,activeOp=NULL,pid=NULL,deadline=NULL,cooldown=?,strikes=?,incident=?,incidentOp=? WHERE name=?",
                       (cooldown,strikes,incident,incident_op,provider))

    def record(self, scope, provider, operation, outcome, duration, retry=False, headers=(None,None,None)):
        day = int(self.clock()//86400)
        with self.open() as db, db:
            db.execute("""INSERT INTO metric VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(project,scope,purpose,scopeKind,provider,operation,outcome,day) DO UPDATE SET
                count=count+1,durationMs=durationMs+excluded.durationMs,retries=retries+excluded.retries,
                remaining=coalesce(excluded.remaining,remaining),reset=coalesce(excluded.reset,reset),
                retryAfter=coalesce(excluded.retryAfter,retryAfter),lastSeen=excluded.lastSeen""",
                (scope.project,scope.id,scope.purpose,scope.kind,provider,operation,outcome,day,
                 1,max(0,int(duration*1000)),int(retry),*headers,self.clock()))
            db.execute("DELETE FROM metric WHERE day<?", (day-30,))

    def summary(self, project_id, scope_id=None):
        if not self.path.exists():
            return dict(scopes=[],totals=[],providers=[],observedAttempts=0,actualCacheHits=0,admissionDeferrals=0)
        # An explicit status read never initializes or modifies the coordinator.
        from lts_research.project import project_root
        path = project_root(self.path.absolute())
        from lts_research.private_path import outside_git
        check(path.is_file() and outside_git(path.parent)
              and (os.name=="nt" or (path.stat().st_mode & 0o077)==0 and (path.parent.stat().st_mode & 0o077)==0),
              "Invalid private local coordinator file.")
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            chosen = [scope_id] if scope_id else [r[0] for r in db.execute(
                "SELECT scope FROM metric WHERE project=? GROUP BY scope ORDER BY max(lastSeen) DESC LIMIT 20", (project_id,))]
            scopes = [dict(r) for key in chosen for r in db.execute(
                "SELECT scope,purpose,scopeKind,provider,operation,outcome,day,count,durationMs,retries,remaining,reset,retryAfter FROM metric WHERE project=? AND scope=? ORDER BY day,provider,operation,outcome", (project_id,key))]
            totals = [dict(r) for r in db.execute("SELECT purpose,provider,operation,outcome,sum(count) AS count,sum(durationMs) AS durationMs,sum(retries) AS retries FROM metric WHERE project=? GROUP BY purpose,provider,operation,outcome ORDER BY purpose,provider,operation,outcome", (project_id,))]
            providers = [dict(r) for r in db.execute("SELECT name,next,cooldown,strikes,incidentOp,active IS NOT NULL AS busy FROM provider ORDER BY name")]
        return dict(scopes=scopes,totals=totals,providers=providers,
                    observedAttempts=sum(r["count"] for r in totals if r["outcome"] not in ("deferred","cache-hit")),
                    actualCacheHits=sum(r["count"] for r in totals if r["outcome"]=="cache-hit"),
                    admissionDeferrals=sum(r["count"] for r in totals if r["outcome"]=="deferred"))


class Scope:
    def __init__(self, project, mode, purpose, coordinator, round_id=None, authorize=lambda:None):
        check(ID.fullmatch(project) and mode in MODES and purpose in PURPOSES
              and (round_id is None or ID.fullmatch(round_id)), "Invalid local network scope.")
        self.project,self.mode,self.purpose,self.coordinator = project,mode,purpose,coordinator
        self.id,self.kind = (opaque_round(round_id),"round") if round_id else (uid(),"command")
        self.authorize = authorize


def policy(root):
    from lts_research.project import local
    p = local(root,POLICY)
    if not p.exists():
        return None
    check(p.is_file() and p.stat().st_size <= 4096, "Invalid local network policy.")
    row = parse(p.read_bytes())
    fields(row,("mode","project"))
    check(row["mode"] in MODES and isinstance(row["project"],str) and ID.fullmatch(row["project"]), "Invalid local network policy.")
    return row


@contextmanager
def project_scope(root, purpose="research", round_id=None, *, coordinator=None):
    """Bind only context, never grant remote or write authority.

    Manual callers must use their existing reviewed workflow and its own
    operation-specific authorization checks before invoking any transport.
    """
    from lts_research.project import project_root, settings
    from lts_research.store import Store
    p = project_root(root) if root is not None else None
    row = policy(p) if p is not None else None
    scope = None
    if row and row["mode"] != "off":
        with Store(settings(p), readonly=True) as db:
            run=db.bind({})
        if run["permissions"]["network"] is True:
            pinned=run["digest"]
            def authorize():
                with Store(settings(p), readonly=True) as db:
                    current=db.bind({})
                    check(current["permissions"]["network"] is True and current["digest"]==pinned,
                          "Public network access or saved settings changed during local admission.")
            scope = Scope(row["project"],row["mode"],purpose,coordinator or Coordinator(None),round_id,authorize)
    token = ACTIVE.set(scope)
    try:
        yield scope
    finally:
        ACTIVE.reset(token)


@contextmanager
def as_purpose(purpose):
    """Relabel an already-authorized scope for an actual operation boundary.

    Keep the existing project, round/command ID, mode, coordinator and pinned
    local authority. No scope is created when the integration is disabled.
    Separate copies avoid changing a concurrent worker's inherited scope.
    """
    check(purpose in PURPOSES, "Unknown network purpose.")
    current=ACTIVE.get()
    if current is None or current.purpose==purpose:
        yield current
        return
    revised=copy(current)
    revised.purpose=purpose
    token=ACTIVE.set(revised)
    try:
        yield revised
    finally:
        ACTIVE.reset(token)


@contextmanager
def retrying(value):
    token=RETRY.set(bool(value))
    try:
        yield
    finally:
        RETRY.reset(token)


@contextmanager
def guarded(callback):
    """Recheck original local authorization/freshness after any admission wait."""
    token=GUARDS.set((*GUARDS.get(),callback))
    try:
        yield
    finally:
        GUARDS.reset(token)


class Pool(ThreadPoolExecutor):
    """Retain explicit project context across existing worker submissions."""
    def submit(self, fn, /, *args, **kwargs):
        return super().submit(copy_context().run,fn,*args,**kwargs)


class Sample:
    def __init__(self, clock=time):
        self.clock,self.headers,self.status,self.rate,self.complete = clock,(None,None,None),None,False,False
        self.process = None
        self.claim_accepted = False
        self.capture_complete = True

    def response(self, status, headers=None):
        if type(status) is int and 100 <= status <= 599:
            self.status = status
        self.headers = rate_metadata(headers, self.clock())
        self.rate = self.rate or (self.status == 403 and (self.headers[0]==0 or self.headers[2] is not None))

    def http(self,response):
        headers=getattr(response,"headers",None)
        if headers is None and hasattr(response,"getheaders"):
            try:
                headers=dict(response.getheaders())
            except (TypeError,ValueError):
                headers=None
        self.response(getattr(response,"status",None),headers)

    def result(self, result):
        self.process = result.returncode == 0
        message = getattr(result,"stderr",None) or b""
        if not isinstance(message,bytes):
            message=b""
        # Only classify known failure patterns; never retain diagnostics.
        match = re.search(rb"\bHTTP[ /:]+(429|503)\b|\(HTTP (429|503)\)|returned error: (429|503)\b|\b(429) Too Many Requests\b|\b(503) Service Unavailable\b",message,re.I)
        if match and self.status is None:
            self.status = int(next(x for x in match.groups() if x))
        self.rate = self.rate or bool(re.search(rb"\b(?:secondary |API )?rate limit (?:exceeded|reached)\b",message,re.I))

    def accepted_claim(self):
        self.claim_accepted=True

    def outcome(self):
        if self.status is not None:
            return f"http-{self.status}" + ("-incomplete" if not self.complete and self.status<400 else "")
        if self.rate:
            return "rate-limited-unknown-status"
        if self.process is not None:
            return "process-ok-unknown-http" if self.process else "process-error-unknown-http"
        return "transport-error-unknown-http" if not self.complete else "unknown-http"


class NoSample:
    def accepted_claim(self):
        pass
    def response(self,*args,**kwargs):
        pass
    def http(self,*args,**kwargs):
        pass
    def result(self,*args,**kwargs):
        pass


@contextmanager
def attempt(provider, operation, timeout=30):
    scope = ACTIVE.get()
    if scope is None:
        yield NoSample()
        return
    check(provider in PROVIDERS and operation in OPERATIONS and operation!="cache", "Unknown network operation.")
    scope.authorize()
    c=scope.coordinator
    priority=0 if operation in ("beat","release") else 1 if scope.purpose=="delivery" or operation in ("claim","write","attempt") else 2
    lease=None
    try:
        if scope.mode=="coordinate":
            lease=c.acquire(provider,priority,timeout,operation=operation)
    except Deferred:
        observed(scope,provider,operation,"deferred",0)
        raise
    sample=Sample(c.clock)
    try:
        scope.authorize()
        for guard in GUARDS.get():
            guard()
    except BaseException:
        # No transport was invoked. Do not count a request or advance an
        # incident merely because local authorization changed while waiting.
        try:
            c.cancel(provider,lease)
        except (OSError,sqlite3.Error,ConfigError):
            logging.getLogger(__name__).warning("Local admission cancellation unavailable; preserve pending state. No request sent.")
        raise
    started=c.elapsed()
    try:
        yield sample
        sample.complete=sample.capture_complete
    except HTTPError as exc:
        sample.response(exc.code,exc.headers)
        raise
    finally:
        # Complete the admission even when transport or parsing throws. A
        # journal/telemetry failure after write must surface as unconfirmed.
        try:
            c.finish(provider,lease,sample)
        except (OSError,sqlite3.Error,ConfigError):
            # Preserve an existing STOP/refusal. A completed write with an
            # uncertain admission fence must be reconciled, never retried.
            if sample.complete:
                raise ConfigError("Local admission closeout unavailable; reconcile the provider result before retrying.") from None
            logging.getLogger(__name__).warning("Local admission closeout unavailable; preserve pending provider state.")
        finally:
            observed(scope,provider,operation,sample.outcome(),c.elapsed()-started,RETRY.get(),sample.headers)


def observed(scope, *args):
    try:
        scope.coordinator.record(scope,*args)
    except (OSError,sqlite3.Error,ConfigError,ValueError):
        # Passive evidence must not replace the original verified result or
        # retry an actual write. State explicitly that a sample was not saved.
        logging.getLogger(__name__).warning("Local network telemetry unavailable; a sample was not saved.")


def cache_hit(provider):
    scope=ACTIVE.get()
    if scope is not None:
        check(provider in PROVIDERS,"Unknown cache provider.")
        scope.authorize()
        observed(scope,provider,"cache","cache-hit",0)


def split_include(raw):
    if not raw or not raw.startswith(b"HTTP/"):
        return raw,None,{}
    split=re.search(br"\r?\n\r?\n",raw[:65536])
    check(split,"Invalid GitHub response headers.")
    first,*lines=raw[:split.start()].decode("iso-8859-1").splitlines()
    status=re.match(r"HTTP/\S+ (\d{3})\b",first)
    check(status,"Invalid GitHub response status.")
    return raw[split.end():],int(status[1]),dict((k.lower(),v.strip()) for line in lines if ":" in line for k,v in [line.split(":",1)])


def provider_hold(provider):
    """Honor a longer active local coordination hold without a provider probe."""
    scope=ACTIVE.get()
    if scope is None or scope.mode!="coordinate":
        return 0
    scope.authorize()
    check(provider in PROVIDERS,"Unknown network provider.")
    return next((r["cooldown"] for r in scope.coordinator.summary(scope.project)["providers"]
                 if r["name"]==provider),0)


def capture_include(raw,sample,preserve):
    """Measure only observed metadata; an exact-envelope caller owns validation."""
    try:
        body,status,headers=split_include(raw)
    except ConfigError:
        if not preserve:
            raise
        # A malformed envelope may still expose a definite first-line status.
        # Retain its original bytes for the caller's typed response parser.
        match=re.match(br"HTTP/\S+ ([1-5][0-9]{2})\b",raw[:256] or b"")
        body,status,headers=raw,int(match[1]) if match else None,{}
        sample.capture_complete=False
    else:
        if preserve and raw and raw.startswith(b"HTTP/"):
            split=re.search(br"\r?\n\r?\n",raw[:65536])
            if split and any(b":" not in line for line in raw[:split.start()].splitlines()[1:]):
                sample.capture_complete=False
    sample.response(status,headers)
    return body


def github_cli(command, *, invoke=subprocess.run, operation="read", preserve_include=False, **kwargs):
    """Observe actual gh responses without changing existing response bodies."""
    if ACTIVE.get() is None:
        return invoke(command,**kwargs)
    original_include="--include" in command
    check(not preserve_include or original_include,"Only an explicit raw-envelope caller can preserve malformed capture.")
    command=list(command)
    if not original_include:
        command.insert(2,"--include")
    with attempt("github",operation,kwargs.get("timeout",30)) as sample:
        try:
            result=invoke(command,**kwargs)
        except subprocess.CalledProcessError as exc:
            body=capture_include(exc.stdout,sample,preserve_include)
            sample.result(exc)
            if not original_include:
                exc.stdout=body
            raise
        body=capture_include(result.stdout,sample,preserve_include)
        sample.result(result)
        if not original_include:
            result.stdout=body
        return result


def commands(groups):
    p=groups.add_parser("network",help="opt-in local network observation and coordination").add_subparsers(dest="action",required=True)
    p.add_parser("configure").add_argument("mode",choices=MODES)
    status=p.add_parser("status",help="read compact local transport aggregates; not an official verdict")
    selection=status.add_mutually_exclusive_group()
    selection.add_argument("--scope",help="exact opaque metric scope ID")
    selection.add_argument("--round",help="actual local round ID (hashed before lookup)")


def execute(args):
    from lts_research.project import project_root, settings, local
    from lts_research.onboarding import require_closed
    from lts_research.store import Store
    check(args.project,"Select an existing private project.")
    root=project_root(args.project)
    config=settings(root)
    prior=policy(root)
    if args.action=="configure":
        require_closed(root)
        with Store(config,readonly=True) as db:
            allowed=db.bind({})["permissions"]["network"] is True
        check(args.mode=="off" or allowed,"Network is disabled by the saved profile.")
        row=dict(mode=args.mode,project=prior["project"] if prior else uid())
        p=local(root,POLICY)
        tmp=local(root,".lts/network-v1-"+uid()+".tmp")
        try:
            with tmp.open("xb") as f:
                f.write(canonical(row)+b"\n")
            tmp.chmod(0o600)
            os.replace(tmp,p)
        finally:
            tmp.unlink(missing_ok=True)
        return dict(mode=row["mode"],configured=True,authorityChanged=False)
    if prior is None or prior["mode"]=="off":
        return dict(mode="off",enabled=False,scopes=[],totals=[],providers=[])
    check(args.scope is None or ID.fullmatch(args.scope),"Invalid metric scope ID.")
    return dict(mode=prior["mode"],enabled=True,**Coordinator(default_path()).summary(prior["project"],opaque_round(args.round) if args.round else args.scope))
