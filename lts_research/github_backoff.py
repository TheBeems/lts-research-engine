"""Shared project backoff for authenticated public GitHub evidence reads."""
from contextlib import closing
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import re
import sqlite3
import subprocess
from time import time

from .config import ConfigError, check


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


def gh(args, *, invoke=subprocess.run, evidence=False, absent=False):
    """Split gh --include headers from the exact original response bytes."""
    try:
        result = invoke(["gh", "api", "--hostname", "github.com", "--include", *args],
                        capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ConfigError("GitHub connection unavailable. Evidence remains unconfirmed.") from exc
    raw, headers = result.stdout, {}
    if raw.startswith(b"HTTP/"):
        split = re.search(br"\r?\n\r?\n", raw[:65536])
        check(split, "Invalid GitHub response headers.")
        first, *lines = raw[:split.start()].decode("iso-8859-1").splitlines()
        status = re.match(r"HTTP/\S+ (\d{3})\b", first)
        check(status, "Invalid GitHub response status.")
        headers = {k.lower(): v.strip() for line in lines if ":" in line for k, v in [line.split(":", 1)]}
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
        check("location" not in headers and "link" not in headers
              and isinstance(headers.get("content-type"),str),
              "Incomplete, redirected or unknown-media GitHub GET.")
        return raw,dict(status=int(status),contentType=headers["content-type"])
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
