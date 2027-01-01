"""Read problem PRs or explicitly enumerate the complete upstream connection."""
from lts_research.lts.network import Pool as ThreadPoolExecutor, guarded, cache_hit
from functools import lru_cache
import re
from time import monotonic
from urllib.parse import quote

from lts_research.config import ConfigError, check, parse
from lts_research.lts.github_evidence import authorize_read, github
from lts_research.lts.github_backoff import Cooldown, gh
from lts_research.lts.inventory_cache import PAGE, cached_inventory, changed_files, identities
from lts_research.lts.screen import sha
from lts_research.lts.verification import UPSTREAM, positive

CATALOGUE = "google-deepmind/formal-conjectures"
# The connection has no state, title, author or date filter. No variables contain
# assignments or private history. REST supplies previous names and long file lists.
QUERY = """query($cursor:String, $paths:Boolean!) {
  repository(owner:"lefttosolve2",name:"open-math-agents") {
    nameWithOwner
    pullRequests(first:PAGE_SIZE, after:$cursor, orderBy:{field:CREATED_AT,direction:ASC}) {
      totalCount pageInfo { endCursor hasNextPage }
      nodes { number state baseRefName baseRefOid headRefOid changedFiles
        files(first:10) @include(if:$paths) { totalCount nodes { path changeType } }
      }
    }
  }
}""".replace("PAGE_SIZE", str(PAGE))


def request(*args, source=False):
    raw = gh(args)
    check(len(raw) <= (8_388_608 if source else 64_000_000), "Oversize GitHub response.")
    return raw.decode("utf8") if source else parse(raw)


def connection(cursor, paths, *, send=request):
    args = ["graphql", "-f", "query=" + QUERY, "-F", "paths=" + str(paths).lower()]
    if cursor:
        args += ["-f", "cursor=" + cursor]
    result = send(*args)
    check(not result.get("errors"), "Incomplete GraphQL evidence.")
    repo = result["data"]["repository"]
    check(repo["nameWithOwner"] == UPSTREAM, "Wrong repository.")
    return repo["pullRequests"]


