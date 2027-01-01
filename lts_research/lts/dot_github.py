"""Read-only GitHub transport brokered by the active Dot coordinator."""
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
import json
import re
from urllib.parse import parse_qsl, quote, urlencode, urlsplit
from uuid import uuid4

from lts_research.config import ConfigError, check, fields, parse
from lts_research.lts.github_backoff import RateLimited
from lts_research.lts.inventory_cache import identity
from lts_research.lts.public_github import PublicGitHub
from lts_research.lts.screen import sha
from lts_research.lts.verification import UPSTREAM, positive

API = "https://api.github.com/"
RAW = "https://raw.githubusercontent.com/"
REPOS = (UPSTREAM, "google-deepmind/formal-conjectures", "oeis/oeisdata")
LIMIT = 64_000_000


def approved(url):
    """Only bounded public reads needed by preparation; never expand a response URL."""
    p = urlsplit(url)
    if p.scheme != "https" or p.fragment or "%" in p.netloc or "\\" in p.path:
        return False
    repos = "(?:" + "|".join(map(re.escape, REPOS)) + ")"
    if p.netloc == "raw.githubusercontent.com":
        return ".." not in p.path and not p.query and bool(re.fullmatch(
            rf"/{repos}/[0-9a-f]{{40}}/[A-Za-z0-9_./-]+", p.path))
    if p.netloc != "api.github.com":
        return False
    params = dict(parse_qsl(p.query, keep_blank_values=True))
    if p.path == "/search/issues":
        q = params.pop("q", "")
        return (bool(re.fullmatch(r'repo:lefttosolve2/open-math-agents is:pr in:title,body,comments "[a-zA-Z0-9_.-]{1,200}"', q))
                and set(params) <= {"per_page", "page", "sort", "order"})
    # The exact API grammar rejects traversal; compare needs a literal SHA...SHA.
    return bool(re.fullmatch(
        rf"/repos/{re.escape(UPSTREAM)}/(?:git/(?:refs?/heads/main|(?:commits|trees|blobs)/[0-9a-f]{{40}})"
        r"|compare/[0-9a-f]{40}\.\.\.[0-9a-f]{40}|pulls/\d+(?:/(?:files|reviews|comments))?"
        r"|issues/\d+/comments)", p.path)) and set(params) <= {"recursive", "per_page", "page"}


class Mailbox:
    """One request at a time; the coordinator handles only allowlisted public URLs."""

    def __init__(self, directory, *, timeout=75):
        self.directory = directory
        self.timeout = timeout
        self.lock = Lock()
        check(directory.is_dir() and not directory.is_symlink()
              and not any(directory.iterdir()), "Start with an empty private connector mailbox.")

    def read(self, url):
        check(approved(url), "Unsupported Dot GitHub connector route.")
        with self.lock:
            key = uuid4().hex
            request = self.directory / (key + ".request")
            reply = self.directory / (key + ".reply")
            staged = request.with_suffix(".tmp")
            staged.write_text(json.dumps(dict(id=key, url=url)), encoding="utf-8")
            staged.replace(request)
            try:
                deadline = monotonic() + self.timeout
                while not reply.exists() and monotonic() < deadline:
                    sleep(.05)
                check(reply.is_file() and not reply.is_symlink()
                      and reply.stat().st_size <= LIMIT, "Missing or oversized GitHub connector reply.")
                row = parse(reply.read_bytes())
                fields(row, ("id", "status"), ("body", "retryUntil"))
                check(row["id"] == key, "Wrong GitHub connector reply ID.")
                if row["status"] == "rate-limited":
                    until = row.get("retryUntil", 0)
                    check(type(until) in (float, int) and 0 <= until < 4e9, "Invalid retry deadline.")
                    raise RateLimited(until)
                check(row["status"] == "ok" and isinstance(row.get("body"), str),
                      "GitHub connector read unavailable. Evidence remains unconfirmed.")
                return row["body"]
            finally:
                request.unlink(missing_ok=True)
                reply.unlink(missing_ok=True)


