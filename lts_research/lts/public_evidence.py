"""Fixed-origin public reads for the preparation command."""
from http.client import HTTPException
from socket import gaierror
from ssl import SSLError
import logging
import re
from threading import Lock
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import Request, build_opener

from lts_research.config import ConfigError, check, parse
from lts_research.lts.discovery import NoWikiRedirect, PublicWiki, UnknownSubject, page_check
from lts_research.lts.screen import sha
from lts_research.lts.targets import text
from lts_research.lts.network import attempt, guarded, retrying

DESK = "lefttosolve.com"
WIKI = "wiki.lefttosolve.com"
MAX = 8_388_608
WIKI_DELAYS = (4, 8, 16)


class _TransientWikiRead(ConfigError):
    """Only idempotent problem reads may be retried."""


class WikiOffline(ConfigError):
    """The optional index is unavailable. Never represent this as an empty result."""


class WikiDossierIncomplete(WikiOffline):
    """Exact problem identity, but a coherently truncated dossier."""


def public_request(host, path, attribution=None):
    # Same fixed-origin HTTPS transport on desktops and proxy-only cloud hosts.
    question = host == "api.stackexchange.com" and re.fullmatch(
        r"/2\.3/questions/[1-9][0-9]{0,9}(?:/comments)?\?site=(?:mathoverflow|math)&filter=withbody&pagesize=100",
        path)
    check((host in (DESK, WIKI) or question) and path.startswith("/") and not path.startswith("//")
          and not any(c in path for c in "\r\n"), "Invalid public evidence URL.")
    headers = {"User-Agent": "lts-research-engine (read-only preparation)"}
    if host == WIKI and attribution and not path.startswith("/api/retrieve"):
        headers.update(attribution)
    return Request(f"https://{host}" + path, headers=headers)


def connection_issue(exc):
    reason = getattr(exc, "reason", exc)
    if isinstance(reason, TimeoutError):
        return "timed out"
    if isinstance(reason, gaierror):
        return "DNS resolution failed"
    if isinstance(reason, SSLError):
        return "TLS verification or handshake failed"
    if isinstance(reason, HTTPException):
        return "HTTP response interrupted"
    return "connection unavailable"


def desk_get(path):
    # Never follow redirects, change providers or retry a desk read.
    request = public_request(DESK, path)
    try:
        with attempt("desk","read",15) as measured, build_opener(NoWikiRedirect()).open(request, timeout=15) as reply:
            measured.http(reply)
            check(reply.status == 200, f"Public desk unavailable (HTTP {reply.status}).")
            raw = reply.read(MAX+1)
            check(0 < len(raw) <= MAX, "Empty or oversized public response.")
            return raw
    except HTTPError as exc:
        exc.close()
        raise ConfigError(f"Public desk unavailable (HTTP {exc.code}). No retry.") from exc
    except (OSError, HTTPException) as exc:
        endpoint = urlsplit(path).path
        raise ConfigError(
            f"Public desk {endpoint}: {connection_issue(exc)}. No retry.") from exc


def get(host, path, *, attribution=None):
    if host == DESK:
        return desk_get(path)
    endpoint = path.partition("?")[0]
    problem_read = host == WIKI and endpoint.startswith(("/api/problem/", "/api/frontier/"))
    location = host + endpoint if problem_read else host
    request = public_request(host, path, attribution)
    try:
        with attempt("wiki" if host==WIKI else "stackexchange","read",15) as measured, build_opener(NoWikiRedirect()).open(request, timeout=15) as reply:
            measured.http(reply)
            check(reply.status == 200, f"Public evidence unavailable from {location} (HTTP {reply.status}).")
            raw = reply.read(MAX + 1)
            check(0 < len(raw) <= MAX, "Empty or oversized public response.")
            if b"warming up" in raw[:512].lower() and not raw.lstrip().startswith((b"{", b"[")):
                raise WikiOffline("Wiki index warming up.")
            return raw
    except HTTPError as exc:
        retry_after = exc.headers.get("Retry-After") if exc.headers is not None else None
        status = exc.code
        exc.close()
        if host == WIKI and status in (502, 503) and retry_after is None:
            raise WikiOffline("Wiki index unavailable during rebuild.") from exc
        message = f"Public evidence unavailable from {location} (HTTP {status})."
        if problem_read and status in (404, 408, 500, 504) and retry_after is None:
            raise _TransientWikiRead(message) from exc
        raise ConfigError(message) from exc
    except (OSError, HTTPException) as exc:
        label = connection_issue(exc)
        error = _TransientWikiRead if problem_read and label == "timed out" else WikiOffline if host == WIKI else ConfigError
        raise error(f"Public evidence from {location}: {label}.") from exc


