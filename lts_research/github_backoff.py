"""Shared project backoff for authenticated public GitHub evidence reads."""
from contextlib import closing
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import re
import sqlite3
import subprocess
from time import time
from urllib.parse import parse_qsl, urlsplit

from .config import ConfigError, check
from .network import github_cli


class RateLimited(ConfigError):
    def __init__(self, until=0):
        super().__init__("GitHub rate-limited this read. Evidence remains unconfirmed.")
        self.until = until


class GitHubLoginRequired(ConfigError):
    """The GitHub CLI itself, not a connector in the calling chat, needs login."""

    def __init__(self):
        super().__init__(
            "GitHub CLI is not authenticated on this machine. "
            "Connect it with gh auth login --hostname github.com, then rerun preparation. "
            "Evidence remains unconfirmed."
        )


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
    return RateLimited(max(until))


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
                        invoke=invoke,capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ConfigError("GitHub connection unavailable. Evidence remains unconfirmed.") from exc
    raw, headers, pairs = result.stdout, {}, []
    if raw.startswith(b"HTTP/"):
        split = re.search(br"\r?\n\r?\n", raw[:65536])
        check(split, "Invalid GitHub response headers.")
        first, *lines = raw[:split.start()].decode("iso-8859-1").splitlines()
        status = re.match(r"HTTP/\S+ (\d{3})\b", first)
        check(status, "Invalid GitHub response status.")
        pairs = [(k.lower(),v.strip()) for line in lines if ":" in line for k,v in [line.split(":",1)]]
        headers = dict(pairs)
        headers[":status"] = status[1]
        raw = raw[split.end():]
    denied = refusal(result.stderr, headers, time())
    if denied:
        raise denied
    if result.returncode:
        # Match only the known CLI login prompt or an explicit HTTP 401.
        # Never echo diagnostics: providers may include sensitive request data.
        login = re.search(
            rb'(?:to get started with GitHub CLI, please run:\s+gh auth login'
            rb'|you are not logged into any GitHub hosts|\(HTTP 401\))',
            result.stderr, re.I,
        )
        if login or headers.get(":status") == "401":
            raise GitHubLoginRequired()
    if evidence:
        # The live API gate needs actual response headers for completeness.
        # Return only selected noncredential metadata, never raw headers or
        # stderr, and only a specifically requested authenticated 404.
        status=headers.get(":status")
        check((result.returncode == 0 and status == "200")
              or (absent and status == "404"),
              "Exact GitHub GET status unavailable.")
        link = headers.get("link")
        first_only = (link is not None and status=="200"
                      and sum(k=="link" for k,_ in pairs)==1
                      and first_compare_page(link,args[-1],first_page_repository))
        check("location" not in headers and (link is None or first_only)
              and isinstance(headers.get("content-type"),str),
              "Incomplete, redirected or unknown-media GitHub GET.")
        selected = dict(status=int(status),contentType=headers["content-type"])
        if first_only:
            selected["firstPageOnly"] = True
        return raw,selected
    check(result.returncode == 0 and (not headers or headers[":status"].startswith("2")),
          "GitHub read unavailable. Evidence remains unconfirmed.")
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
                failure = exc
        if failure:
            raise failure
        return outcome
