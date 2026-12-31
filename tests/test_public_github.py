import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lts_research.config import ConfigError
from lts_research.lts.inventory_cache import changed_files
from lts_research.lts.public_github import CATALOGUE, PublicGitHub
from lts_research.lts.verification import UPSTREAM

MAIN, HEAD, CLOSED = "a"*40, "b"*40, "c"*40


def permissions(network=True):
    return dict(network=network, providers={"github-evidence": "eligible"},
                roles={"lead": {"operations": {"verification.read": {"primary": "github-evidence"}}}})


class Remote:
    def __init__(self):
        self.rest = []
        self.pages = []
        self.sources = []
        self.drift = self.incomplete = self.missing_rename = False

    def get(self, path, *, repository):
        self.rest.append((repository, path))
        assert repository == UPSTREAM
        if path == "git/ref/heads/main":
            return json.dumps(dict(object=dict(sha=MAIN)))
        if path == "git/commits/"+MAIN:
            return json.dumps(dict(tree=dict(sha=HEAD)))
        assert path == "pulls/7/files?per_page=100&page=1"
        row = dict(filename="proofs/new.lean", status="renamed")
        if not self.missing_rename:
            row["previous_filename"] = "proofs/old.lean"
        return json.dumps([row])

    def page(self, cursor, paths):
        self.pages.append((cursor, paths))
        merged = cursor == "next"
        row = dict(number=7 if merged else 8, state="MERGED" if merged else "OPEN",
                   baseRefName="main", baseRefOid=MAIN,
                   headRefOid=(CLOSED if merged and (paths or not self.drift) else HEAD), changedFiles=1)
        if paths:
            row["files"] = dict(totalCount=1, nodes=[
                dict(path="proofs/new.lean" if merged else "proofs/open.lean",
                     changeType="RENAMED" if merged else "ADDED")])
        return dict(totalCount=3 if self.incomplete else 2, nodes=[row],
                    pageInfo=dict(hasNextPage=not merged, endCursor=None if merged else "next"))

    def metadata(self, *args, source=False):
        self.sources.append((args, source))
        if source:
            return "raw pinned source"
        return dict(sha=HEAD, truncated=False,
                    tree=[dict(path="proofs/new.lean", type="blob", sha=CLOSED)])


