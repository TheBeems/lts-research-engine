from tests.config_fixture import set_archive
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lts_research.memory import archive_cli, shared
from lts_research.memory.archive_remote import Remote, blob_id
from lts_research.config import ConfigError
from lts_research.ledger import canonical, digest

CFG = dict(repo="example/lts-research-vault", id=7, autoPR=False)
P = dict(network=True, storage="vault", providers={"github-evidence": "eligible"})
ROW = dict(method="sieve", outcome="partial", failure="index", next="check zero", lemmas=["Nat.add"])
PATH = "rounds/q/record.json"


class Source:
    def __init__(self):
        self.repo = CFG["repo"]
        self.heads = {"main": "1"*40, "research-vault": "2"*40}
        self.trees = {v: {} for v in self.heads.values()}
        self.blobs = {}
        self.reads = 0

    def add(self, branch, path, raw):
        sha = blob_id(raw)
        self.trees[self.heads[branch]][path] = sha
        self.blobs[sha] = raw

    def tree(self, head):
        return self.trees[head]

    def head(self, branch):
        return self.heads[branch]

    def blob(self, sha, limit=524288):
        self.reads += 1
        return self.blobs[sha]

    def proposal(self, base, parent, branch, title, files):
        self.files = files
        return dict(pr=2, status="proposed")