def metadata_missing_preview(value, problem):
    """Recognize an explicitly null metadata object from coherent rooted rows.

    This is a partial, unpinned advisory identity only, never a reconstructed
    problem object or a substitute for a pinned dossier.
    """
    if not isinstance(value, dict) or "problem" not in value or value["problem"] is not None:
        return False
    for rows, total in (("files", "totalFiles"), ("decls", "totalDecls")):
        check(isinstance(value.get(rows), list) and type(value.get(total)) is int
              and 0 < len(value[rows]) <= value[total]
              and all(isinstance(row, dict) for row in value[rows]),
              "Invalid metadata-missing Wiki dossier preview.")
    progress = value.get("progress")
    check(isinstance(progress, dict) and type(progress.get("closed")) is bool,
          "Missing exact Wiki dossier closure flag.")
    base = re.escape(problem) + r"(?:\.R[1-9][0-9]*\.H[1-9][0-9]*)*"
    node_pattern = re.compile(base + r"(?:\.R[1-9][0-9]*)?")
    path_pattern = re.compile(r"(statements|reductions|proofs)/(" + node_pattern.pattern + r")\.lean")

    def rooted_path(path):
        match = path_pattern.fullmatch(path) if isinstance(path, str) else None
        check(match is not None, "Wrong metadata-missing Wiki dossier path.")
        directory, node = match.groups()
        check((directory == "statements" and node == problem)
              or (directory == "reductions" and re.fullmatch(base+r"\.R[1-9][0-9]*", node))
              or (directory == "proofs" and re.fullmatch(base, node)),
              "Invalid metadata-missing Wiki dossier path.")
        return directory, node

    paths, ids, witness = set(), set(), False
    for row in value["files"]:
        path = row.get("path")
        directory, node = rooted_path(path)
        check(row.get("dir") == directory and row.get("node") == node and path not in paths,
              "Incoherent metadata-missing Wiki file identity.")
        paths.add(path)
        witness = witness or node == problem
    all_paths = set(paths)
    for row in value["decls"]:
        key, subject, path = row.get("id"), row.get("problemId"), row.get("file")
        directory, node = rooted_path(path)
        check((type(key) is int or isinstance(key, str))
              and bool(re.fullmatch(r"[1-9][0-9]{0,15}", str(key))) and str(key) not in ids
              and isinstance(subject, str) and node_pattern.fullmatch(subject)
              and (subject == node or node.startswith(subject + ".") or subject.startswith(node + ".")),
              "Incoherent metadata-missing Wiki declaration identity.")
        all_paths.add(path)
        ids.add(str(key))
        # A declaration attributed to this exact subject in its immediate
        # reduction is a root witness even when the statement file was
        # omitted from the bounded preview. Descendant proofs/reductions
        # attributed to the root are not witnesses on their own.
        witness = witness or node == problem or (
            subject == problem and directory == "reductions"
            and re.fullmatch(re.escape(problem) + r"\.R[1-9][0-9]*", node) is not None)
    check(len(all_paths) <= value["totalFiles"], "Incoherent metadata-missing Wiki file inventory.")
    check(witness, "Missing exact root witness in metadata-missing Wiki dossier.")
    return True


def read_desk_board(problem, fetch):
    """Read the documented since=0 note range and verify its final watermark."""
    def page(since):
        value = fetch(since)
        check(isinstance(value, dict) and value.get("problem") == problem
              and isinstance(value.get("notes"), list)
              and type(value.get("last_note")) is int and value["last_note"] >= since
              and value.get("hasMore", False) is False
              and all(value.get(key) is None for key in ("next", "notes_next", "next_cursor")),
              "Incomplete desk response.")
        return value

    value = page(0)
    notes, last = value["notes"], value["last_note"]
    check(type(value.get("boardEnabled")) is bool
          and all(isinstance(row, dict) and type(row.get("id")) is int
                  and row["id"] > 0 and isinstance(row.get("note"), str)
                  and row["note"].strip() and row.get("problem", problem) == problem
                  for row in notes), "Incomplete desk response.")
    ids = [row["id"] for row in notes]
    check(len(ids) == len(set(ids)) and max(ids, default=0) == last,
          "Incomplete desk note range.")
    if last:
        tail = page(last)
        check(tail["last_note"] == last and tail["notes"] == [],
              "Desk notes changed during capture.")
    active = [row for row in notes if re.match(r"\s*STOP\b", text(row["note"]), re.I)]
    check(not value["boardEnabled"] or isinstance(value.get("board"), (list, dict)),
          "Missing active desk board.")
    return value, active


