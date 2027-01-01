"""Synthetic private round PRs. Never read credentials or contact GitHub."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.memory import archive_cli, shared
from lts_research.memory.archive_remote import ArchiveUnavailable, HISTORY, Remote, blob_id
from lts_research.config import ConfigError
from lts_research.ledger import canonical
from tests.test_shared import CFG, ROW, Source

AUTO = dict(CFG, autoPR=True, autoMerge=True)
TOPIC, MERGE, TREE = "a"*40, "b"*40, "c"*40


class Vault(Source):
    def __init__(self):
        super().__init__()
        self.identity = AUTO["id"]
        self.info = dict(id=self.identity, full_name=self.repo, private=True)
        self.parent = self.head(HISTORY)
        self.add(HISTORY, "README.md", b"# Index\n|---|---|---|---|---|---|---:|\n")
        self.proposals = self.puts = 0
        self.lost = False
        self.extra = {}
        self.conflict = False
        self.merged_tree = TREE

    def verify(self, identity):
        assert identity == self.identity

    def proposal(self, base, parent, branch, title, files):
        self.proposals += 1
        assert base == HISTORY and parent == self.parent
        self.trees[TOPIC] = self.trees[parent].copy()
        for path, data in files.items():
            self.trees[TOPIC][path] = blob_id(data)
            self.blobs[blob_id(data)] = data
        self.pr = dict(number=9, state="open", merged=False, draft=False, mergeable=True,
                       head=dict(repo=self.info.copy(), ref=branch, sha=TOPIC),
                       base=dict(repo=self.info.copy(), ref=base, sha=parent))
        return dict(pr=9, status="proposed", head=TOPIC)

    def tree(self, sha, *, full=False):
        result = super().tree(sha)
        if full:
            return {p: ("100644", v) for p, v in result.items()} | (self.extra if sha == TOPIC else {})
        return result

    def api(self, path, body=None, *, method=None):
        if path == "/pulls/9":
            return self.pr.copy()
        if path in ("/git/commits/"+TOPIC, "/git/commits/"+MERGE):
            sha = path.split("/")[-1]
            return dict(sha=sha, parents=[dict(sha=self.parent)],
                        tree=dict(sha=TREE if sha == TOPIC else self.merged_tree))
        assert path == "/pulls/9/merge" and method == "PUT"
        assert body == dict(merge_method="squash", sha=TOPIC)
        self.puts += 1
        if self.conflict:
            raise ArchiveUnavailable("rejected")
        self.pr.update(merged=True, state="closed", merge_commit_sha=MERGE)
        self.heads[HISTORY] = MERGE
        self.trees[MERGE] = self.trees[TOPIC].copy()
        if self.lost:
            raise ArchiveUnavailable("lost reply")
        return dict(merged=True, sha=MERGE)


class RoundMerge(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.root/".lts").mkdir()
        (self.root/"vault").mkdir()
        self.policy = self.root/".lts/shared.json"
        self.policy.write_bytes(canonical(AUTO))
        self.src = Vault()
        state = dict(id="fixture", target="alpha", revision="1"*40, start=1, end=8,
                     strategy="quick-wins", mode="focused")
        with closing(sqlite3.connect(self.root/"vault/sessions.sqlite")) as db, db:
            self.key = archive_cli.queue(db, AUTO, state, ROW, 100)

    def flush(self, merge=True):
        return archive_cli.pending(self.root, AUTO, self.src, self.key, merge=merge)

    def test_opt_in_and_idempotent_recovery_after_lost_response(self):
        self.assertEqual(self.flush(False)["status"], "proposed")
        self.assertEqual(self.src.puts, 0)
        self.src.lost = True
        receipt = self.flush()
        self.assertEqual(receipt, dict(status="archived", verified=True, parent=self.src.parent,
                                       head=TOPIC, merge=MERGE, synced=MERGE, pr=9))
        self.assertEqual(shared.history(self.root, AUTO, "alpha")["matches"][0]["outcome"], ROW["outcome"])
        self.assertEqual(self.flush(), receipt)
        self.assertEqual((self.src.proposals, self.src.puts), (1, 1))

    def test_refuse_changes_to_policy_repo_base_head_or_pr(self):
        for cfg in (CFG, dict(AUTO, id=8), dict(AUTO, autoMerge=1), dict(AUTO, autoPR=False)):
            self.policy.write_bytes(canonical(cfg))
            with self.assertRaises(ConfigError):
                self.flush()
        self.assertEqual(self.src.proposals, 0)
        self.policy.write_bytes(canonical(AUTO))
        self.flush(False)
        p = self.src.pr
        for obj, key, value in [(p["base"], "ref", "main"), (p["head"], "ref", "round/other"),
                                (p["head"]["repo"], "private", False), (p["base"]["repo"], "id", 99),
                                (p["head"], "sha", "d"*40), (p["base"], "sha", "e"*40),
                                (p, "draft", True), (p, "state", "closed"), (p, "mergeable", False),
                                (self.src.heads, HISTORY, "d"*40)]:
            with self.subTest(key=key), patch.dict(obj, {key: value}), self.assertRaises(ConfigError):
                self.flush()
        self.assertEqual(self.src.puts, 0)

    def test_refuse_modified_index_record_report_and_unrelated_changes(self):
        self.flush(False)
        for mode, path in [("100755", "script"), ("120000", "link"), ("100644", "README.md"),
                           ("100644", f"rounds/{self.key}/record.json"), ("100644", f"rounds/{self.key}/report.md")]:
            self.src.extra = {path: (mode, "d"*40)}
            with self.assertRaises(ConfigError):
                self.flush()
        self.assertEqual(self.src.puts, 0)

    def test_no_false_success_or_duplicate_when_sync_fails(self):
        with patch.object(shared, "sync", side_effect=ConfigError("offline")), self.assertRaises(ConfigError):
            self.flush()
        receipt = archive_cli.pending(self.root, AUTO)[0]["receipt"]
        self.assertEqual(receipt["status"], "merged")
        self.assertFalse(receipt["verified"])
        self.assertTrue(self.flush()["verified"])
        self.assertEqual((self.src.proposals, self.src.puts), (1, 1))

    def test_unconfirmed_put_and_unexpected_squash_do_not_verify(self):
        self.src.conflict = True
        with self.assertRaises(ConfigError):
            self.flush()
        self.src.conflict = False
        self.src.merged_tree = "f"*40
        with self.assertRaises(ConfigError):
            self.flush()
        self.assertEqual(archive_cli.pending(self.root, AUTO)[0]["receipt"]["status"], "proposed")

    def test_refresh_only_over_verified_rounds_without_force(self):
        self.flush(False)
        src = self.src
        base, new = "6"*40, "7"*40
        branch = "round/" + self.key
        src.heads[branch] = TOPIC
        src.heads[HISTORY] = base
        src.pr["mergeable"] = False
        src.trees[base] = src.trees[src.parent].copy()
        src.add(HISTORY, "README.md", src.blob(src.trees[base]["README.md"]) + b"prior row\n")

        def refresh():
            return archive_cli.pending(self.root, AUTO, src, self.key, merge=True, refresh=True)

        with patch.dict(src.pr["base"], sha="8"*40), self.assertRaisesRegex(ConfigError, "Unexpected old"):
            refresh()
        with self.assertRaisesRegex(ConfigError, "outside verified"):
            refresh()
        prior = dict(status="archived", verified=True, merge=base, parent=src.parent)
        with closing(sqlite3.connect(self.root/"vault/sessions.sqlite")) as db, db:
            db.execute("INSERT INTO archive_queue VALUES(?,?,?,?)", ("prior", AUTO["id"], b"{}", canonical(prior)))

        def create(parent, title, files, *, previous):
            self.assertEqual((parent, previous), (base, TOPIC))
            src.trees[new] = src.trees[base].copy()
            for path, data in files.items():
                src.trees[new][path] = blob_id(data)
                src.blobs[blob_id(data)] = data
            return new

        api = src.api

        def remote(path, body=None, *, method=None):
            if path == "/git/commits/"+new:
                return dict(sha=new, parents=[dict(sha=TOPIC), dict(sha=base)], tree=dict(sha=TREE))
            if path == "/git/refs/heads/"+branch:
                self.assertEqual((method, body), ("PATCH", dict(sha=new, force=False)))
                src.heads[branch] = src.pr["head"]["sha"] = new
                src.pr["base"]["sha"] = base
                src.pr["mergeable"] = True
                raise ArchiveUnavailable("lost update reply")
            if path == "/pulls/9/merge":
                self.assertEqual(body, dict(sha=new, merge_method="squash"))
                src.trees[MERGE] = src.trees[new]
                src.heads[HISTORY] = MERGE
                src.pr.update(merged=True, state="closed", merge_commit_sha=MERGE)
                return dict(merged=True, sha=MERGE)
            if path == "/git/commits/"+MERGE:
                return dict(sha=MERGE, parents=[dict(sha=base)], tree=dict(sha=TREE))
            return api(path, body, method=method)

        src.create_commit, src.api = create, remote
        with self.assertRaises(ArchiveUnavailable):
            refresh()
        stale = dict(src.pr, head=dict(src.pr["head"], sha=TOPIC))
        def delayed(path, *args, **kwargs):
            if path == "/pulls/9" and stale:
                reply = stale.copy()
                stale.clear()
                return reply
            return remote(path, *args, **kwargs)

        src.api = delayed
        with patch("lts_research.memory.archive_merge.sleep") as pause:
            self.assertTrue(refresh()["verified"])
            pause.assert_called_once_with(1)
        self.assertIn(b"prior row", src.blob(src.trees[MERGE]["README.md"]))
        self.assertEqual(self.flush()["previous"], TOPIC)

    def test_git_tree_includes_non_regular_paths(self):
        entries = [dict(path="folder", mode="040000", sha=TOPIC), dict(path="folder/x", mode="100755", sha=MERGE)]
        with patch.object(Remote, "api", return_value=dict(tree=entries, truncated=False)):
            self.assertEqual(Remote.__new__(Remote).tree(TOPIC, full=True), {"folder/x": ("100755", MERGE)})
