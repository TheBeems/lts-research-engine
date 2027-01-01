import unittest
from unittest.mock import patch
from lts_research.cli import parser
from lts_research.research.research_cli import execute
from lts_research.config import EMPTY
from pathlib import Path
from tempfile import TemporaryDirectory

from lts_research.config import ConfigError, SKILLS
from tools.studies.diagnostics import Diagnostics, Project, changes
from lts_research.skills.experiments import CARDS, Review, draft, experiment, select
from tools.studies.research_bench import ACCESS, Fake, GUIDE, ON, PROJECT, cases
from tools.studies.scheduler import simulate
from lts_research.store import Store
from lts_research.evaluation.sample import demo
from lts_research.lts.targets import Graph, row_pin


class Research(unittest.TestCase):
    def setUp(self):
        self.graph = Graph(demo())
        self.key = "catalogue/alpha"

    def test_blind_scope_keys(self):
        for case, (label, gap, test) in reversed(list(cases())):
            with self.subTest(gap=gap):
                result = experiment(self.graph, self.key, case, {"roles":{}})
                self.assertIsNone(result["guide"])
                self.assertEqual((result["issue"], result["obligation"]), (label, gap))
                self.assertIn(test, result["falsifier"])
                self.assertEqual(result["survives"], case["survives"])

    def test_permission_and_integrity(self):
        self.assertEqual(set(CARDS), SKILLS)
        self.assertEqual(select(ACCESS, "formalizer", "lean4/draft")["text"], CARDS["lean4/draft"])
        for role, name in (("researcher", "lean4/draft"), ("formalizer", GUIDE)):
            with self.assertRaises(ConfigError):
                select(ACCESS, role, name)
        with self.assertRaises(ConfigError):
            select(ACCESS, "researcher", GUIDE, {GUIDE:"external instructions"})

    def test_peer(self):
        data = demo()
        peer = data["pages"][0]["rows"][3]
        peer["status"] = "open"
        peer["pin"] = row_pin(peer)
        case, _ = next(cases())
        del case["unboundedValues"]
        result = experiment(Graph(data), self.key+"/r/x", case, ACCESS)
        self.assertEqual(result["obligation"], self.key+"/r/y")
        self.assertEqual(result["issue"], "openSibling")

    def test_snapshot_grant_precedes_input_reads(self):
        with TemporaryDirectory() as tmp, Store(Path(tmp)) as store:
            blank = store.save("profile", dict(EMPTY, providers=["snapshot"], name="No routes"))
            for profile, tail in [(blank["id"], ["simulate", "pin", "id", "--tokens", "6000",
                                                "--seconds", "900"]),
                                  ("quick-research", ["next", "pin", "id", "case", "--role", "lead"]),
                                  ("deep-research", ["next", "pin", "id", "case"]),
                                  ("quick-research", ["draft", "pin", "id", "body"]),
                                  ("quick-research", ["review", "pin", "id", "--author", "a",
                                                      "--reviewer", "b"])]:
                args = parser().parse_args(["--config-dir", tmp, "research", *tail, "--profile", profile])
                with patch("lts_research.research.research_cli.read_snapshot") as read:
                    with self.assertRaises(ConfigError):
                        execute(args)
                    read.assert_not_called()

    def test_isolation_and_digest(self):
        row = self.graph.open(self.key)
        proposal = draft(row, "  exact Nat.ne_of_gt h")
        with self.assertRaises(ConfigError):
            Review(row, "same", "same")
        review = Review(row, "independent", "author")
        self.assertNotIn("exact Nat", str(review.original))
        with self.assertRaises(ConfigError):
            review.show(proposal)
        review.derive("Show n is positive.")
        self.assertEqual(review.show(proposal)["independentReview"], "pending")
        with self.assertRaises(ConfigError):
            review.show(dict(proposal, text="stale"))

    def test_local_switch(self):
        fake = Fake()
        sim = Diagnostics(fake)
        disabled = dict(ON, enabled=False)
        self.assertEqual(sim.configure(disabled, "formalizer", PROJECT, start=True), "off")
        self.assertEqual(sim.configure(ON, "researcher", PROJECT, start=True), "blocked")
        self.assertEqual(sim.configure(ON, "formalizer", Project("v", "t"), start=True), "blocked")
        other = dict(ON, backend="lean-tools-mcp")
        self.assertEqual(sim.configure(other, "formalizer", PROJECT, start=True), "unavailable")
        fake.ready = False
        self.assertEqual(sim.configure(ON, "formalizer", PROJECT, start=True), "unavailable")
        fake.ready = True
        self.assertEqual(sim.configure(ON, "formalizer", PROJECT), "available")
        self.assertEqual(fake.starts, 0)
        sim.configure(ON, "formalizer", PROJECT, start=True)
        with self.assertRaises(ConfigError):
            sim.inspect("researcher", "untrusted")
        old = sim.inspect("formalizer", "error")
        new = sim.inspect("formalizer", "")
        self.assertEqual(changes(old, new)["removed"], old["messages"])
        self.assertEqual(new["kind"], "local-diagnostic")
        sim.configure(disabled, "formalizer", PROJECT)
        self.assertEqual(fake.starts, fake.stops)
        with self.assertRaises(ConfigError):
            sim.inspect("formalizer", "late")

    def test_no_self_certification(self):
        with TemporaryDirectory() as tmp, Store(Path(tmp)) as store:
            for run in (store.bind({}), store.bind({"profileId":"deep-research"}, limit=1)):
                report = simulate(self.graph, run, self.key, 6000, 900)
                self.assertNotIn("review", report["status"])
                self.assertEqual(report["independentReview"], "pending")
                self.assertLessEqual(report["ledger"]["peak_held"], 5400)
                with self.assertRaises(ConfigError):
                    simulate(self.graph, run, self.key, 80, 900)