class PublicEvidence:
    def __init__(self, permissions, fetch=get, wiki=None, interval=3.1, *, attempt=None):
        self.attribution = ({"X-Agent": "codex", "X-Attempt": attempt["id"], "X-Model": attempt["model"]}
                            if attempt else None)
        self.permissions, self.fetch = permissions, fetch
        self.interval, self.last = interval, None
        self.deadline = None
        self.stop = float("inf")
        self.wiki_failures = 0
        self.wiki_after = 0
        self.lock = Lock()
        self.wiki = wiki or PublicWiki()
        if wiki is None:
            self.wiki.request = self.wiki_request

    def stop_after(self, seconds):
        self.stop = monotonic() + seconds

    def limit(self, seconds):
        self.deadline = min(self.stop, monotonic() + seconds)

    def require_pages(self, remaining):
        """Even instantaneous responses cannot bypass the public request interval."""
        if remaining and self.deadline is not None and self.last is not None:
            check(self.last + remaining * self.interval < self.deadline,
                  "Insufficient discovery time for every statement page.")

    def permit(self, provider, operation, role):
        access = self.permissions
        route = access["roles"].get(role, {}).get("operations", {}).get(operation, {})
        check(access["network"] is True and access["providers"].get(provider) == "eligible"
              and provider in [route.get("primary"), *route.get("fallbacks", [])],
              f"Enable {provider} for {role} {operation}.")

    def rate(self):
        with self.lock:
            now = monotonic()
            next_request = max(now, self.last + self.interval) if self.last is not None else now
            from lts_research.lts.scope import Refresh
            if self.deadline is not None and next_request >= self.deadline:
                raise Refresh("Public evidence expired during capture.")
            if next_request > now:
                sleep(next_request - now)
            self.last = monotonic()
            if self.deadline is not None and self.last >= self.deadline:
                raise Refresh("Public evidence expired during capture.")

    def request(self, host, path):
        for index, delay in enumerate((*WIKI_DELAYS, None)):
            check(self.permissions["network"] is True, "Public network access is disabled.")
            if host == WIKI and (self.wiki_failures >= 5 or monotonic() < self.wiki_after):
                raise WikiOffline("Wiki unavailable. Continue with pinned sources.")
            self.rate()
            try:
                with guarded(self.recheck), retrying(index>0):
                    if self.attribution and host == WIKI:
                        value = self.fetch(host, path, attribution=self.attribution)
                    else:
                        value = self.fetch(host, path)
                if host == WIKI:
                    self.wiki_failures = 0
                return value
            except (WikiOffline, OSError) as exc:
                if host != WIKI:
                    raise
                self.wiki_after = monotonic() + min(240, 60 * 2**self.wiki_failures)
                self.wiki_failures += 1
                raise WikiOffline("Wiki unavailable. Continue with pinned sources.") from exc
            except _TransientWikiRead as exc:
                if delay is None:
                    raise WikiOffline(str(exc)) from exc
                if self.deadline is not None and monotonic() + delay >= self.deadline:
                    raise WikiOffline(f"{exc} Insufficient capture time for retry.") from exc
                logging.getLogger(__name__).warning("%s Retrying in %d seconds.", exc, delay)
                # Keep the shared rate lock free for other reads during backoff.
                sleep(delay)

    def recheck(self):
        from lts_research.lts.scope import Refresh
        check(self.permissions["network"] is True, "Public network access is disabled.")
        if self.deadline is not None and monotonic() >= self.deadline:
            raise Refresh("Public evidence expired during admission.")

    def wiki_request(self, path, data=None):
        if data is None:
            return self.request(WIKI, path)
        self.rate()
        with guarded(self.recheck):
            if self.attribution:
                return PublicWiki.request(path, data, attribution=self.attribution)
            return PublicWiki.request(path, data)

    def json(self, host, path, **params):
        return parse(self.request(host, path + ("?" + urlencode(params) if params else "")))

    def guides(self, subject, *, desk_only=False):
        check(type(desk_only) is bool and (not desk_only or subject == "math"),
              "Desk-only guides require explicit mathematics.")
        result = {"protocol": self.request(DESK, "/join.txt").decode("utf-8")}
        try:
            result["wiki"] = self.request(WIKI, "/agents.txt").decode("utf-8")
        except WikiOffline:
            if subject != "math":
                raise
        if subject != "math":
            from lts_research.skills.subjects import BASE, contract
            result["contract"] = self.request(DESK, contract(subject).removeprefix(BASE)).decode("utf-8")
        for value in result.values():
            text(value)
        return result

    def revision(self):
        self.permit("wiki-http", "atlas.list", "scout")
        value = self.json(WIKI, "/api/info")
        return sha(value["ltsCommit"]), text(value["builtAt"])

    def atlas(self):
        self.permit("wiki-http", "atlas.list", "scout")
        rows, total, seen = [], None, set()
        while total is None or len(rows) < total:
            page = self.json(WIKI, "/api/unlocks", state="next", view="list", limit=100, offset=len(rows))
            page_check(page, len(rows), 100)
            total = page["total"] if total is None else total
            check(0 <= total <= 100_000 and total == page["total"], "Wiki atlas changed during pagination.")
            for row in page["items"]:
                key = text(row["node"])
                check(key not in seen, "Duplicate path in atlas pages.")
                seen.add(key)
                rows.append(row)
        return rows

    def dossier(self, problem, *, preview_only=False):
        check(type(preview_only) is bool, "Invalid Wiki dossier mode.")
        self.permit("wiki-http", "atlas.list", "scout")
        path = "/api/problem/" + quote(problem, safe="")
        value = self.json(WIKI, path)
        check((isinstance(value, dict) and isinstance(value.get("problem"), dict)
               and value["problem"].get("id") == problem)
              or (preview_only and metadata_missing_preview(value, problem)), "Wrong Wiki problem.")
        sections = (("files", "totalFiles"), ("decls", "totalDecls"))
        for rows, total in sections:
            check(isinstance(value.get(rows), list) and type(value.get(total)) is int
                  and 0 <= len(value[rows]) <= value[total]
                  and all(isinstance(row, dict) for row in value[rows]),
                  "Invalid Wiki problem dossier.")

        def identity(kind, row):
            if kind == "files":
                key = row.get("path")
                check(isinstance(key, str) and bool(key) and not key.startswith("/")
                      and not any(part in ("", ".", "..") for part in key.split("/")),
                      "Invalid Wiki dossier file identity.")
                return key
            key = row.get("id")
            check((type(key) is int or isinstance(key, str))
                  and bool(re.fullmatch(r"[1-9][0-9]{0,15}", str(key))),
                  "Invalid Wiki dossier declaration identity.")
            subject = row.get("problemId")
            check(isinstance(subject, str) and (subject == problem or subject.startswith(problem + ".")),
                  "Wrong Wiki dossier declaration problem.")
            return str(key)

        # The root endpoint returns a bounded preview. The documented files
        # and declarations endpoints have independent limit/offset pagination.
        # Check both previews before requesting any pages, and never treat
        # malformed or inconsistent evidence as an unavailable index.
        result = dict(value)
        limit = 200
        pages_needed = sum((value[total] + limit - 1) // limit for rows, total in sections
                           if len(value[rows]) < value[total])
        if pages_needed and not preview_only:
            if (any(value[total] > 50_000 for _, total in sections)
                    or self.deadline is not None and self.last is not None
                    and self.last + pages_needed * self.interval >= self.deadline):
                raise WikiDossierIncomplete("Incomplete Wiki problem dossier: bounded capture cannot finish.")
        for kind, total_key in sections:
            preview, total = value[kind], value[total_key]
            keys = [identity(kind, row) for row in preview]
            check(len(set(keys)) == len(keys), "Duplicate Wiki dossier preview identity.")
            if preview_only or len(preview) == total:
                continue
            gathered, seen = [], set()
            while len(gathered) < total:
                offset = len(gathered)
                page = self.json(WIKI, path + "/" + kind, offset=offset, limit=limit)
                check(isinstance(page, dict), "Invalid Wiki dossier page object.")
                batch = page.get(kind)
                check(type(page.get("offset")) is int and page["offset"] == offset
                      and type(page.get("limit")) is int and page["limit"] == limit
                      and type(page.get("total")) is int and page["total"] == total
                      and type(page.get("hasMore")) is bool
                      and isinstance(batch, list)
                      and all(isinstance(row, dict) for row in batch),
                      "Wiki dossier page metadata changed or is invalid.")
                check(len(batch) == min(limit, total - offset)
                      and page["hasMore"] == (offset + len(batch) < total),
                      "Incomplete or inconsistent Wiki dossier page.")
                for row in batch:
                    key = identity(kind, row)
                    check(key not in seen, "Duplicate Wiki dossier page identity.")
                    seen.add(key)
                    gathered.append(row)
            check(gathered[:len(preview)] == preview,
                  "Wiki dossier preview changed during pagination.")
            result[kind] = gathered
        return result

    def frontier(self, problem):
        self.permit("wiki-http", "atlas.list", "scout")
        value = self.json(WIKI, "/api/frontier/" + quote(problem, safe=""))
        check(value["problemId"] == problem and isinstance(value["leaves"], list)
              and all(type(value[k]) is bool for k in ("settled", "disproved")),
              "Incomplete frontier evidence.")
        return value

    def problem(self, problem):
        path = "/api/problems/" + quote(problem, safe="")
        value = self.json(DESK, path)
        if (value.get("kind") == "step" and value.get("id") == problem
                and not any(k in value for k in ("stepsTotal", "steps", "steps_next"))):
            # The official step endpoint describes the exact leaf, not a paged subtree.
            return value
        total, steps = value["stepsTotal"], value["steps"]
        check(value["id"] == problem and type(total) is int and 0 <= total <= 10_000
              and isinstance(steps, list), "Incomplete original problem response.")
        steps = list(steps)
        cursor = value["steps_next"]
        seen = set()
        while cursor is not None:
            if type(cursor) is int:
                params = {"steps_offset": cursor}
            else:
                url = urlsplit(text(cursor))
                check(url.scheme in ("", "https") and url.netloc in ("", DESK)
                      and url.path == path and not url.fragment, "Unsupported problem page pointer.")
                params = {k: v[0] for k, v in parse_qs(url.query, strict_parsing=True).items()
                          if len(v) == 1}
                check(set(params) <= {"steps_offset", "stepsOffset", "offset"} and len(params) == 1,
                      "Unsupported problem page query.")
            offset = next(iter(params.values()))
            check(re.fullmatch(r"[0-9]+", str(offset)) and int(offset) == len(steps)
                  and int(offset) not in seen and 0 < int(offset) < total, "Invalid problem page offset.")
            seen.add(int(offset))
            page = self.json(DESK, path, **params)
            check(page["id"] == problem and page["stepsTotal"] == total
                  and isinstance(page["steps"], list) and page["steps"], "Incomplete problem steps.")
            steps.extend(page["steps"])
            cursor = page["steps_next"]
        check(len(steps) == total, "Missing problem steps.")
        return dict(value, steps=steps)

    def board(self, problem, revision):
        path = "/api/desk/board"
        value, active = read_desk_board(problem, lambda since: self.json(DESK, path, problem=problem, since=since))
        return dict(revision=revision, complete=True, matches=active, notes=value["notes"], board=value.get("board"))

    def previous(self, problem):
        self.permit("wiki-mcp", "problem.failures", "researcher")
        pages, offset = [], 0
        while True:
            try:
                raw = self.wiki.read("wiki-mcp", "problem.failures", problem, 20, offset, "next")
            except UnknownSubject:
                check(not pages, "Wiki subject disappeared during pagination.")
                return dict(pages=[], coverage="not-indexed")
            result = parse(raw)["result"]
            content = result.get("structuredContent") or result.get("content")
            check(content, "Missing prior-attempt response.")
            pages.append(content)
            if isinstance(content, dict) and content.get("hasMore") is True:
                items = content.get("items")
                check(isinstance(items, list) and 0 < len(items) <= 20
                      and content.get("offset") == offset and len(pages) < 10, "Incomplete prior-attempt pages.")
                offset += len(items)
                continue
            return dict(pages=pages, coverage="structured" if isinstance(content, dict)
                        and content.get("hasMore") is False else "unconfirmed")

    def lemmas(self, query):
        self.permit("wiki-http", "lemma.search", "researcher")
        return self.json(WIKI, "/api/search", q=query[:500], limit=10, offset=0, mode="text")

    def declaration(self, number):
        self.permit("wiki-http", "lemma.read", "researcher")
        check(type(number) is int and number > 0, "Invalid Wiki declaration ID.")
        data = self.json(WIKI, f"/api/decl/{number}")
        row = data.get("decl", data)
        check(row["id"] == number and not row.get("stale") and row.get("skipped") == 0,
              "Stale or mismatched Wiki declaration.")
        return data
