"""Private, synthetic attempts only. No calls to models or services."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.evaluation import evolution, observer, observer_store as store
from lts_research import config
from tests import test_exploration


class Experiments(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.root/"vault").mkdir()
        access = config.resolve_profile(config.TEMPLATES["profile"]["deep-research"])
        self.run = dict(permissions=access, teamDigest="team", researchMode="focused", searchStrategy="quick-wins")
        self.state = dict(start=0, deadline=1200, limit=5, budget=None)
        self.selection = dict(roles=["reducer", "lean_formalizer"], skill="template/research-progress")
        self.i = 0

    def prepare(self, mode="evolve", key=None, missing=()):
        self.i += 1
        self.run["permissions"]["learning"] = mode
        watch = observer.start(self.root, self.run, self.state)
        watch.prepare(dict(self.selection, key=key or f"sample-{self.i}"), dict(difficulty=3), missing)
        return watch

    def close(self, watch, lesson="incomplete", gross=100, seconds=60, mismatch=False):
        if lesson == "incomplete" and not mismatch:
            watch.finding = "INCOMPLETE unsupported implication"
        watch.turn("lead", "private input", "private response", 2, 20)
        for role in watch.order(self.selection["roles"]):
            answer = "type mismatch" if mismatch and role == "lean_formalizer" else "private result"
            watch.turn(role, "test", answer, 1, 10)
        result = dict(session=str(self.i), start=0, end=seconds, tokens=gross, cached=0, overrun=False)
        return watch.finish(result, lesson)["observer"]

    def test_observe_advice_is_read_only_and_journal_is_compact(self):
        for _ in range(3):
            report = self.close(self.prepare("observe"), mismatch=True)
        text = (self.root/report["journal"]).read_text("utf8")
        self.assertEqual(text.count("- 00:01"), 3)
        self.assertIn("type-mismatch", text)
        self.assertIn("lean_formalizer@", text)
        self.assertNotIn("private", text)
        self.assertNotIn("proposed", text)
        suggestions = store.recommendations(self.root)["suggestions"]
        self.assertEqual({s["signal"] for s in suggestions}, {"type-mismatch", "late-formalization"})
        suggestion = next(s for s in suggestions if s["signal"] == "type-mismatch")
        self.assertEqual(suggestion["proposal"]["kind"], "skill")
        self.assertEqual(suggestion["evidence"], ["1", "2", "3"])
        status = store.status(self.root, "evolve")
        self.assertEqual(status["versions"], [])
        self.assertNotIn("private input", str(status))
        self.assertEqual(status["roles"]["lean_formalizer"]["gross"], 30)
        self.assertEqual(status["metrics"]["gross"], 300)

    def test_new_skill_is_scoped_and_rollback_is_persistent(self):
        for _ in range(5):
            watch = self.prepare()
            watch.finding = "induction private result"
            proposal = self.close(watch, "reviewed")
        self.assertEqual(proposal["status"], "proposed")
        self.assertIsNone(self.prepare(key="sample-1.R1.H1").arm)
        self.assertIsNone(self.prepare("observe").arm)
        self.assertIsNone(self.prepare(missing=["desk detail"]).arm)
        control = self.prepare()
        self.assertEqual(control.arm, "control")
        self.assertEqual(control.adjustment("lead"), (None, ""))
        self.close(control)
        self.run["teamDigest"] = "changed"
        self.assertFalse(self.close(self.prepare(key="sample-1.R2"))["usable"])
        self.assertIsNone(self.prepare().arm)
        self.run["teamDigest"] = "team"
        watch = self.prepare()
        kind, guide = watch.adjustment("lead")
        self.assertEqual(kind, "new-skill")
        self.assertTrue(guide.startswith("---\nname: lts-proof-induction\n"))
        self.assertNotIn("private", guide)
        self.assertEqual(watch.adjustment("proof_reviewer"), (None, ""))
        store.rollback(self.root, proposal["version"])
        self.assertIsNone(self.prepare().arm)

    def test_prospective_comparison_promotion_and_automatic_rollback(self):
        for _ in range(5):
            self.close(self.prepare())
        for expected in ["control", "candidate", "candidate", "control"]*2:
            watch = self.prepare()
            self.assertEqual(watch.arm, expected)
            changed = expected == "candidate"
            self.assertEqual(bool(watch.adjustment("lead")[1]), changed)
            report = self.close(watch, "reviewed", gross=80 if changed else 100)
        self.assertEqual(report["status"], "active")
        for _ in range(4):
            watch = self.prepare()
            self.assertEqual(watch.arm, "active")
            report = self.close(watch)
        self.assertEqual(report["status"], "rolled-back")
        self.assertIsNone(self.prepare().arm)
        version, = store.status(self.root, "evolve")["versions"]
        self.assertEqual(version["control"]["attempts"], 4)
        self.assertEqual(version["history"], ["proposed", "testing", "active", "rolled-back"])

    def test_exclusions_and_rejection(self):
        self.assertFalse(self.close(self.prepare(), gross=None)["usable"])
        self.assertFalse(self.close(self.prepare(), "unverified")["usable"])
        self.assertFalse(self.close(self.prepare(key="sample-1"))["usable"])
        for _ in range(5):
            self.close(self.prepare(), mismatch=True)
        self.assertEqual(self.prepare().arm, "control")
        for _ in range(8):
            watch = self.prepare()
            if watch.arm == "candidate":
                self.assertEqual(watch.adjustment("lean_formalizer")[0], "skill")
            report = self.close(watch, "reviewed", gross=150 if watch.arm == "candidate" else 100)
        self.assertEqual(report["status"], "rejected")

    def test_fail_open_for_observation_only_and_ignore_modified_proposals(self):
        with patch.object(store, "schedule", side_effect=OSError):
            watch = self.prepare()
            self.assertIsNone(watch.arm)
            self.assertIn("warning", self.close(watch))
        with patch.object(store, "schedule", return_value=(
                dict(signal="repeated-gap", proposal=dict(text="untrusted")), "candidate")):
            self.assertEqual(self.prepare().adjustment("lead"), (None, ""))
        with patch.object(store, "record", side_effect=OSError):
            self.assertIn("warning", self.close(self.prepare()))

    def test_order_and_no_skill_grant(self):
        spec = evolution.instruction("late-formalization", "proof")
        v = dict(signal="late-formalization", proposal=spec)
        with patch.object(store, "schedule", return_value=(v, "candidate")):
            self.assertEqual(self.prepare().order(self.selection["roles"]), ["lean_formalizer", "reducer"])
        self.selection["skill"] = None
        for _ in range(5):
            watch = self.prepare()
            watch.finding = "induction"
            self.close(watch, "reviewed")
        self.assertFalse(store.recommendations(self.root)["suggestions"])

    def test_legacy_profile(self):
        settings = deepcopy(config.TEMPLATES["profile"]["deep-research"])
        settings["learning"] = "advise"
        self.assertEqual(config.validated("profile", settings)["learning"], "observe")
        self.assertEqual(config.LEARNING, ("off", "observe", "evolve"))


class Integration(unittest.TestCase):
    fixture = test_exploration.Directed
    setUp = fixture.setUp
    cli = fixture.cli
    prepare = fixture.prepare
    connect = fixture.connect

    def test_off_keeps_ordinary_reports_without_observer(self):
        self.cli("observer", "off")
        self.cli("confirm", "--delivery", "research-only", "--periodic")
        with patch.object(store, "database", side_effect=AssertionError):
            self.assertFalse(self.cli("observer", "status")[0]["enabled"])
            result = self.cli("start", "--auto")[-1]
        self.assertNotIn("observer", result)
        self.assertIsNone(result["lesson"])
        self.assertTrue(list((self.root/"reports").glob("*-exploration.json")))
        self.assertFalse(list((self.root/"vault").glob("observer*")))
        self.cli("observer", "observe")
        self.assertFalse(self.cli("observer", "advice")[0]["applied"])

    def test_only_evolve_delivers_trial_to_lead(self):
        self.cli("observer", "evolve")
        self.cli("confirm", "--delivery", "research-only", "--periodic")
        spec = evolution.instruction("repeated-gap", "proof")
        version = dict(version="v", signal="repeated-gap", proposal=spec)
        with patch.object(store, "schedule", return_value=(version, "candidate")):
            result = self.cli("start", "--auto")[-1]
        self.assertEqual(result["observer"]["arm"], "candidate")
        self.assertIn(spec["text"], self.calls[0].prompts[1])
        self.assertNotIn(spec["text"], self.calls[0].prompts[0])
        self.assertNotIn(spec["text"], self.calls[1].prompts[0])
        self.assertTrue((self.root/result["observer"]["journal"]).exists())
        from types import SimpleNamespace
        from lts_research.evaluation import learning_cli
        from lts_research import project
        args = SimpleNamespace(action="progress", project=self.root, config_dir=project.settings(self.root))
        self.assertEqual(learning_cli.execute(args)["mode"], "evolve")
