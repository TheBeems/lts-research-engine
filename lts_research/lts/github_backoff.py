"""Shared project backoff for authenticated public GitHub evidence reads."""
from contextlib import closing
import errno
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import re
import sqlite3
import subprocess
from time import time
from urllib.parse import parse_qsl, urlsplit

from lts_research.config import ConfigError, check
from lts_research.lts.network import github_cli


class RateLimited(ConfigError):
    def __init__(self, until=0, status=None):
        detail=f" (HTTP {status})" if status is not None else ""
        super().__init__("GitHub rate-limited this request"+detail+". Evidence remains unconfirmed.")
        self.until, self.status = until, status


class GitHubLoginRequired(ConfigError):
    """The GitHub CLI itself, not a connector in the calling chat, needs login."""

    def __init__(self, status=None):
        self.status=status
        detail=f" (HTTP {status})" if status is not None else ""
        super().__init__(
            "GitHub CLI is not authenticated on this machine"+detail+". "
            "Connect it with gh auth login --hostname github.com, then rerun preparation. "
            "Evidence remains unconfirmed."
        )


class GitHubCliUnavailable(GitHubLoginRequired):
    """No installed/authenticated CLI; no HTTP access denial was observed."""


class GitHubTransient(ConfigError):
    """A technical read failure, before any publication write."""
    def __init__(self, retry_at=None, status=None):
        detail=f" (HTTP {status})" if status is not None else ""
        super().__init__("GitHub temporarily unavailable"+detail+". Evidence remains unconfirmed.")
        self.retry_at, self.status = retry_at, status


class GitHubLocalCaptureFailure(ConfigError):
    """A successful local read process did not produce its required HTTP envelope."""
    def __init__(self,status=None):
        self.status=int(status) if status else None
        super().__init__("Local GitHub HTTP evidence capture unavailable. Independent evidence remains required.")


def diagnostic_status(stderr):
    # Only known CLI status formats, not a guessed code in provider text.
    hits=re.findall(rb"(?:\(HTTP ([1-5][0-9]{2})\)|^gh: HTTP ([1-5][0-9]{2})\b|^.*returned error: ([1-5][0-9]{2})\b)",
                    stderr,re.M)
    values={v.decode("ascii") for hit in hits for v in hit if v}
    return next(iter(values)) if len(values)==1 else None


class GitHubReadUnavailable(ConfigError):
    """Safe status, never raw response headers, body or stderr."""
    def __init__(self,status=None):
        self.status=int(status) if status is not None else None
        detail=f" (HTTP {self.status})" if self.status is not None else " (no confirmed HTTP status)"
        super().__init__("Exact GitHub GET unavailable"+detail+". Evidence remains unconfirmed.")


def refusal(stderr, headers, now):
    message = stderr.decode("utf-8", errors="replace")
    if not (re.search(r"\bHTTP[ /:]+429\b|\(HTTP 429\)|\b429 Too Many Requests\b|returned error: 429", message, re.I)
            or headers.get(":status") == "429"
            or re.search(r"\b(?:secondary |API )?rate limit (?:exceeded|reached)\b", message, re.I)
            or (headers.get(":status") == "403" and
                (headers.get("x-ratelimit-remaining") == "0" or "retry-after" in headers))):
        return None
    until = [0]
    value = headers.get("retry-after", "").strip()
    if re.fullmatch(r"[0-9]{1,10}", value):
        until.append(now+int(value))
    elif value:
        try:
            parsed = parsedate_to_datetime(value)
            if parsed.tzinfo is not None:
                until.append(parsed.timestamp())
        except (TypeError, OverflowError, ValueError):
            pass
    reset = headers.get("x-ratelimit-reset", "").strip()
    if headers.get("x-ratelimit-remaining") == "0" and re.fullmatch(r"[0-9]{1,12}", reset):
        until.append(int(reset))
    status=headers.get(":status")
    return RateLimited(max(until),int(status) if status else None)