def client(root, permissions, directory, *, use_git_cache=False, use_compare_cache=False):
    github = PublicGitHub.for_project(permissions, root)
    github.cache_comparison_trees = use_git_cache
    check(not (use_git_cache and use_compare_cache), "Choose one exact source route.")
    bridge = Mailbox(directory)

    def get(path, *, repository=UPSTREAM):
        # API redirects are handled by the platform's fixed app endpoint.
        return bridge.read(API+f"repos/{repository}/"+path.replace("git/ref/", "git/refs/"))

    def meta(method, verb, route, *args, source=False):
        check(method == "--method" and verb == "GET", "Connector requires an explicit public GET.")
        if source:
            check(route == "-H" and len(args) == 2 and args[0] == "Accept: application/vnd.github.raw+json",
                  "Invalid connector source arguments.")
            route = args[1]
            path = urlsplit(route)
            m = re.fullmatch(r"repos/([^/]+/[^/]+)/contents/(.+)", path.path)
            ref = dict(parse_qsl(path.query)).get("ref")
            check(m and ref, "Expected a pinned connector source URL.")
            return bridge.read(RAW+f"{m[1]}/{sha(ref)}/{m[2]}")
        check(len(args) % 2 == 0, "Invalid connector parameters.")
        values = []
        for flag, value in zip(args[::2], args[1::2]):
            check(flag in ("-f", "-F") and "=" in value, "Invalid connector parameter.")
            values.append(tuple(value.split("=", 1)))
        return parse(bridge.read(API+route+("?" + urlencode(values) if values else "")))

    def rest_rows(numbers, _request, *, paths=False):
        rows = []
        for n in numbers:
            check(positive(n), "Invalid PR number.")
            row = github.read(f"pulls/{n}")
            base, head = row["base"], row["head"]
            check(row["number"] == n and base["repo"]["full_name"] == UPSTREAM
                  and row["state"] in ("open", "closed") and type(row["merged"]) is bool
                  and (not row["merged"] or row["state"] == "closed")
                  and positive(row["changed_files"]), "Incomplete or foreign REST PR.")
            rows.append(dict(identity(dict(number=n, state="MERGED" if row["merged"] else row["state"].upper(),
                                           baseRefName=base["ref"], baseRefOid=sha(base["sha"]),
                                           headRefOid=sha(head["sha"]))), changedFiles=row["changed_files"],
                             author=row.get("user")))
        return rows

    # The connector returns the UTF-8 file through GitHub's raw route.
    # Avoid the catalogue blob optimization, which uses an Accept header
    # the connector does not expose.
    latest = None
    live_revision = github.revision

    def revision():
        nonlocal latest
        latest = live_revision()
        if compare_source is not None: compare_source.allow_main(latest)
        return latest

    cache_filled = False
    compare_source = None

    def tree(revision):
        nonlocal cache_filled
        github.authorize()
        revision = sha(revision)
        # Fetch only a live connector-pinned public revision and do so before
        # asking the connector for any large Git tree. No fallback after refusal.
        if compare_source is not None:
            return compare_source.regular(revision)
        if use_git_cache and not cache_filled and revision == latest:
            if not github.source_cache.pinned(revision):
                github.remote(github.source_cache.sync, revision, exact=True, tree_only=True)
            cache_filled = True
        return github._tree(revision).copy()

    github.revision = revision

    github.get, github._metadata, github.scoped_details, github.tree = get, meta, rest_rows, tree
    if use_compare_cache:
        from lts_research.lts.connector_source import CompareSource
        from lts_research.lts.git_tree import git_hash
        from lts_research import project
        from lts_research.lts.public_anchors import PublicAnchors
        from lts_research.lts.public_blobs import PublicBlobs
        blobs = PublicBlobs(project.local(root, "workspace/connector-blobs-v1.sqlite"))
        anchor_store = PublicAnchors(project.local(root, "workspace/connector-source-v1.sqlite"))
        compare_source = CompareSource(github, anchor_store=anchor_store)
        prior_authorize, prior_source = github.authorize, github.source
        prior_read, prior_metadata, prior_files, prior_pulls = github.read, github.metadata, github.files, github.pulls
        def checked_source(revision, path):
            github.authorize()
            expected = compare_source.blob(revision, path)
            check(expected, "Source absent from exact reconstructed tree.")
            # A cache hit cannot broaden the connector's approved raw route.
            cacheable = (isinstance(path, str) and all(p not in ("", ".", "..") for p in path.split("/"))
                         and approved(RAW+f"{UPSTREAM}/{sha(revision)}/{quote(path)}"))
            if cacheable:
                # Keep permission, deadline and shared cooldown gates even
                # though an immutable verified-object hit needs no remote GET.
                cached = github.remote(blobs.read, expected)
                if cached is not None:
                    raw = cached.decode("utf-8")
                    github.authorize()
                    return raw
            raw = prior_source(revision, path)
            body = raw.encode("utf-8")
            check(git_hash(b"blob", body) == expected, "Pinned source blob bytes differ.")
            if cacheable:
                github.remote(blobs.remember, expected, body)
            github.authorize()
            return raw
        def guarded(operation):
            return lambda *a, **kw: compare_source.guard(operation, *a, **kw)
        github.authorize = guarded(prior_authorize)
        github.read, github.metadata = guarded(prior_read), guarded(prior_metadata)
        github.revision, github.scoped_details = guarded(revision), guarded(rest_rows)
        github.files, github.pulls = guarded(prior_files), guarded(prior_pulls)
        github._tree = compare_source._regular_map
        github.source = guarded(checked_source)
        # Existing separately validated closed PR-head reads are not public-main
        # source tree reads. Keep their prior raw route, after authenticated PR
        # identity and exact head validation; guard transport errors identically.
        github.historical_source = guarded(prior_source)
        github.exact_comparison = compare_source.changed
        github.require_untainted = compare_source.require_untainted
        github.integrity_guard = compare_source.guard
    return github