class PublicGitHubTests(unittest.TestCase):
    def setUp(self):
        self.remote = Remote()
        self.access = permissions()
        self.api = PublicGitHub(self.access, get=self.remote.get, page=self.remote.page,
                               metadata=self.remote.metadata)

    def test_inventory_pagination_rename_and_cache(self):
        open_pr, merged = self.api.pulls(MAIN)
        self.assertEqual(open_pr["files"], [dict(filename="proofs/open.lean", status="added")])
        self.assertEqual(merged["files"], [dict(filename="proofs/new.lean", status="renamed",
                                               previous_filename="proofs/old.lean")])
        self.assertEqual((merged["number"], merged["state"], merged["filesHead"]), (7, "merged", CLOSED))
        self.assertEqual(self.remote.pages, [(None, True), ("next", True), (None, False), ("next", False)])
        self.assertEqual(self.api.pulls(MAIN)[1], merged)
        self.assertEqual(self.remote.rest.count((UPSTREAM, "pulls/7/files?per_page=100&page=1")), 1)

    def test_changed_page_head_is_rejected(self):
        self.remote.drift = True
        with self.assertRaisesRegex(ConfigError, "changed during"):
            self.api.pulls(MAIN)

    def test_partial_cache_resumes_then_rechecks_all_pages(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        path = root/"public.sqlite"
        def batch(cursors, request):
            return [self.remote.page(cursor, False) for cursor in cursors]
        def client():
            return PublicGitHub(self.access, get=self.remote.get, page=self.remote.page,
                                metadata=self.remote.metadata, batch=batch, cache_path=path)
        self.remote.missing_rename = True
        with self.assertRaises(ConfigError):
            client().pulls(MAIN)
        self.remote.missing_rename = False
        self.remote.pages.clear()
        self.assertEqual(len(client().pulls(MAIN)), 2)
        self.assertNotIn((None, True), self.remote.pages)
        self.assertIn((None, False), self.remote.pages)
        self.remote.incomplete = True
        with self.assertRaisesRegex(ConfigError, "Incomplete PR history"):
            client().pulls(MAIN)

    def test_mutated_cached_head_is_refetched(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        def batch(cursors, request):
            return [self.remote.page(cursor, False) for cursor in cursors]
        self.api.cache_path, self.api.batch = root/"public.sqlite", batch
        self.api.pulls(MAIN)
        original = self.remote.page
        def changed(cursor, paths):
            page = original(cursor, paths)
            if cursor is None:
                page["nodes"][0]["headRefOid"] = "d"*40
                if paths:
                    page["nodes"][0]["files"]["nodes"][0]["path"] = "proofs/revised.lean"
            return page
        self.api.page = self.remote.page = changed
        requested = []
        def fetch(numbers, request):
            requested.append(numbers)
            return changed(None, True)["nodes"]
        self.api.details = fetch
        self.assertEqual(self.api.pulls(MAIN)[0]["files"][0]["filename"], "proofs/revised.lean")
        self.assertEqual(requested, [[8]])
        self.api.pulls(MAIN)
        self.assertEqual(requested, [[8]])

    def test_only_changed_comparisons_are_requested_and_drift_stops_refresh(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.api.cache_path = root/"public.sqlite"
        base = "d"*40
        def page(cursor, paths):
            response = self.remote.page(cursor, paths)
            if cursor is None:
                other = dict(response["nodes"][0], number=9, baseRefOid=base, state="CLOSED")
                response["nodes"].append(other)
            response["totalCount"] = 3
            return response
        self.api.page = page
        self.api.batch = lambda group, request: [page(c, False) for c in group]
        self.api.pulls(MAIN)
        base = "e"*40
        requested = []
        def mismatch(numbers, request):
            requested.append(numbers)
            return [dict(page(None, True)["nodes"][1], baseRefOid="d"*40)]
        self.api.details = mismatch
        with self.assertRaisesRegex(ConfigError, "changed during detail"):
            self.api.pulls(MAIN)
        self.assertEqual(requested, [[9]])
        self.api.details = lambda numbers, request: []
        with self.assertRaisesRegex(ConfigError, "Missing changed"):
            self.api.pulls(MAIN)
        self.api.details = lambda numbers, request: [page(None, True)["nodes"][1]]
        result = self.api.pulls(MAIN)
        self.assertEqual([r["filesBase"] for r in result], [MAIN, base, MAIN])

    def test_changed_rename_rechecks_after_rest(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.api.cache_path = root/"public.sqlite"
        def page(cursor, paths):
            response = self.remote.page("next" if cursor is None else None, paths)
            response["pageInfo"] = dict(hasNextPage=cursor is None, endCursor="next" if cursor is None else None)
            return response
        self.api.page = page
        self.api.batch = lambda group, request: [page(c, False) for c in group]
        self.api.pulls(MAIN)
        self.remote.drift = True
        reads = iter([HEAD, CLOSED])
        self.api.details = lambda numbers, request: [dict(page(None, True)["nodes"][0], headRefOid=next(reads))]
        with self.assertRaisesRegex(ConfigError, "changed during detail"):
            self.api.pulls(MAIN)

    def test_changed_query_is_scoped_and_rejects_graphql_errors(self):
        def metadata(*args):
            self.assertEqual(args[0], "graphql")
            self.assertIn("p0:pullRequest(number:8)", args[2])
            self.assertIn("p1:pullRequest(number:9)", args[2])
            return dict(data=dict(repository=dict(nameWithOwner=UPSTREAM, p0=8, p1=9)))
        self.assertEqual(changed_files([8, 9], metadata), [8, 9])
        with self.assertRaisesRegex(ConfigError, "Incomplete PR detail"):
            changed_files([8], lambda *args: dict(errors=["partial"]))
        for invalid in ([], [True], [0], [1]*51):
            with self.assertRaisesRegex(ConfigError, "Invalid PR detail"):
                changed_files(invalid, metadata)

    def test_many_changes_share_bounded_detail_requests(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.api.cache_path = root/"public.sqlite"
        head = HEAD
        requests = []
        def row(n, paths):
            entry = dict(number=n, state="OPEN", baseRefName="main", baseRefOid=MAIN,
                         headRefOid=head, changedFiles=1)
            if paths:
                entry["files"] = dict(totalCount=1, nodes=[dict(path=f"{n}.lean", changeType="ADDED")])
            return entry
        def page(cursor, paths):
            start = int(cursor or 0)
            end = min(start+25, 76)
            return dict(totalCount=76, nodes=[row(n, paths) for n in range(start+1, end+1)],
                        pageInfo=dict(hasNextPage=end<76, endCursor=str(end)))
        def details(numbers, request):
            requests.append(numbers)
            return [row(n, True) for n in numbers]
        self.api.page = page
        self.api.details = details
        self.api.batch = lambda group, request: [page(c, False) for c in group]
        self.api.pulls(MAIN)
        head = CLOSED
        updated = self.api.pulls(MAIN)
        self.assertEqual(sorted(map(len, requests)), [25, 50])
        self.assertEqual(sorted(n for group in requests for n in group), list(range(1, 76)))
        self.assertEqual([r["filesHead"] for r in updated], [head]*76)
        requests.clear()
        self.assertEqual(self.api.pulls(MAIN), updated)
        self.assertFalse(requests)

    def test_incomplete_count_and_rename_are_rejected(self):
        self.remote.incomplete = True
        with self.assertRaisesRegex(ConfigError, "Incomplete PR inventory"):
            self.api.pulls(MAIN)
        self.remote.incomplete = False
        self.remote.missing_rename = True
        with self.assertRaisesRegex(ConfigError, "rename evidence"):
            self.api.pulls(MAIN)

    def test_source_pins_tree_copy_and_network_denial(self):
        first = self.api.tree(MAIN)
        first.clear()
        self.assertEqual(self.api.tree(MAIN), {"proofs/new.lean": CLOSED})
        for getter, repo, revision, path in (
                (self.api.source, UPSTREAM, MAIN, "data/catalog.json"),
                (self.api.catalogue_source, CATALOGUE, CLOSED, "FormalConjectures/Test.lean")):
            self.assertEqual(getter(revision, path), "raw pinned source")
            self.assertEqual(getter(revision, path), "raw pinned source")
            self.assertEqual(self.remote.sources[-1][0][-1], f"repos/{repo}/contents/{path}?ref={revision}")
        self.assertEqual(len(self.remote.sources), 3)
        counts = len(self.remote.pages), len(self.remote.rest), len(self.remote.sources)
        self.access["network"] = False
        for read in (self.api.revision, lambda: self.api.pulls(MAIN), lambda: self.api.tree(MAIN),
                     lambda: self.api.source(MAIN, "data/catalog.json")):
            with self.assertRaises(ConfigError):
                read()
        self.assertEqual(counts, (len(self.remote.pages), len(self.remote.rest), len(self.remote.sources)))
