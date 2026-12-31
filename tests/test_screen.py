import unittest

from lts_research.config import ConfigError
from lts_research.lts.github_evidence import refresh_inventory
from lts_research.ledger import canonical
from lts_research.lts.screen import evaluate, record
from lts_research.lts.target_cli import read_snapshot
from lts_research.memory.vault import archive
from tests import test_native


def row(**overrides):
    return dict(number=4, baseSha="a"*40, filesBase="a"*40, head="b"*40, filesHead="b"*40, changed=1, base="main", state="open",
                files=[dict(filename="proofs/alpha.lean", status="added")]) | overrides


class Screening(unittest.TestCase):
    def setUp(self):
        f = self.f = test_native.Native()
        f.setUp()
        self.addCleanup(f.doCleanups)
        from lts_research.config import fingerprint
        from lts_research.evaluation.target_fixture import document, record as fixture
        doc = document([fixture("catalogue/alpha", revision="a"*40)]) | dict(revision="a"*40)
        f.snapshot.write_bytes(canonical(dict(snapshot=doc, sha256=fingerprint(doc))))
        self.graph, self.pin = read_snapshot(f.snapshot)
        f.inventory.update(revision=self.graph.revision, snapshot=self.pin)
        f.screen.write_bytes(canonical(f.inventory))
        self.e = dict(f.inventory, total=1, pulls=[row()])
        self.key = f.start["target"]

    def evaluate(self):
        return evaluate(self.graph, self.key, self.pin, self.e)

    def test_reuse_strategy_requires_evidence_even_without_a_ranking_hint(self):
        result = evaluate(self.graph, self.key, self.pin, self.f.inventory, strategy="reuse-close")
        self.assertIn("missing-reuse-context", result["reasons"])

    def test_exact_filename_and_history(self):
        self.assertEqual(self.evaluate()["matches"], [4])
        change = self.e["pulls"][0]["files"][0]
        change["status"] = "removed"
        self.assertTrue(self.evaluate()["eligible"])
        change.update(status="renamed", previous_filename="proofs/old.lean")
        self.assertFalse(self.evaluate()["eligible"])
        change["filename"] = "proofs/alpha.R1.H1.lean"
        self.assertTrue(self.evaluate()["eligible"])
        self.e["pulls"] = [row(base="batch", state="closed")]
        self.assertEqual(self.evaluate()["reasons"], ["review-history"])

    def test_missing_stale_and_conflicting_evidence(self):
        for r in [row(changed=2), row(filesHead="c"*40), row(files=[])]:
            self.e["pulls"] = [r]
            self.assertIn("stale-or-incomplete-files", self.evaluate()["reasons"])
        self.e.update(total=0, pulls=[])
        self.e["coverage"]["batches"] = False
        self.assertFalse(self.evaluate()["eligible"])
        self.e["path"] = "proofs/other.lean"
        with self.assertRaises(ConfigError):
            self.evaluate()

    def test_namespaces_and_bound_definitions(self):
        r = self.graph.open(self.key)
        target = dict(id=r["declaration"], revision=r["revision"], signature=r["statement"],
                      namespace="Examples", imports=["Data"], dependencies=["Data.f"],
                      assumptions=[], definitions=r["definitions"], status="open")
        source = target | dict(id="Examples.proved", status="proved")
        self.e.update(pulls=[], total=0, reuse=dict(source=source, target=target))
        self.assertTrue(self.evaluate()["eligible"])
        for key in ("namespace", "definitions", "signature", "imports", "dependencies", "assumptions"):
            source[key] = ["Other"] if isinstance(target[key], list) else "Other"
            self.assertIn(key, self.evaluate()["differences"])
            source[key] = target[key]
        target["id"] = "Unrelated"
        self.assertIn("target", self.evaluate()["differences"])

    def test_rejection_archive_and_preflight(self):
        f = self.f
        f.begin()
        f.call("close", session=f.sid, usage=None, balance=60)
        f.screen.write_bytes(canonical(self.e))
        with self.assertRaisesRegex(ConfigError, "screen"):
            f.call("start", **f.start)
        result = self.evaluate()
        run = f.db.bind({})
        def save():
            return record(f.root, run, self.graph, self.key, self.pin, result)
        ref = save()
        self.assertEqual(ref, save())
        with archive(f.root/"vault/history", "vault-read") as db:
            self.assertEqual(db.checkpoint()[0], 1)
            self.assertEqual(db.read(ref)["facts"]["level"], "none")
            self.assertNotIn("filesHead", db.blob(db.read(ref)["artifact"]).decode())

    def test_incomplete_snapshot_rejection_is_recoverable(self):
        from lts_research.config import fingerprint
        from lts_research.lts.targets import Graph
        doc = dict(v=1, revision=self.graph.revision, pageCount=2,
                   pages=[dict(number=1, rows=[self.graph.rows[self.key]])])
        graph, pin = Graph(doc), fingerprint(doc)
        result = evaluate(graph, self.key, pin, self.e | dict(snapshot=pin))
        self.assertIn("missing-page", result["reasons"])
        with self.assertRaises(ConfigError):
            graph.open(self.key)
        ref = record(self.f.root, self.f.db.bind({}), graph, self.key, pin, result)
        with archive(self.f.root/"vault/history", "vault-read") as db:
            self.assertIn("missing-page", db.read(ref)["facts"]["observedBreak"])
            self.assertEqual(db.read(ref)["target"]["snapshot"], pin)

    def test_opt_in_paged_reads_and_drift(self):
        perms = dict(network=True, providers={"github-evidence": "eligible"},
                     roles={"lead": dict(operations={"verification.read": {"primary": "github-evidence"}})})
        calls = []
        def read(path):
            calls.append(path)
            if path.startswith("git/"):
                return canonical(dict(object=dict(sha=self.e["revision"])))
            if "/files?" in path:
                if path.endswith("page=2"):
                    return canonical(row()["files"])
                return canonical([dict(filename=str(n), status="added") for n in range(100)])
            return canonical(dict(number=4, head=dict(sha="b"*40), changed_files=101, state="open",
                                  base=dict(sha="a"*40, repo=dict(full_name=self.e["repository"]), ref="main"), merged=False))
        with self.assertRaises(ConfigError):
            refresh_inventory(perms | dict(network=False), self.e, read)
        self.assertFalse(calls)
        refresh_inventory(perms, self.e, read)
        self.assertEqual(len(calls), 6)
        self.assertEqual(self.evaluate()["reasons"], ["duplicate"])
        self.e["pulls"][0]["head"] = "c"*40
        with self.assertRaises(ConfigError):
            refresh_inventory(perms, self.e, read)
