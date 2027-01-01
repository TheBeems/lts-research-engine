"""Read-only public discovery. Preserve response bodies before producing any projection."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from lts_research.config import ConfigError, check, choice, parse
from lts_research.ledger import canonical, digest
from lts_research.lts.network import attempt

TOOLS = {"problem.brief": "math_brief", "problem.failures": "math_dead_ends",
         "lemma.search": "search_lemmas", "lemma.read": "get_declaration", "atlas.target": "get_unlocks"}
HTTP = {"atlas.list": "unlocks", "lemma.search": "search", "lemma.read": "decl"}
PREVIEWS = ("preview.frontier", "preview.search")


@dataclass(frozen=True)
class Evidence:
    provider: str
    operation: str
    revision: str
    raw: bytes
    state: str = ""

    def view(self, full=False):
        data = parse(self.raw)
        info = dict(provider=self.provider, operation=self.operation, revision=self.revision,
                    digest=digest(self.raw), verified=False)
        if self.provider == "lts-cli":
            return dict(info, preview=data, eligible=False)
        if self.provider == "wiki-mcp":
            result = data["result"]
            return dict(info, evidence=result.get("structuredContent") or result["content"])
        if self.operation == "lemma.read":
            return dict(info, evidence=data)
        rows = data["hits" if self.operation == "lemma.search" else "items"]
        if full:
            return dict(info, evidence=data)
        if self.operation == "lemma.search":
            # Never infer public visibility from a missing marker.
            items = [[r["id"], r["name"], r["status"], r.get("private")] for r in rows]
            return dict(info, columns=["id", "name", "status", "private"], rows=items,
                        offset=data["offset"], more=data["hasMore"])
        if self.operation == "frontier":
            items = [[r["problemId"], [leaf["node"] for leaf in r["leaves"]]] for r in rows]
            return dict(info, columns=["problemId", "leaves"], rows=items, more=data["hasMore"])
        items = [[r["problemId"], r["node"], r.get("nodeDeclId"), r.get("state")] for r in rows]
        return dict(info, columns=["problemId", "node", "nodeDeclId", "state"], rows=items,
                    requestedState=self.state, offset=data["offset"], more=data["hasMore"])


def validate(operation, subject, limit, offset, state):
    check(type(limit) is int and 1 <= limit <= 100 and type(offset) is int and offset >= 0,
          "Invalid discovery page.")
    choice(state, ("ready", "next"), "atlas state")
    check(isinstance(subject, str) and len(subject) <= 500 and not subject.startswith("-")
          and subject.isprintable(), "Invalid public input.")
    if operation in ("atlas.list", "preview.frontier"):
        check(not subject, "This operation takes no subject.")
    else:
        check(subject.strip(), "Missing public input.")
    if operation == "lemma.read":
        check(re.fullmatch(r"[1-9][0-9]{0,15}", subject), "Provide an exact declaration ID.")
    if operation in ("atlas.target", "problem.brief", "problem.failures"):
        check(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", subject) and ".." not in subject,
              "Provide a complete public problem ID.")
    if operation in ("problem.brief", "lemma.read", "preview.search"):
        check(not offset, "Offset unavailable.")


def page_check(data, offset, limit):
    rows = data["items"]
    check(isinstance(rows, list) and data["offset"] == offset and len(rows) <= limit
          and type(data["hasMore"]) is bool and type(data["total"]) is int
          and len(rows) == max(0, min(limit, data["total"] - offset))
          and data["hasMore"] == (offset + len(rows) < data["total"]), "Incomplete Wiki page.")
    for row in rows:
        key = row["problemId"]
        node = row["node"]
        check(isinstance(key, str) and key and isinstance(node, str) and node.startswith(key + ".")
              and not any(mark in node for mark in ("...", "…")), "Shortened or mismatched ID.")


class NoWikiRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A Wiki query must never be forwarded to a different destination.
        return None


class UnknownSubject(ConfigError):
    """The optional prior-work index has no entry for this exact subject."""


class PublicWiki:
    """Fixed origin, bounded responses, no redirects, credentials or automatic retries."""
    def __init__(self):
        self.capabilities = None

    @staticmethod
    def request(path, data=None, *, attribution=None):
        check(path.startswith("/") and not path.startswith("//")
              and not any(c in path for c in "\r\n"), "Invalid Wiki path.")
        headers = {"User-Agent": "lts-research-engine/0.1 (public read-only discovery)",
                   "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if attribution:
            headers.update(attribution)
        req = Request("https://wiki.lefttosolve.com" + path, data, headers)
        # Honor the host's standard HTTPS proxy and TLS validation. Do not
        # override resolver settings, proxy policy, or denied requests.
        try:
            with attempt("wiki","read",15) as measured, build_opener(NoWikiRedirect()).open(req, timeout=15) as reply:
                measured.http(reply)
                check(reply.status in (200, 202, 204), f"Wiki HTTP {reply.status}. No retry.")
                raw = reply.read(8_388_609)
                check(len(raw) <= 8_388_608, "Response too large.")
                if reply.headers.get("Content-Type", "").startswith("text/event-stream"):
                    frames = [line[5:].strip() for line in raw.splitlines() if line.startswith(b"data:")]
                    check(len(frames) == 1, "Unsupported MCP stream.")
                    raw = frames[0]
                return raw
        except HTTPError as exc:
            exc.close()
            if exc.code in (502, 503, 504):
                from lts_research.lts.public_evidence import WikiOffline
                raise WikiOffline(f"Wiki HTTP {exc.code}. No retry.") from exc
            raise ConfigError(f"Wiki HTTP {exc.code}. No retry.") from exc
        except (TimeoutError, URLError) as exc:
            from lts_research.lts.public_evidence import WikiOffline
            reason = getattr(exc, "reason", exc)
            label = "timeout" if isinstance(reason, TimeoutError) else "connection unavailable"
            raise WikiOffline(f"Wiki {label}. No retry.") from exc

    def rpc(self, method, params, notify=False):
        message = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            message["id"] = 1
        raw = self.request("/mcp", canonical(message))
        if notify:
            return
        response = parse(raw)
        if (method == "tools/call" and params["name"] == TOOLS["problem.failures"]
                and response.get("id") == 1 and "error" not in response):
            result = response.get("result") or {}
            body = result.get("content")
            subject = params["arguments"]["subject"]
            if (result.get("isError") is True and isinstance(body, list) and len(body) == 1
                    and isinstance(body[0], dict) and isinstance(body[0].get("text"), str)
                    and body[0]["text"].startswith(f'Unknown subject: "{subject}" is not in the index:')):
                raise UnknownSubject("Subject absent from the Wiki index.")
        check(response.get("id") == 1 and "result" in response and not response["result"].get("isError"),
              "Wiki MCP unavailable or denied.")
        return raw

    def discover(self):
        if self.capabilities is None:
            init = self.rpc("initialize", dict(protocolVersion="2025-03-26", capabilities={},
                                                clientInfo=dict(name="lts-research", version="1")))
            check("tools" in parse(init)["result"]["capabilities"], "Wiki tools unavailable.")
            self.rpc("notifications/initialized", {}, True)
            listing = parse(self.rpc("tools/list", {}))["result"]["tools"]
            self.capabilities = {t["name"]: t["inputSchema"] for t in listing
                                 if t["name"] in {*TOOLS.values(), "index_info"}}
        return self.capabilities

    def mcp(self, tool, args):
        check(tool in self.discover(), "Requested Wiki tool is unavailable.")
        return self.rpc("tools/call", dict(name=tool, arguments=args))

    def revision(self, provider):
        if provider == "wiki-mcp":
            result = parse(self.mcp("index_info", {}))["result"]
            value = result["content"][0]["text"]
            match = re.search(r"LTS commit ([a-f0-9]{40}),.*?built ([^,]+)", value)
            check(match, "Unknown Wiki build.")
            return "@".join(match.groups())
        meta = parse(self.request("/api/info"))
        check(meta["ltsCommit"] and meta["builtAt"], "Missing Wiki revision.")
        return meta["ltsCommit"] + "@" + meta["builtAt"]

    def read(self, provider, operation, subject, limit, offset, state):
        page = dict(limit=limit, offset=offset)
        if provider == "wiki-mcp":
            if operation == "lemma.read":
                args = dict(id=int(subject))
            elif operation == "lemma.search":
                args = dict(query=subject, **page)
            elif operation == "atlas.target":
                args = dict(problem_id=subject, state=state, **page)
            elif operation == "problem.failures":
                args = dict(subject=subject, **page)
            else:
                args = dict(subject=subject)
            return self.mcp(TOOLS[operation], args)
        if operation == "lemma.read":
            return self.request("/api/decl/" + subject)
        page.update({"state": state} if operation == "atlas.list" else {"q": subject})
        return self.request("/api/" + HTTP[operation] + "?" + urlencode(page))


def preview(python, op, subject, limit, offset):
    choice(op, PREVIEWS, "CLI preview")
    args = ["search", subject] if op == "preview.search" else ["frontier", "--offset", str(offset)]
    with TemporaryDirectory() as tmp:
        env = {k: v for k, v in os.environ.items()
               if k.upper() in ("SYSTEMROOT", "WINDIR", "TMP", "TEMP", "PATH", "SYSTEMDRIVE")}
        env.update(HOME=tmp, USERPROFILE=tmp, LTS_WIKI_URL="https://wiki.lefttosolve.com",
                   LTS_TIMEOUT="10", PYTHONUTF8="1")
        try:
            result = subprocess.run([str(Path(python).resolve()), "-I", "-B", "-X", "utf8", "-m",
                                     "lefttosolve_cli.cli", *args, "--limit", str(limit)],
                                    capture_output=True, timeout=20, cwd=tmp, env=env)
        except subprocess.TimeoutExpired as exc:
            raise ConfigError("CLI preview timeout.") from exc
        check(result.returncode == 0, "CLI preview unavailable.")
        return canonical(result.stdout.decode("utf-8"))


class Discovery:
    def __init__(self, run, reads, transport=None, python=sys.executable):
        self.access = run["permissions"]
        self.permissions = run["moduleDigest"]
        self.reads = reads
        self.transport = transport or PublicWiki()
        self.python = python

    def read(self, role, operation, subject="", *, provider=None, limit=10, offset=0, state="next",
             scope="public", revision=None):
        route = self.access["roles"].get(role, {}).get("operations", {}).get(operation, {})
        name = provider or route.get("primary")
        check(name in ("wiki-mcp", "wiki-http", "lts-cli") and self.access["network"]
              and name in [route.get("primary"), *route.get("fallbacks", [])],
              "No authorized live route. Select a permitted source explicitly.")
        validate(operation, subject, limit, offset, state)
        prefs = self.access["performance"]
        if name == "lts-cli":
            check(revision is None, "A preview cannot satisfy pinned evidence.")
            return Evidence(name, operation, "unknown", preview(self.python, operation, subject, limit, offset))
        boundary = (name, self.permissions, digest(canonical(route)), scope)
        observed = revision
        if observed is None:
            observed = self.reads.subscribe((*boundary, "build"), lambda: self.transport.revision(name),
                                            cache=False, share=prefs["shareReads"]).result()
        check(isinstance(observed, str) and observed, "Missing index pin.")

        def fetch():
            before = self.transport.revision(name) if revision is not None else observed
            check(before == observed, "Index changed. Restart discovery.")
            raw = self.transport.read(name, operation, subject, limit, offset, state)
            data = parse(raw)
            if operation == "atlas.list":
                page_check(data, offset, limit)
            elif operation == "atlas.target":
                scoped = data["result"]["structuredContent"]
                check(scoped["problemId"] == subject and scoped["indexCommit"] == observed.split("@")[0],
                      "Mismatched unlock scope.")
            elif name == "wiki-http" and operation == "lemma.read":
                check(str(data["id"]) == subject and type(data["private"]) is bool
                      and data["signature"] and data["url"], "Incomplete declaration metadata.")
            check(self.transport.revision(name) == observed, "Index changed. Restart discovery.")
            return Evidence(name, operation, observed, raw, state)

        # The operation and route grant must match. Role names alone convey no authority.
        key = (*boundary, observed,
               operation, subject, limit, offset, state)
        return self.reads.subscribe(key, fetch, cache=prefs["cache"] and revision is None,
                                    share=prefs["shareReads"]).result()

    def atlas(self, role, *, limit=10, pages=1, state="next", revision=None, provider=None):
        check(type(pages) is int and 1 <= pages <= 100, "Invalid page bound.")
        total, seen = None, set()
        output = []
        for i in range(pages):
            ev = self.read(role, "atlas.list", offset=i * limit, limit=limit, state=state,
                           revision=revision, provider=provider)
            data = parse(ev.raw)
            revision = ev.revision
            check(total is None or total == data["total"], "Atlas total changed.")
            total = data["total"]
            for row in data["items"]:
                pair = (row["problemId"], row["node"], row["reduction"]["id"])
                check(pair not in seen, "Repeated atlas row.")
                seen.add(pair)
            output.append(ev)
            if not data["hasMore"]:
                break
        return output