class PublicGitHub:
    def __init__(self, permissions, *, get=github, page=connection, metadata=request,
                 cache_path=None, batch=identities, details=changed_files, cooldown=None, source_cache=None):
        self.permissions, self.get = permissions, get
        self.cooldown, self.source_cache, self._metadata = cooldown, source_cache, metadata
        self.page = (lambda cursor, paths: connection(cursor, paths, send=self.metadata)) if page is connection else page
        self.cache_path, self.batch = cache_path, batch
        self.details = details
        self.cache = {}
        self.catalogue_blobs = {}
        self.deadline = monotonic() + 300
        self.cache_comparison_trees = False

    @classmethod
    def for_project(cls, permissions, root, *, parallel_reads=False):
        from lts_research import project
        from lts_research.lts.source_cache import DIRECTORY, SourceCache

        return cls(permissions, cache_path=project.local(root, "workspace/public-pr-v1.sqlite"),
                   cooldown=Cooldown(project.local(root, "workspace/github-wait-v1.sqlite"),
                                     parallel_reads=parallel_reads),
                   source_cache=SourceCache(project.local(root, DIRECTORY)))

    def remote(self, operation, *args, **kwargs):
        self.authorize()
        with guarded(self.authorize):
            if self.cooldown:
                return self.cooldown.call(operation, *args, **kwargs)
            return operation(*args, **kwargs)

    def metadata(self, *args, **kwargs):
        return self.remote(self._metadata, *args, **kwargs)

    def authorize(self):
        if monotonic() >= self.deadline:
            from lts_research.lts.scope import Refresh
            raise Refresh("GitHub evidence collection expired.")
        authorize_read(self.permissions)

    def read(self, path, repository=UPSTREAM):
        self.authorize()
        return parse(self.remote(self.get, path, repository=repository))

    def revision(self):
        return sha(self.read("git/ref/heads/main")["object"]["sha"])

    def problem_changes(self, older, revision):
        """Return a complete forward diff confined to individual problem files."""
        self.authorize()
        if hasattr(self, "exact_comparison"):
            files = self.exact_comparison(sha(older), sha(revision))
        else:
            diff = self.metadata("--method", "GET",
                                 f"repos/{UPSTREAM}/compare/{sha(older)}...{sha(revision)}?per_page=1")
            files = diff["files"]
            # The first page has at most 300 files. At the boundary truncation is ambiguous.
            check(diff["status"] == "ahead" and diff["behind_by"] == 0
                  and diff["base_commit"]["sha"] == diff["merge_base_commit"]["sha"] == older
                  and isinstance(files, list) and 0 < len(files) <= 300
                  and len({f["filename"] for f in files}) == len(files),
                  "Wiki comparison missing, divergent or possibly truncated.")
            if len(files) == 300:
                # GitHub caps comparison output. Only two complete trees can establish
                # absence of shared or target changes at that boundary.
                if self.cache_comparison_trees:
                    check(self.source_cache is not None, "Missing exact comparison source cache.")
                    # Only the validated forward comparison above authorizes these
                    # exact SHA reads. Fetch before any large tree API request,
                    # never after a refusal, and retain the active source pin.
                    def complete(pin):
                        self.remote(self.source_cache.sync_comparison, pin)
                        return self.source_cache.comparison_tree(pin)
                    before, after = complete(older), complete(revision)
                    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
                    for p in changed:
                        a, b = before.get(p), after.get(p)
                        check(all(row is None or row[:2] in (("100644", "blob"), ("100755", "blob"))
                                  for row in (a, b)) and (a is None or b is None or a[:2] == b[:2]),
                              "Nonregular or mode-changing comparison path.")
                else:
                    before, after = self.tree(older), self.tree(revision)
                    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
                files = [dict(filename=p, status="modified" if p in after else "removed") for p in changed]
        files = [f for f in files if not ((f["filename"] == "README.md" or
                 re.fullmatch(r"docs/[\w./-]+\.md", f["filename"])) and ".." not in f["filename"]
                 and "previous_filename" not in f and f["status"] in ("added", "modified", "removed"))]
        paths = {f["filename"] for f in files if f["status"] in ("added", "modified")
                 and "previous_filename" not in f and ".." not in f["filename"]
                 and re.fullmatch(r"(proofs|statements|reductions)/[A-Za-z0-9_][A-Za-z0-9_.-]*\.lean", f["filename"])}
        check(len(paths) == len(files), "Changes outside individual problem files.")
        return paths

    def tree(self, revision):
        self.authorize()
        tree = self._tree(sha(revision))
        if "data/catalog.json" in tree:
            self.catalogue_blobs[revision] = tree["data/catalog.json"]
        return tree.copy()

    @lru_cache(maxsize=2)
    def _tree(self, revision):
        if self.source_cache and self.source_cache.pinned(revision):
            return self.source_cache.tree(revision)
        root = sha(self.read("git/commits/"+revision)["tree"]["sha"])
        def walk(tree, recursive):
            self.authorize()
            row = self.metadata("--method", "GET", f"repos/{UPSTREAM}/git/trees/{tree}" +
                                ("?recursive=1" if recursive else ""))
            check(row["sha"] == tree, "Changed Git tree.")
            if recursive and row["truncated"]:
                return walk(tree, False)
            check(row["truncated"] is False, "Truncated upstream tree.")
            files = {}
            for entry in row["tree"]:
                name = entry["path"]
                if entry["type"] == "blob":
                    check(name not in files, "Duplicate upstream path.")
                    files[name] = sha(entry["sha"])
                elif entry["type"] == "tree" and not recursive:
                    for key, blob in walk(sha(entry["sha"]), True).items():
                        files[name+"/"+key] = blob
            return files
        return walk(root, True)

    def source(self, revision, path):
        self.authorize()
        if self.source_cache and self.source_cache.pinned(revision):
            blob = self._tree(revision).get(path)
            check(blob, "Source absent from the pinned cache.")
            if self.source_cache.has_blob(blob):
                return self.source_cache.source(blob)
        if path == "data/catalog.json" and revision in self.catalogue_blobs:
            blob = self.catalogue_blobs[revision]
            return self.metadata("--method", "GET", "-H", "Accept: application/vnd.github.raw+json",
                                 f"repos/{UPSTREAM}/git/blobs/{blob}", source=True)
        return self._source(UPSTREAM, sha(revision), path)

    def catalogue_source(self, commit, path):
        self.authorize()
        return self._source(CATALOGUE, sha(commit), path)

    def oeis_source(self, commit, path):
        self.authorize()
        return self._source("oeis/oeisdata", sha(commit), path)

    @lru_cache(maxsize=128)
    def _source(self, repository, revision, path):
        check(isinstance(path, str) and "\\" not in path and
              all(s not in ("", ".", "..") for s in path.split("/")), "Invalid public path.")
        # The public catalogue exceeds the JSON contents API's inline base64 limit.
        return self.metadata("--method", "GET", "-H", "Accept: application/vnd.github.raw+json",
                             f"repos/{repository}/contents/{quote(path)}?ref={revision}", source=True)

    def index(self, paths):
        rows, cursors = {}, set()
        cursor = total = None
        while True:
            self.authorize()
            page = self.page(cursor, paths)
            if total is None:
                total = page["totalCount"]
            check(type(total) is int and total == page["totalCount"], "Changing PR count.")
            for row in page["nodes"]:
                number = row["number"]
                check(positive(number) and number not in rows, "Duplicate or invalid PR.")
                check(row["state"] in ("OPEN", "CLOSED", "MERGED") and positive(row["changedFiles"]),
                      "Missing PR state or file count.")
                rows[number] = row
            info = page["pageInfo"]
            if info["hasNextPage"] is False:
                check(len(rows) == total, "Incomplete PR inventory.")
                return rows
            cursor = info["endCursor"]
            check(info["hasNextPage"] is True and page["nodes"] and cursor and cursor not in cursors,
                  "Incomplete PR pagination.")
            cursors.add(cursor)

    def scoped_details(self, numbers, request, *, paths=False):
        """Bound GraphQL alias size for scoped PR checks; never drop evidence."""
        from lts_research.lts.inventory_cache import DETAILS
        check(0 < len(numbers) <= DETAILS and all(positive(n) for n in numbers),
              "Invalid scoped PR detail batch.")
        rows = []
        for offset in range(0, len(numbers), 5):
            group = numbers[offset:offset+5]
            batch = changed_files(group, request, paths=paths)
            check(len(batch) == len(group) and all(
                isinstance(row, dict) and row.get("number") == n
                for n, row in zip(group, batch, strict=True)), "Missing scoped PR details.")
            rows.extend(batch)
        return rows

    def files(self, row):
        number, count = row["number"], row["changedFiles"]
        head, base = sha(row["headRefOid"]), sha(row["baseRefOid"])
        key = (number, base, head, count)
        if key in self.cache:
            cache_hit("github")
            return self.cache[key]
        nodes = []
        if "files" in row:
            conn = row["files"]
            check(conn and conn["totalCount"] == count, "Incomplete file connection.")
            nodes = conn["nodes"]
        if len(nodes) == count and all(f["changeType"] != "RENAMED" for f in nodes):
            files = [dict(filename=f["path"], status=f["changeType"].lower()) for f in nodes]
        else:
            check(count <= 3000, "PR exceeds the REST file limit.")
            files = []
            for offset in range(0, count, 100):
                page = self.read(f"pulls/{number}/files?per_page=100&page={offset//100+1}")
                check(isinstance(page, list) and len(page) == min(count-offset, 100),
                      "Missing PR file page.")
                files.extend({k: f[k] for k in ("filename", "status", "previous_filename") if k in f}
                             for f in page)
        check(len({f["filename"] for f in files}) == count and all(
            f["status"] != "renamed" or f.get("previous_filename") for f in files),
            "Duplicate paths or missing rename evidence.")
        return files

    def pulls(self, revision, *, path=None):
        from lts_research.lts.scope import validate, root_of
        before = self.revision()
        if path is None:
            check(before == revision, "Upstream revision changed.")
        else:
            validate(self, revision, before, root_of(path))
        if path is not None:
            from lts_research.lts.problem_inventory import scoped_pairs
            pairs = scoped_pairs(self, path)
        elif self.cache_path is not None:
            pairs = cached_inventory(self, self.cache_path)
        else:
            rows = self.index(True)
            with ThreadPoolExecutor(max_workers=4) as pool:
                lists = list(pool.map(self.files, rows.values()))
            expected = {k: {field: v for field, v in row.items() if field != "files"}
                        for k, row in rows.items()}
            check(self.index(False) == expected, "Upstream changed during PR screening.")
            pairs = zip(rows.values(), lists)
        after = self.revision()
        if path is None:
            check(after == revision, "Upstream changed during PR screening.")
        elif after != before:
            validate(self, revision, after, root_of(path))
        result = []
        for row, files in pairs:
            number, count = row["number"], row["changedFiles"]
            head, base = row["headRefOid"], row["baseRefOid"]
            if path is None and row["baseRefName"] == "main" and row["state"] == "OPEN":
                check(base == revision, "Open PR base differs from pinned main.")
            # The scoped list is bound to each observed base AND head and
            # rechecked by scoped_pairs. A PR based on an older main can still
            # add the exact competing file. Do not demand forward ancestry of
            # the PR's base from the independently screened current main.
            self.cache[number, base, head, count] = files
            result.append(dict(number=number, base=row["baseRefName"], state=row["state"].lower(),
                               head=head, filesHead=head, baseSha=base, filesBase=base,
                               changed=count, files=[dict(f) for f in files]))
        return result