class Shared(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root/"vault").mkdir()
        (self.root/".lts").mkdir()
        self.src = Source()
        self.raw = canonical(dict(ROW, id="q", target="alpha.R1, beta", tokens=None))
        self.src.add("research-vault", PATH, self.raw)

    def sync(self):
        return shared.sync(self.root, CFG, self.src)

    def test_reader_sees_last_commit_during_large_refresh(self):
        self.sync()
        self.src.heads["research-vault"] = "3"*40
        self.src.trees["3"*40] = {}
        for i in range(8):
            self.src.add("research-vault", f"rounds/{i}/record.json",
                         canonical(dict(ROW, id=str(i), target="new", method="x"*400000)))
        fetch = self.src.blob

        def read_while_writing(sha):
            if self.src.reads == 8:
                with closing(shared.cache(self.root, CFG)) as reader:
                    reader.execute("PRAGMA busy_timeout=0")
                    self.assertEqual(reader.execute("SELECT path FROM records").fetchall(), [(PATH,)])
            return fetch(sha)

        with patch.object(self.src, "blob", read_while_writing):
            self.assertEqual(self.sync()["records"], 8)
        self.assertEqual(self.src.reads, 9)

    def test_optional_notes_are_scoped_bounded_and_invalidated(self):
        from lts_research.research import notes
        self.src.add("research-vault", "rounds/q/results.md",
                     b"See [proof](../other/H2.md) [bad](../../secret/H2.md)")
        self.src.add("research-vault", "rounds/other/H2.md", b"Threshold 9876. " + b"a"*500)
        self.src.add("research-vault", "rounds/secret/H2.md", b"hidden")
        self.sync()
        before = shared.history(self.root, CFG, "alpha")
        with self.assertRaises(ConfigError):
            notes.search(self.root, CFG, "alpha", "9876")
        self.assertEqual(notes.index(self.root, CFG, "alpha", self.src)["files"], 3)
        hit = notes.search(self.root, CFG, "extra/alpha/R1/H2", "9876")
        self.assertEqual(hit["matches"][0]["path"], "rounds/other/H2.md")
        self.assertLessEqual(len(hit["matches"][0]["excerpt"]), 320)
        self.assertFalse(hit["verified"])
        for phrase in ("hidden", '9876" OR "missing'):
            self.assertFalse(notes.search(self.root, CFG, "alpha", phrase)["matches"])
        self.assertEqual(before, shared.history(self.root, CFG, "alpha"))
        with self.assertRaises(ConfigError):
            notes.search(self.root, CFG, "beta", "9876")
        self.src.heads["research-vault"] = "9"*40
        self.src.trees["9"*40] = {}
        self.sync()
        with self.assertRaises(ConfigError):
            notes.search(self.root, CFG, "alpha", "9876")

    def test_only_exact_merged_parent_can_surface_open_leaves(self):
        from lts_research.research.continuations import followups
        from lts_research.evaluation.sample import document, record
        from lts_research.lts.targets import Graph
        path = "reductions/alpha.R1.lean"
        self.src.add("main", "evidence/reductions/alpha.R1/archive.json",
                     canonical(dict(path=path, sha256="a"*64, status="reviewed")))
        self.sync()
        parent = "extra/alpha/R1"
        root = record("extra/alpha", children=[parent, "extra/alpha/R2"])
        branch = record(parent, "reduced", children=[parent+"/H1", parent+"/H2"], parent=root)
        leaf = record(parent+"/H1", parent=branch)
        sibling = record(parent+"/H2", "proved", parent=branch)
        alt = record("extra/alpha/R2", parent=root)
        graph = Graph(document([root, branch, leaf, sibling, alt]))
        item = dict(target=parent, repository="lefttosolve2/open-math-agents",
                    owner="example", pr=12, head="b"*40, merge="c"*40,
                    path=path, mainSha256="a"*64, base="main", state="merged")
        def run(**changes):
            data = dict(snapshot="p", revision=graph.revision, merges=[dict(item, **changes)])
            return followups(self.root, CFG, graph, "p", data, "example")
        result = run()
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["candidates"][0]["target"], leaf["id"])
        self.assertEqual(result["candidates"][0]["remainingSiblings"], [])
        self.assertFalse(result["publicAuthorized"])
        for change in (dict(state="accepted"), dict(mainSha256="b"*64), dict(owner="other"),
                       dict(path="reductions/alpha.R2.lean")):
            with self.assertRaises(ConfigError):
                run(**change)
        graph.replace(record(parent+"/H2", parent=branch))
        self.assertTrue(all(c["remainingSiblings"] for c in run()["candidates"]))
        graph.replace(record("extra/alpha", "refuted", children=root["children"]))
        self.assertEqual(run()["total"], 0)

    def test_nested_target_stays_with_its_problem(self):
        self.src.add("research-vault", PATH, canonical(dict(ROW, id="q", target="catalogue/alpha/R1")))
        self.src.add("main", "evidence/reductions/alpha.R1/archive.json",
                     canonical(dict(path="reductions/alpha.R1.lean", sha256="a"*64, status="historical")))
        self.sync()
        for target in ("catalogue/alpha", "catalogue/alpha/R1/H2", "extra/alpha/R2", "alpha.R1.lean"):
            self.assertEqual(len(shared.history(self.root, CFG, target)["matches"]), 2)
        self.assertFalse(shared.history(self.root, CFG, "catalogue/beta/R1")["matches"])

    def test_incremental_and_transaction(self):
        self.assertEqual(self.sync()["fetched"], 1)
        self.assertEqual(self.sync()["fetched"], 0)
        self.assertEqual(self.src.reads, 1)
        self.src.heads["research-vault"] = "3"*40
        self.src.trees["3"*40] = {}
        self.src.add("research-vault", PATH, canonical(dict(ROW, id="q", target="other")))
        self.src.heads["main"] = "4"*40
        self.src.trees["4"*40] = {}
        path = "evidence/reductions/example.R1/archive.json"
        self.src.add("main", path, b'{}')
        with self.assertRaises((ConfigError, KeyError)):
            self.sync()
        for target in ("extra/alpha", "proofs/beta.R3.H1.lean"):
            hit = shared.history(self.root, CFG, target)
            self.assertEqual(hit["matches"][0]["status"], "revalidate")
            self.assertFalse(hit["verified"])
        self.assertIsNone(shared.insights(self.root, CFG)["observations"][0]["tokens"])
        self.assertIsNone(shared.insights(self.root, CFG)["byMethod"][0]["totalTokens"])
        self.src.trees["4"*40] = {}
        self.assertEqual(self.sync()["fetched"], 1)
        self.assertFalse(shared.history(self.root, CFG, "alpha")["matches"])
        self.src.heads["research-vault"] = "5"*40
        self.src.trees["5"*40] = {}
        self.assertEqual(self.sync()["removed"], 1)

    def test_disabled_and_stale(self):
        with patch.object(shared, "Remote") as client:
            self.assertIsNone(shared.brief(self.root, P, "alpha"))
            set_archive(self.root, CFG)
            self.sync()
            self.assertIsNone(shared.brief(self.root, dict(P, storage="none"), "alpha"))
            for override in (dict(storage="vault-read"), dict(network=False), dict(providers={})):
                report = shared.brief(self.root, P | override, "alpha")
                self.assertEqual(report["status"], "stale")
            client.assert_not_called()
            client.side_effect = ConfigError("offline")
            self.assertTrue(shared.brief(self.root, P, "alpha")["matches"])
        with self.assertRaises(ConfigError):
            shared.redact(dict(ROW, outcome="lease=example"))
        with self.assertRaises(ConfigError):
            shared.redact(dict(ROW, failure="github_pat_example"))
        with self.assertRaises(ConfigError):
            shared.redact(dict(ROW, raw="private"))

    def test_remote_boundary(self):
        with patch.object(Remote, "api", return_value=dict(full_name=CFG["repo"], private=False)):
            with self.assertRaises(ConfigError):
                Remote(CFG["repo"])
        with patch.object(Remote, "api", return_value=dict(truncated=True)):
            with self.assertRaises(ConfigError):
                Remote.tree(Remote.__new__(Remote), "1"*40)
        with patch.object(Remote, "api", return_value=dict(full_name=CFG["repo"], private=True,
                                                         visibility="private", default_branch="main", id=9)):
            with self.assertRaises(ConfigError):
                Remote(CFG["repo"], 7)
        with self.assertRaises(ConfigError):
            Remote("example/other")

    def test_reconcile_lost_response_without_a_second_pr(self):
        source = Remote.__new__(Remote)
        source.repo = CFG["repo"]
        sha = "a"*40
        files = {"rounds/q/record.json": self.raw}
        pr = dict(head=dict(sha=sha, repo=dict(full_name=source.repo)),
                  number=2, base=dict(ref="research-vault"), state="open")
        def replay(path):
            if path.startswith("/git/matching-refs/"):
                return [dict(ref="refs/heads/round/q", object=dict(sha=sha))]
            if path.startswith("/pulls?"):
                return [pr]
            if path.startswith("/git/commits/"):
                return dict(parents=[dict(sha="b"*40)])
            tree = [dict(mode="100644", path=PATH, sha=blob_id(self.raw))] if sha in path else []
            return dict(truncated=False, tree=tree)
        source.api = replay
        args = ("research-vault", "b"*40, "round/q", "archive")
        self.assertEqual(source.proposal(*args, files)["pr"], 2)
        with self.assertRaises(ConfigError):
            source.proposal(*args, {PATH: b"another round"})

    def test_new_private_proposal(self):
        source = Remote.__new__(Remote)
        source.repo = CFG["repo"]
        parent, sha = "1"*40, "2"*40
        pr = dict(head=dict(sha=sha, repo=dict(full_name=source.repo)),
                  number=9, base=dict(ref="research-vault"), state="open")
        with patch.object(source, "api", side_effect=[
                [], [], dict(ref="refs/heads/research-vault", object=dict(sha=parent)),
                dict(tree=dict(sha="3"*40)), dict(sha="4"*40), dict(sha=sha), {}, pr]) as api:
            result = source.proposal("research-vault", parent, "round/q", "archive", {PATH: self.raw})
            self.assertEqual(result["pr"], 9)
            self.assertEqual(api.call_args_list[4].args[1]["base_tree"], "3"*40)
            self.assertEqual(api.call_args_list[-1].args[1]["base"], "research-vault")

    def test_gate_requires_correct_merge_and_bytes(self):
        path = "reductions/example.R1.lean"
        body = b"def H1 : Prop := P\ndef H2 : Prop := Q\ntheorem main : H1 -> H2 -> P := by intro h _; exact h\n"
        file = self.root/"example.lean"
        file.write_bytes(body)
        evidence = self.root/"meta.json"
        evidence.write_bytes(canonical(dict(path=path, sha256=digest(body), revision="7"*40, author="a",
                                             reviewer="b", review="approved", scope="example", verification="static")))
        args = SimpleNamespace(action="stage", path=path, file=file, evidence=evidence, pr=2)
        for index in ("contributions/README.md", "solutions/README.md"):
            self.src.add("main", index, b"# Test\n")
        archive_cli.contribution(self.src, args)
        self.assertNotIn("solutions/README.md", self.src.files)
        args.action = "gate"
        with self.assertRaises(ConfigError):
            archive_cli.contribution(self.src, args)
        for k, v in self.src.files.items():
            self.src.add("main", k, v)
        self.src.trees["3"*40] = {}
        pr = dict(merged=True, merge_commit_sha="1"*40, base=dict(ref="main", repo=dict(full_name=CFG["repo"])))
        self.src.api = lambda k: pr if k.startswith("/pulls/") else dict(parents=[dict(sha="3"*40)])
        self.assertFalse(archive_cli.contribution(self.src, args)["publicAuthorized"])
        self.src.add("main", "evidence/other/archive.json", b"unrelated")
        with self.assertRaises(ConfigError):
            archive_cli.contribution(self.src, args)
        del self.src.trees["1"*40]["evidence/other/archive.json"]
        pr["merged"] = False
        with self.assertRaises(ConfigError):
            archive_cli.contribution(self.src, args)
        file.write_bytes(body + b"\n")
        with self.assertRaises(ConfigError):
            archive_cli.contribution(self.src, args)
        file.write_bytes(body)
        meta = "evidence/reductions/example.R1/archive.json"
        self.src.add("main", meta, canonical(dict(status="historical")))
        with self.assertRaises(ConfigError):
            archive_cli.contribution(self.src, args)

    def test_summary_excludes_private_state_and_reconciles(self):
        state = dict(id="synthetic", target="alpha", revision="4"*40, mode="quick", strategy="quick-wins",
                     start=12, end=48, raw="private", lead="secret")
        row = shared.checkpoint(state, ROW, None)
        long_target = "catalogue/alpha" + "/R1"*700
        compact = shared.checkpoint(dict(state, target=long_target), None, None)
        self.assertEqual(compact["target"], "sha256-" + digest(long_target.encode()))
        self.assertNotIn(b"secret", canonical(row))
        self.assertIsNone(row["tokens"])
        self.assertEqual(shared.submit_round(self.src, row)["pr"], 2)
        for path, body in self.src.files.items():
            self.src.add("research-vault", path, body)
        self.assertEqual(shared.submit_round(self.src, row)["status"], "archived")
        with self.assertRaises(ConfigError):
            shared.submit_round(self.src, dict(row, outcome="changed"))
