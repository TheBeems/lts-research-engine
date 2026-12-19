"""Fixed-origin public reads for the preparation command."""
from http.client import HTTPSConnection
import re
from threading import Lock
from time import monotonic, sleep
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from .config import ConfigError, check, parse
from .discovery import PublicWiki, page_check
from .screen import sha
from .targets import text

DESK = "lefttosolve.com"
WIKI = "wiki.lefttosolve.com"
MAX = 8_388_608


def get(host, path, *, attribution=None):
    conn = HTTPSConnection(host, timeout=15)
    try:
        headers = {"User-Agent": "lts-research-engine (read-only preparation)"}
        if attribution and host == WIKI and not path.startswith("/api/retrieve"):
            headers.update(attribution)
        conn.request("GET", path, headers=headers)
        reply = conn.getresponse()
        check(reply.status == 200, f"Public evidence unavailable from {host} (HTTP {reply.status}).")
        raw = reply.read(MAX + 1)
        check(0 < len(raw) <= MAX, "Empty or oversized public response.")
        return raw
    except TimeoutError as exc:
        raise ConfigError(f"Public evidence timed out at {host}.") from exc
    finally:
        conn.close()


class PublicEvidence:
    def __init__(self, permissions, fetch=get, wiki=None, interval=3.1, *, attempt=None):
        self.attribution = ({"X-Agent": "codex", "X-Attempt": attempt["id"], "X-Model": attempt["model"]}
                            if attempt else None)
        self.permissions, self.fetch = permissions, fetch
        self.interval, self.last = interval, None
        self.deadline = None
        self.lock = Lock()
        self.wiki = wiki or PublicWiki()
        if wiki is None:
            self.wiki.request = self.wiki_request

    def limit(self, seconds):
        self.deadline = monotonic() + seconds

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
            check(self.deadline is None or next_request < self.deadline, "Public evidence expired during capture.")
            if next_request > now:
                sleep(next_request - now)
            self.last = monotonic()

    def request(self, host, path):
        check(self.permissions["network"] is True, "Public network access is disabled.")
        self.rate()
        if self.attribution and host == WIKI:
            return self.fetch(host, path, attribution=self.attribution)
        return self.fetch(host, path)

    def wiki_request(self, path, data=None):
        if data is None:
            return self.request(WIKI, path)
        self.rate()
        if self.attribution:
            return PublicWiki.request(path, data, attribution=self.attribution)
        return PublicWiki.request(path, data)

    def json(self, host, path, **params):
        return parse(self.request(host, path + ("?" + urlencode(params) if params else "")))

    def guides(self, subject):
        result = {
            "protocol": self.request(DESK, "/join.txt").decode("utf-8"),
            "wiki": self.request(WIKI, "/agents.txt").decode("utf-8"),
        }
        if subject != "math":
            result["contract"] = self.request(DESK, f"/{subject}/verify").decode("utf-8")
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

    def dossier(self, problem):
        self.permit("wiki-http", "atlas.list", "scout")
        value = self.json(WIKI, "/api/problem/" + quote(problem, safe=""))
        check(value["problem"]["id"] == problem, "Wrong Wiki problem.")
        for rows, total in (("files", "totalFiles"), ("decls", "totalDecls")):
            check(isinstance(value[rows], list) and type(value[total]) is int
                  and len(value[rows]) == value[total], "Incomplete Wiki problem dossier.")
        return value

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
        value = self.json(DESK, path, problem=problem, since=0)
        notes = value["notes"]
        last = value["last_note"]
        check(value["problem"] == problem and type(value["boardEnabled"]) is bool
              and isinstance(notes, list) and type(last) is int and last >= 0,
              "Incomplete desk response.")
        ids = [row["id"] for row in notes]
        check(all(type(n) is int and n > 0 for n in ids) and len(ids) == len(set(ids))
              and max(ids, default=0) == last, "Incomplete desk note range.")
        if last:
            tail = self.json(DESK, path, problem=problem, since=last)
            check(tail["problem"] == problem and tail["last_note"] == last
                  and tail["notes"] == [], "Desk notes changed during capture.")
        active = [row for row in notes if re.match(r"\s*(?:TAKING|DONE)\s*:", text(row["note"]), re.I)]
        check(not value["boardEnabled"] or isinstance(value["board"], (list, dict)), "Missing active desk board.")
        if value.get("board"):
            active.append({"source": "active board", "board": value["board"]})
        return dict(revision=revision, complete=True, matches=active, notes=notes)

    def previous(self, problem):
        self.permit("wiki-mcp", "problem.failures", "researcher")
        pages, offset = [], 0
        while True:
            raw = self.wiki.read("wiki-mcp", "problem.failures", problem, 20, offset, "next")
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