def first_compare_page(link, endpoint, repository_id):
    """A sole self-pointer to the first, already requested immutable compare.

    GitHub can attach rel=first to a one-commit compare without another page.
    Only a verified repository ID and the exact fixed compare GET qualify;
    never follow the URL or accept a next/last/prev, redirect or other query.
    """
    if type(repository_id) is not int or repository_id <= 0:
        return False
    requested = re.fullmatch(
        r"repos/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/(compare/[0-9a-f]{40}\.\.\.[0-9a-f]{40})"
        r"\?per_page=100&page=1", endpoint)
    pointer = re.fullmatch(r'<([^<>\s]+)>;\s*rel="first"', link)
    if requested is None or pointer is None:
        return False
    try:
        url = urlsplit(pointer[1])
        query = parse_qsl(url.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return False
    repo, comparison = requested.groups()
    return (url.scheme == "https" and url.netloc == "api.github.com" and not url.fragment
            and url.path in (f"/repos/{repo}/{comparison}", f"/repositories/{repository_id}/{comparison}")
            and sorted(query) == [("page","1"),("per_page","100")])


def gh(args, *, invoke=subprocess.run, evidence=False, absent=False, first_page_repository=None, timeout=30):
    """Split gh --include headers from the exact original response bytes."""
    check(timeout in (30,90),"Unsupported GitHub GET timeout.")
    try:
        result = github_cli(["gh", "api", "--hostname", "github.com", "--include", *args],
                        invoke=invoke,capture_output=True, timeout=timeout,preserve_include=True)
    except FileNotFoundError as exc:
        raise GitHubCliUnavailable() from exc
    except subprocess.TimeoutExpired as exc:
        raise GitHubTransient() from exc
    except (OSError, subprocess.SubprocessError) as exc:
        local_launch={getattr(errno,name,-1) for name in ("ENOEXEC","E2BIG","EMFILE","ENFILE",
                                                          "EAGAIN","ENOMEM","ETXTBSY")}
        if isinstance(exc,OSError) and exc.errno in local_launch:
            raise GitHubLocalCaptureFailure() from exc
        raise ConfigError("GitHub connection unavailable. Evidence remains unconfirmed.") from exc
    raw, headers, pairs = result.stdout, {}, []
    malformed = False
    if raw.startswith(b"HTTP/"):
        split = re.search(br"\r?\n\r?\n", raw[:65536])
        first = raw.splitlines()[0].decode("iso-8859-1")
        status = re.match(r"HTTP/\S+ ([1-5][0-9]{2})\b", first)
        if not split or not status:
            malformed=True
            if status:
                headers[":status"]=status[1]
        else:
            _, *lines = raw[:split.start()].decode("iso-8859-1").splitlines()
            pairs = [(k.lower(),v.strip()) for line in lines if ":" in line for k,v in [line.split(":",1)]]
            headers = dict(pairs)
            headers[":status"] = status[1]
            malformed=len(pairs)!=len(lines)
            raw = raw[split.end():]
    diag=diagnostic_status(result.stderr)
    if diag and not headers.get(":status"):
        headers[":status"]=diag
    elif diag and diag!=headers.get(":status"):
        # Contradictory observations do not become a local-failure fallback.
        if diag in ("401","403","429"):
            headers[":status"]=diag
        else:
            raise ConfigError("Conflicting GitHub HTTP status observations.")
    denied = refusal(result.stderr, headers, time())
    if denied:
        raise denied
    if result.returncode or headers.get(":status") in ("401","403","429","502","503","504"):
        # Match only the known CLI login prompt or an explicit HTTP 401.
        # Never echo diagnostics: providers may include sensitive request data.
        login = re.search(
            rb'(?:to get started with GitHub CLI, please run:\s+gh auth login'
            rb'|you are not logged into any GitHub hosts|\(HTTP 401\))',
            result.stderr, re.I,
        )
        if headers.get(":status") == "401" or re.search(rb"\(HTTP 401\)", result.stderr, re.I):
            raise GitHubLoginRequired(401)
        if login and not headers.get(":status"):
            raise GitHubCliUnavailable()
        status = headers.get(":status")
        if headers.get("x-ratelimit-remaining") == "0" and status in ("502","503","504"):
            reset=headers.get("x-ratelimit-reset","")
            raise RateLimited(int(reset) if re.fullmatch(r"[0-9]{1,12}",reset) else 0,int(status))
        if status in ("502", "503", "504") and "location" not in headers:
            retry = headers.get("retry-after")
            if retry is None:
                raise GitHubTransient(status=int(status))
            if re.fullmatch(r"[0-9]{1,10}", retry):
                raise GitHubTransient(time()+int(retry),int(status))
            try:
                date = parsedate_to_datetime(retry)
                if date.tzinfo is not None:
                    raise GitHubTransient(date.timestamp(),int(status))
            except (TypeError, ValueError, OverflowError):
                pass  # Unknown Retry-After is not a permitted automatic retry.
        if not status and re.search(rb"(?i)(dial tcp|i/o timeout|connection reset by peer|connection refused|no such host|TLS handshake timeout)", result.stderr):
            raise GitHubTransient()
    if evidence:
        # The live API gate needs actual response headers for completeness.
        # Return only selected noncredential metadata, never raw headers or
        # stderr, and only a specifically requested authenticated 404.
        status=headers.get(":status")
        if result.returncode==0 and (not status or (status=="200" and malformed)):
            link=headers.get("link")
            # Even on imperfect capture, an observed redirect or nontrivial
            # pagination is current evidence, not a local-only diagnostic.
            check("location" not in headers and (link is None or
                  (status=="200" and sum(k=="link" for k,_ in pairs)==1
                   and first_compare_page(link,args[-1],first_page_repository))),
                  "Incomplete or redirected GitHub GET.")
            raise GitHubLocalCaptureFailure(status)
        if not ((result.returncode==0 and status=="200") or (absent and status=="404")):
            raise GitHubReadUnavailable(status)
        if malformed:
            raise GitHubReadUnavailable(status)
        link = headers.get("link")
        first_only = (link is not None and status=="200"
                      and sum(k=="link" for k,_ in pairs)==1
                      and first_compare_page(link,args[-1],first_page_repository))
        check("location" not in headers and (link is None or first_only),
              "Incomplete or redirected GitHub GET.")
        if not isinstance(headers.get("content-type"),str):
            if result.returncode==0 and status=="200":
                raise GitHubLocalCaptureFailure(status)
            raise GitHubReadUnavailable(status)
        selected = dict(status=int(status),contentType=headers["content-type"])
        if first_only:
            selected["firstPageOnly"] = True
        return raw,selected
    if malformed and result.returncode==0 and headers.get(":status") in (None,"200"):
        raise GitHubLocalCaptureFailure(headers.get(":status"))
    if not (result.returncode==0 and (not headers or headers[":status"].startswith("2"))):
        raise GitHubReadUnavailable(headers.get(":status"))
    return raw


class Cooldown:
    def __init__(self, path, clock=time, *, parallel_reads=False):
        self.path, self.clock = path, clock
        self.parallel_reads = parallel_reads

    def call(self, operation, *args, **kwargs):
        # Serialize admission. Only the two-worker statement screen releases
        # the write lock during I/O. Already admitted reads may finish.
        failure = None
        with closing(sqlite3.connect(self.path, timeout=95)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS wait (id INTEGER PRIMARY KEY, until REAL, strikes INTEGER)")
            row = db.execute("SELECT until, strikes FROM wait WHERE id=1").fetchone()
            now = self.clock()
            if row and row[0] > now:
                stamp = datetime.fromtimestamp(row[0], timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                raise ConfigError(f"GitHub cooldown active until {stamp}. Evidence remains unconfirmed.")
            if self.parallel_reads:
                db.commit()
            try:
                outcome = operation(*args, **kwargs)
            except RateLimited as exc:
                if self.parallel_reads:
                    # Another worker may have recorded a longer wait meanwhile.
                    db.execute("BEGIN IMMEDIATE")
                    row = db.execute("SELECT until, strikes FROM wait WHERE id=1").fetchone()
                now = self.clock()
                strikes = min(3, (row[1] if row and row[0]+3600 > now else 0)+1)
                until = max(row[0] if row else 0, exc.until, now + 900*2**(strikes-1))
                db.execute("INSERT OR REPLACE INTO wait VALUES (1,?,?)", (until, strikes))
                exc.until = until
                failure = exc
        if failure:
            raise failure
        return outcome
