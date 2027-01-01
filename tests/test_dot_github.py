import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.config import ConfigError
from lts_research.lts.dot_github import API, approved, client, Mailbox
from lts_research.lts.github_backoff import RateLimited
from lts_research.lts.problem_inventory import scoped_pairs
from lts_research.lts.verification import UPSTREAM
from test_public_github import permissions


class DotGithubTests(unittest.TestCase):
    def test_exact_paths_include_batches_and_require_all_files(self):
        pin, head = "a"*40, "b"*40
        path = "proofs/sample.R1.H1.lean"
        root = Path(self.enterContext(TemporaryDirectory()))
        (root/"workspace").mkdir()
        routes = []

        def read(url):
            self.assertTrue(approved(url), url)
            routes.append(url)
            if "/search/issues?" in url:
                return json.dumps(dict(total_count=1, incomplete_results=False,
                                       items=[dict(number=1, pull_request=dict(url=f"{API}repos/{UPSTREAM}/pulls/1"))]))
            if url.endswith("/pulls/1"):
                return json.dumps(dict(number=1, merged=False, state="open", changed_files=2, user=dict(login="example"),
                                       base=dict(sha=pin, ref="main", repo=dict(full_name=UPSTREAM)),
                                       head=dict(sha=head)))
            if "/pulls/1/files?" in url:
                return json.dumps(files)
            return json.dumps(dict(object=dict(sha=pin)))

        files = [dict(filename="notes.md", status="added"),
                 dict(filename=path, status="renamed", previous_filename="proofs/old.lean")]
        with patch.object(Mailbox, "__init__", return_value=None), patch.object(Mailbox, "read", side_effect=read):
            repo = client(root, permissions(), root)
            self.assertEqual(repo.revision(), pin)
            result = scoped_pairs(repo, path)
            self.assertEqual(result[0][0]["author"], "example")
            self.assertEqual(result[0][1][1], files[1])
            self.assertEqual(sum(u.endswith("/pulls/1") for u in routes), 2)
            (root/"workspace/public-pr-v1.sqlite").unlink()
            files.pop()
            repo = client(root, permissions(), root)
            with self.assertRaisesRegex(ConfigError, "Missing PR file page"):
                scoped_pairs(repo, path)

    def test_source_uses_connector_header_contract_and_pinned_raw_url(self):
        pin = "a"*40
        root = Path(self.enterContext(TemporaryDirectory()))
        (root/"workspace").mkdir()
        with patch.object(Mailbox, "__init__", return_value=None), patch.object(Mailbox, "read", return_value="source") as read:
            repo = client(root, permissions(), root)
            self.assertEqual(repo.source(pin, "data/catalog.json"), "source")
            read.assert_called_once_with(f"https://raw.githubusercontent.com/{UPSTREAM}/{pin}/data/catalog.json")

    def test_compare_accepts_only_pinned_sha_pairs(self):
        older, newer = "a"*40, "b"*40
        root = Path(self.enterContext(TemporaryDirectory()))
        (root/"workspace").mkdir()
        url = f"{API}repos/{UPSTREAM}/compare/{older}...{newer}?per_page=1"
        path = "proofs/other.R1.H1.lean"

        def read(candidate):
            self.assertEqual(candidate, url)
            self.assertTrue(approved(candidate))
            return json.dumps(dict(status="ahead", behind_by=0, base_commit=dict(sha=older),
                                   merge_base_commit=dict(sha=older),
                                   files=[dict(filename=path, status="added")]))

        with patch.object(Mailbox, "__init__", return_value=None), patch.object(Mailbox, "read", side_effect=read):
            repo = client(root, permissions(), root)
            self.assertEqual(repo.problem_changes(older, newer), {path})
        for denied in (url.replace("...", ".."), url.replace("...", "/../"),
                       url.replace(older, "main"), url.replace(older, "%2e%2e"),
                       url.replace(UPSTREAM, "example-owner/private-vault"),
                       url+"&token=bad"):
            self.assertFalse(approved(denied), denied)

    def test_capped_comparison_uses_exact_historical_git_only_when_opted_in(self):
        older, newer = "a"*40, "b"*40
        root = Path(self.enterContext(TemporaryDirectory()))
        (root/"workspace").mkdir()
        url = f"{API}repos/{UPSTREAM}/compare/{older}...{newer}?per_page=1"
        def read(candidate):
            self.assertEqual(candidate, url)
            return json.dumps(dict(status="ahead", behind_by=0, base_commit=dict(sha=older),
                merge_base_commit=dict(sha=older), files=[dict(filename=f"proofs/p{i}.lean", status="added")
                                                        for i in range(300)]))
        path = "reductions/example.R1.lean"
        unchanged = ("100644", "blob", "c"*40)
        before = {path: unchanged}
        after = {path: ("100644", "blob", "d"*40), "proofs/new.lean": unchanged}
        with patch.object(Mailbox, "__init__", return_value=None), patch.object(Mailbox, "read", side_effect=read):
            repo = client(root, permissions(), root, use_git_cache=True)
            with patch.object(repo.source_cache, "sync_comparison") as sync, patch.object(
                    repo.source_cache, "comparison_tree", side_effect=[before, after]), patch.object(
                    repo, "tree", side_effect=AssertionError("Unexpected large tree API")):
                self.assertEqual(repo.problem_changes(older,newer), {path,"proofs/new.lean"})
                self.assertEqual([x.args for x in sync.call_args_list], [(older,), (newer,)])
            with patch.object(repo.source_cache, "sync_comparison", side_effect=ConfigError("fetch unavailable")) as sync, patch.object(
                    repo, "tree", side_effect=AssertionError("Unexpected alternate route")):
                with self.assertRaisesRegex(ConfigError, "fetch unavailable"):
                    repo.problem_changes(older,newer)
                sync.assert_called_once_with(older)
            for malformed in ({path: ("120000","blob","d"*40)},
                              {path: ("100755","blob","d"*40)},
                              {path: unchanged,"other":("160000","commit","d"*40)}):
                with patch.object(repo.source_cache, "sync_comparison"), patch.object(
                        repo.source_cache, "comparison_tree", side_effect=[before, malformed]):
                    with self.assertRaisesRegex(ConfigError, "Nonregular"):
                        repo.problem_changes(older,newer)
            repo = client(root, permissions(), root, use_git_cache=False)
            with patch.object(repo.source_cache, "sync_comparison") as sync, patch.object(
                    repo, "tree", side_effect=[{path:"c"*40},{path:"d"*40}]):
                self.assertEqual(repo.problem_changes(older,newer), {path})
                sync.assert_not_called()

    def test_opt_in_git_fetch_uses_only_the_live_connector_pin_once(self):
        pin = "a"*40
        root = Path(self.enterContext(TemporaryDirectory()))
        (root/"workspace").mkdir()
        with patch.object(Mailbox, "__init__", return_value=None), patch.object(
                Mailbox, "read", return_value=json.dumps(dict(object=dict(sha=pin)))):
            repo = client(root, permissions(), root, use_git_cache=True)
            with patch.object(repo, "_tree", return_value={}), patch.object(
                    repo.source_cache, "pinned", return_value=False), patch.object(repo.source_cache, "sync") as sync:
                self.assertEqual(repo.revision(), pin)
                repo.tree("b"*40)
                sync.assert_not_called()
                repo.tree(pin)
                repo.tree(pin)
                sync.assert_called_once_with(pin, exact=True, tree_only=True)

    def test_no_private_credentials_redirection_or_write_routes(self):
        for url in (API+"user", API+"repos/example-owner/private-vault/git/refs/heads/main",
                    API+f"repos/{UPSTREAM}/issues", API+"graphql",
                    "https://evil.invalid/"+UPSTREAM,
                    "https://raw.githubusercontent.com/"+UPSTREAM+"/"+("1"*40)+"/%2e%2e/file",
                    API+f"repos/{UPSTREAM}/pulls/1?token=bad"):
            self.assertFalse(approved(url), url)

    def test_missing_response_and_rate_limit_fail_closed(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        with self.assertRaisesRegex(ConfigError, "Missing or oversized"):
            Mailbox(root, timeout=0).read(API+f"repos/{UPSTREAM}/pulls/1")
        self.assertEqual(list(root.iterdir()), [])
        def respond(_):
            request = next(root.glob("*.request"))
            request.with_suffix(".reply").write_text(
                json.dumps(dict(id=request.stem, status="rate-limited", retryUntil=700)))
        with patch("lts_research.lts.dot_github.sleep", side_effect=respond):
            with self.assertRaises(RateLimited) as exc:
                Mailbox(root).read(API+f"repos/{UPSTREAM}/pulls/1")
            self.assertEqual(exc.exception.until, 700)

    def test_explicit_extra_does_not_guess_a_catalogue_root(self):
        from lts_research.lts.collection_targets import exact_extra_catalogue, locate
        root = "example-math"
        target = f"extra/{root}/R1/H2"
        known, extras, commit = exact_extra_catalogue(target, "a"*40, {f"statements/{root}.lean": "b"*40})
        self.assertEqual(locate(target, known, extras), (root, root+".R1.H2"))
        self.assertIsNone(commit)
        with self.assertRaisesRegex(ConfigError, "Missing or ambiguous"):
            exact_extra_catalogue(target, "a"*40, {"statements/sibling.lean": "b"*40})
