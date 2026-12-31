from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.lts.catalogue import build, from_snapshot
from lts_research.cli import parser
from lts_research.config import ConfigError, fingerprint
from tools.studies.discovery_bench import Fixture
from lts_research.ledger import canonical
from lts_research.research.prepare import prepare
from lts_research.project import initialize, settings
from lts_research.store import Store
from lts_research.lts.target_cli import read_snapshot
from lts_research.evaluation.target_fixture import demo
from lts_research.memory.vault import archive, target
from tools.studies.vault_bench import fixture


class Preparation(unittest.TestCase):
    def setUp(self):
        blocked = patch("lts_research.lts.discovery.PublicWiki", side_effect=AssertionError("Unexpected network"))
        blocked.start()
        self.addCleanup(blocked.stop)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"project"
        initialize(self.root, True)
        with Store(settings(self.root)) as db:
            self.run_data = db.bind({})
            self.quick = db.bind({"profileId": "quick-research"})
        self.snapshot = self.root/"workspace/pinned.json"
        self.snapshot.write_bytes(canonical(dict(snapshot=demo(), sha256=fingerprint(demo()))))
        self.key = "catalogue/alpha"
        self.history = self.root/"vault/history"
        self.index = self.root/"workspace/examples.sqlite"
        self.args = parser().parse_args(["--project", str(self.root), "research", "prepare", str(self.snapshot),
                                        self.key, "--assumptions", "0 < n", "--source-role", "scout"])
        graph, pin = read_snapshot(self.snapshot)
        self.item = fixture(12)
        self.item["target"] = target(graph.open(self.key), pin, self.args.assumptions)
        with archive(self.history, "vault", write=True) as db:
            self.ref = db.append(self.item, b"proof trace")

    def test_exact_or_revalidate_and_full(self):
        result = prepare(self.args, self.run_data)
        self.assertEqual(result["history"]["status"], "matched")
        self.assertEqual(result["history"]["checkpoint"]["first"], "boundary 196")
        self.assertNotIn("proof trace", str(result))
        self.assertNotIn("evidence", result["history"]["checkpoint"])
        self.args.full = True
        self.assertIn("evidence", prepare(self.args, self.run_data)["history"]["checkpoint"])
        self.args.assumptions = "0 ≤ n"
        changed = prepare(self.args, self.run_data)["history"]
        self.assertEqual(changed["changed"], ["assumptions"])
        self.assertNotIn("checkpoint", changed)

    def test_artifact_before_network(self):
        self.args.provider = "wiki-http"
        self.args.public_lemma = "Nat.Prime"
        with archive(self.history, "vault", write=True) as db:
            db.db.execute("DELETE FROM blobs")
        provider = Fixture()
        with self.assertRaises(ConfigError):
            prepare(self.args, self.run_data, provider)
        self.assertEqual(provider.calls, 0)

    def test_disabled_and_unauthorized_before_reads(self):
        self.args.source_role = "researcher"
        self.args.provider = "wiki-http"
        self.args.public_lemma = "Nat.Prime"
        with patch("lts_research.research.prepare.read_snapshot", side_effect=AssertionError):
            with self.assertRaises(ConfigError):
                prepare(self.args, self.quick)
            self.args.provider = self.args.public_lemma = None
            self.args.skill = "lean4/draft"
            with self.assertRaises(ConfigError):
                prepare(self.args, self.quick)
            self.args.role = "reviewer"
            self.args.skill = None
            with self.assertRaises(ConfigError):
                prepare(self.args, self.run_data)
        self.args.role = "researcher"
        self.quick["permissions"]["storage"] = "none"
        with patch("lts_research.research.prepare.archive", side_effect=AssertionError):
            self.assertEqual(prepare(self.args, self.quick)["history"]["status"], "disabled")

    def test_public_query_scoped(self):
        self.args.provider = "wiki-http"
        self.args.public_lemma = "Nat.Prime"
        provider = Fixture()
        with patch.object(provider, "read", wraps=provider.read) as read:
            result = prepare(self.args, self.run_data, provider)
            self.assertEqual(read.call_args.args[2], "Nat.Prime")
            self.assertNotIn("interior", str(read.call_args))
        self.assertFalse(result["public"]["verified"])
        self.assertEqual(result["public"]["revision"], provider.pin)
        self.args.revision = "other"
        with self.assertRaises(ConfigError):
            prepare(self.args, self.run_data, provider)

    def test_one_method_and_repeat_guard(self):
        self.args.case = self.root/"workspace/case.json"
        case = dict(route="Inspect  INTERIOR", rival="boundary", prediction="strict", test="at zero",
                    stop="fail", survives="positive")
        self.args.case.write_bytes(canonical(case))
        self.args.skill = "auto"
        plan = prepare(self.args, self.run_data)["experiment"]
        self.assertEqual(plan["status"], "new-evidence-required")
        self.assertEqual(plan["guide"]["skill"], "template/mathematical-research")
        with archive(self.history, "vault", write=True) as db:
            for i in range(7):
                other = fixture(i, step=1)
                other["target"] = self.item["target"]
                db.append(other, b"proof trace")
        older = prepare(self.args, self.run_data)
        self.assertTrue(older["history"]["more"])
        self.assertEqual(older["history"]["repeat"], self.ref)
        self.assertEqual(older["experiment"]["status"], "new-evidence-required")
        self.args.new_evidence = "New bound"
        self.assertEqual(prepare(self.args, self.run_data)["experiment"]["status"], "proposed")
        self.args.case.write_bytes(canonical(dict(case, unboundedValues="range")))
        plan = prepare(self.args, self.run_data)["experiment"]
        self.assertEqual(plan["guide"]["skill"], "template/finite-certificates")
        self.assertEqual(plan["active"], "boundary")

    def test_local_index_and_analogy(self):
        self.args.catalogue = self.index
        self.args.local_query = "demo"
        self.args.similar = "interior"
        build(self.index, from_snapshot(self.snapshot))
        with self.assertRaises(ConfigError):
            prepare(self.args, self.run_data)
        with archive(self.history, "vault", write=True) as db:
            self.other = db.append(fixture(18), b"proof trace")
            db.rebuild()
        result = prepare(self.args, self.run_data)
        self.assertTrue(result["history"]["analogies"])
        self.assertTrue(result["catalogue"])
        self.assertTrue(result["related"]["rows"])
        self.args.attempt = self.other
        self.assertEqual(prepare(self.args, self.run_data)["history"]["status"], "analogy")
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.index)) as db, db:
            db.execute("UPDATE docs SET data=? WHERE id=?", (canonical(dict(record={})), self.key))
        with self.assertRaises(ConfigError):
            prepare(self.args, self.run_data)

    def test_local_query_without_catalogue_never_starts_a_provider(self):
        self.args.catalogue = None
        self.args.source_role = "researcher"
        self.args.local_query = "demo"
        with patch("subprocess.Popen", side_effect=AssertionError):
            with self.assertRaises(ConfigError):
                prepare(self.args, self.quick)

    def test_mcp_keeps_visibility_and_explicit_expansion(self):
        self.args.provider = "wiki-mcp"
        self.args.public_lemma = "Nat.Prime"
        provider = Fixture()
        line = "#42 [proved] theorem Example (private)"
        data = canonical(dict(result=dict(content=[dict(type="text", text=line+"\n  long signature")])))
        with patch.object(provider, "read", return_value=data):
            summary = prepare(self.args, self.run_data, provider)["public"]
            self.assertEqual(summary["headings"], [line])
            self.assertNotIn("signature", str(summary))
            self.args.full = True
            result = prepare(self.args, self.run_data, provider)["public"]
            self.assertEqual(summary["digest"], result["digest"])
            self.assertIn("signature", str(result))
