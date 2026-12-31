"""Synthetic, offline problem PR screening including opaque batch titles."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.lts import problem_inventory, screen
from lts_research.config import ConfigError
from lts_research.lts.public_github import PublicGitHub
from lts_research.lts.verification import UPSTREAM
from tests.test_public_github import permissions, MAIN, HEAD, CLOSED

PATH = "proofs/example.R1.H2.lean"


class Remote:
    def __init__(self):
        self.ids = [7]
        self.head = HEAD
        self.state = "OPEN"
        self.paths = [dict(filename=PATH, status="added")]
        self.requests = []
        self.incomplete = False

    def get(self, path, *, repository):
        assert repository == UPSTREAM
        self.requests.append(path)
        if path == "git/ref/heads/main":
            return json.dumps(dict(object=dict(sha=MAIN))).encode()
        assert path.startswith("pulls/7/files?")
        start = 100*(int(path.split("=")[-1])-1)
        return json.dumps(self.paths[start:start+100]).encode()

    def request(self, *args):
        if args[0] == "graphql":
            self.requests.append("details")
            row = dict(number=7, baseRefName="main", baseRefOid=MAIN, headRefOid=self.head,
                       changedFiles=len(self.paths), state=self.state)
            if "files(first:10)" in args[-1]:
                row["files"] = dict(totalCount=len(self.paths), nodes=[
                    dict(path=f["filename"], changeType=f["status"].upper()) for f in self.paths[:10]])
            return dict(data=dict(repository=dict(nameWithOwner=UPSTREAM, p0=row)))
        assert "search/issues" in args
        self.requests.append(next(a for a in args if a.startswith("q=")))
        items = [dict(number=n, title="[batch] miscellaneous",
                      pull_request=dict(url=f"https://api.github.com/repos/{UPSTREAM}/pulls/{n}"))
                 for n in self.ids]
        return dict(total_count=len(items), items=items, incomplete_results=self.incomplete)


class Scoped(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory()))/"public.sqlite"
        self.remote = Remote()

    def api(self, enabled=True):
        return PublicGitHub(permissions(enabled), get=self.remote.get, metadata=self.remote.request,
                            cache_path=self.path, page=lambda *_: self.fail("Full scan"))

    def pulls(self):
        return self.api().pulls(MAIN, path=PATH)

    def test_project_screen_overlaps_transport_and_shares_refusal(self):
        import re
        from threading import Barrier
        from lts_research.lts import overlap as desk_checks
        from lts_research.lts.github_backoff import RateLimited
        root = self.path.parent
        (root/"workspace").mkdir()
        client = PublicGitHub.for_project(permissions(), root, parallel_reads=True)
        barrier = Barrier(2, timeout=5)
        self.remote.ids = []

        def transport(*args):
            barrier.wait()
            if args[0] == "graphql":
                repo = dict.fromkeys(re.findall(r"(p[0-9a-f]+):object", args[-1]))
                repo.update(nameWithOwner=UPSTREAM, ref=dict(target=dict(oid=MAIN)))
                return dict(data=dict(repository=repo))
            return self.remote.request(*args)

        client._metadata = transport
        result = desk_checks.statement_screen({}, "example", MAIN, client)
        self.assertEqual(result["status"], "clear")
        self.assertEqual(result["shortlist"]["inspected"], [])
        with self.assertRaises(RateLimited):
            client.remote(unittest.mock.Mock(side_effect=RateLimited()))
        other = PublicGitHub.for_project(permissions(), root)
        for api in (client, other):
            with self.assertRaisesRegex(ConfigError, "cooldown"):
                api.remote(self.fail, "Unexpected remote read")

    def test_parallel_statement_screen_preserves_scope_and_rechecks_known_batch(self):
        from threading import Barrier
        from lts_research.lts import overlap as desk_checks
        self.remote.ids = []
        self.remote.paths = [dict(filename="statements/example.lean", status="renamed", previous_filename="statements/old.lean")]
        barrier = Barrier(2, timeout=5)
        def live(*args):
            barrier.wait()
            return dict(status="clear")
        original = problem_inventory.search
        def search(*args):
            barrier.wait()
            return original(*args)
        with patch.object(desk_checks, "live_screen", live), patch.object(problem_inventory, "search", search):
            def compare():
                return desk_checks.statement_screen({}, "example", MAIN, self.api(), [7])["shortlist"]
            first = compare()
            self.assertFalse(first["exhaustive"])
            self.assertEqual(first["matches"][0]["pr"], 7)
            self.remote.state = "CLOSED"
            self.assertEqual(compare()["matches"], [])
            self.assertEqual(sum(s.startswith("pulls/") for s in self.remote.requests), 1)
            self.remote.incomplete = True
            with self.assertRaises(ConfigError):
                compare()

    def test_batch_second_page_rename_and_cache_across_sessions(self):
        self.remote.paths = [dict(filename=str(i), status="added") for i in range(100)] + [
            dict(filename=PATH, status="renamed", previous_filename="proofs/old.lean")]
        result, = self.pulls()
        self.assertEqual(result["files"][-1], self.remote.paths[-1])
        self.assertIn('in:title,body,comments "example.R1.H2"', self.remote.requests[1])
        self.remote.state = "MERGED"
        self.assertEqual(self.pulls()[0]["state"], "merged")
        page = "pulls/7/files?per_page=100&page=2"
        self.assertEqual(self.remote.requests.count(page), 1)
        self.remote.head = CLOSED
        self.assertEqual(self.pulls()[0]["filesHead"], CLOSED)
        self.assertEqual(self.remote.requests.count(page), 2)

    def test_scoped_complete_files_use_bounded_alias_groups_and_stable_identity(self):
        from unittest.mock import patch
        api = self.api()
        def detail(numbers, request, *, paths):
            groups.append((list(numbers), paths))
            return [dict(number=n, state="OPEN", baseRefName="main", baseRefOid=MAIN,
                         headRefOid=HEAD, changedFiles=1) for n in numbers]
        groups = []
        with patch("lts_research.lts.public_github.changed_files", detail):
            self.assertEqual([r["number"] for r in api.scoped_details(list(range(1, 13)), api.metadata)],
                             list(range(1, 13)))
        self.assertEqual([len(g) for g, _ in groups], [5, 5, 2])
        self.pulls()
        self.assertFalse(any("/files?" in request for request in self.remote.requests))
        self.assertEqual(self.remote.requests.count("details"), 2)

    def test_no_negative_cache_and_changed_state(self):
        self.remote.ids = []
        self.assertEqual(self.pulls(), [])
        self.remote.ids = [7]
        self.remote.state = "CLOSED"
        self.assertEqual(self.pulls()[0]["state"], "closed")
        self.remote.incomplete = True
        with self.assertRaisesRegex(ConfigError, "Incomplete"):
            self.pulls()

    def test_drift_during_file_read_is_not_cached(self):
        self.remote.paths = [dict(filename=PATH, status="renamed", previous_filename="proofs/old.lean")]
        read = self.remote.get

        def drift(path, **kwargs):
            if "files?" in path:
                self.remote.head = CLOSED
            return read(path, **kwargs)

        with patch.object(self.remote, "get", drift), self.assertRaisesRegex(ConfigError, "changed"):
            self.pulls()
        self.remote.head = HEAD
        self.pulls()
        self.assertEqual(self.remote.requests.count("pulls/7/files?per_page=100&page=1"), 2)

    def test_incomplete_duplicate_oversize_and_denial(self):
        with self.assertRaises(ConfigError):
            self.api(False).pulls(MAIN, path=PATH)
        self.assertEqual(self.remote.requests, [])
        for ids in ([7, 7], list(range(1, 302))):
            self.remote.ids = ids
            with self.assertRaises(ConfigError):
                self.pulls()
        self.remote.ids = [7]
        self.remote.paths = [dict(filename=PATH, status="renamed")]
        with self.assertRaisesRegex(ConfigError, "rename"):
            self.pulls()

    def test_pages_are_exact_and_distinct(self):
        api = self.api()
        def page(*args):
            n = int(args[-5].split("=")[-1])
            self.remote.ids = [n]
            return dict(self.remote.request(*args), total_count=2)
        with patch.object(problem_inventory, "PAGE", 1), patch.object(api, "metadata", page):
            self.assertEqual(problem_inventory.search(api, "example"), [1, 2])

    def test_untrusted_path_cannot_inject_qualifiers(self):
        for path in ('proofs/x" is:open.lean', "../proofs/foo.lean", "proofs/../x.lean",
                     "reductions/example.R0.lean", "reductions/example.lean"):
            with self.assertRaises(ConfigError):
                screen.problem_coverage(path)

    def test_catalogue_uses_the_blob_from_the_same_tree(self):
        api = self.api()
        with patch.object(api, "_tree", return_value={"data/catalog.json": HEAD}):
            api.tree(MAIN)
        with patch.object(api, "metadata", return_value="pinned") as get:
            self.assertEqual(api.source(MAIN, "data/catalog.json"), "pinned")
            self.assertEqual(get.call_args.args[-1], f"repos/{UPSTREAM}/git/blobs/{HEAD}")

    def test_different_base_invalidates_cached_files(self):
        self.remote.paths = [dict(filename=PATH, status="renamed", previous_filename="proofs/old.lean")]
        self.pulls()
        request = self.remote.request
        reduction = "reductions/example.R1.H2.R2.lean"
        self.remote.paths = [dict(filename=reduction, status="renamed", previous_filename="reductions/old.R1.lean")]
        def older_base(*args):
            result = request(*args)
            if args[0] == "graphql":
                result["data"]["repository"]["p0"]["baseRefOid"] = CLOSED
            return result
        with patch.object(self.remote, "request", older_base):
            row, = self.api().pulls(MAIN, path=reduction)
            self.assertEqual(row["filesBase"], CLOSED)
            self.assertEqual(row["files"], self.remote.paths)
            self.assertEqual(self.api().pulls(MAIN, path=reduction), [row])
        self.assertIn('in:title,body,comments "example.R1.H2"',
                      next(x[2:] for x in self.remote.requests if x.startswith("q=") and "example.R1.H2" in x))
        self.assertEqual(self.remote.requests.count("pulls/7/files?per_page=100&page=1"), 2)

    def test_capped_comparison_uses_both_trees(self):
        api = self.api()
        diff = dict(status="ahead", behind_by=0, base_commit=dict(sha=CLOSED),
                    merge_base_commit=dict(sha=CLOSED),
                    files=[dict(filename=f"proofs/x{i}.lean", status="added") for i in range(300)])
        with patch.object(api, "metadata", return_value=diff), patch.object(api, "tree") as tree:
            tree.side_effect = [{}, {PATH: HEAD, "README.md": MAIN}, {}, {"lakefile.toml": HEAD}]
            self.assertEqual(api.problem_changes(CLOSED, MAIN), {PATH})
            with self.assertRaises(ConfigError):
                api.problem_changes(CLOSED, MAIN)

    def test_wiki_compare_requires_complete_forward_problem_diff(self):
        api = self.api()
        diff = dict(status="ahead", behind_by=0, base_commit=dict(sha=CLOSED),
                    merge_base_commit=dict(sha=CLOSED), files=[dict(filename=PATH, status="added")])
        with patch.object(api, "metadata", return_value=diff):
            self.assertEqual(api.problem_changes(CLOSED, MAIN), {PATH})
            files = [dict(filename=p, status=s) for p, s in
                     [(PATH, "modified"), ("reductions/x.R2.lean", "added"), ("statements/y.lean", "added")]]
            with patch.dict(diff, files=files):
                self.assertEqual(api.problem_changes(CLOSED, MAIN), {f["filename"] for f in files})
            for changes in (dict(behind_by=1), dict(files=diff["files"]*300),
                            dict(files=[dict(filename=PATH, status="removed")]),
                            dict(files=[dict(filename=PATH, status="renamed")]),
                            dict(files=[dict(filename="proofs/../x.lean", status="added")]),
                            dict(files=[dict(filename="data/catalog.json", status="added")])):
                with patch.dict(diff, changes), self.assertRaises(ConfigError):
                    api.problem_changes(CLOSED, MAIN)
