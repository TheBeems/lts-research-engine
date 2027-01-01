"""Time-only trials must not weaken the authenticated execution boundary."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lts_research import onboarding, project
from lts_research.evaluation import progress, trial
from lts_research.research import rounds as runtime
from lts_research.config import ConfigError
from lts_research.evaluation.trial import Synthetic, packet
from lts_research.store import Store


class PrivateTrial(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.root = Path(temp).resolve() / "guided"
        onboarding.install(self.root, {})
        trial.run(self.root, None)
        self.worker = Synthetic("lead")
        self.reviewer = Synthetic("reviewer")
        self.calls, self.events = [], []
        for worker in (self.worker, self.reviewer):
            worker.authenticated_account = lambda: "owner"
            worker.limits = lambda: self.fail("private trial polled weekly allowance")
        self.scope = SimpleNamespace(included_only=True, hard_limits=True, final_receipts=True,
                                     time_only=True, authenticated_account="owner", connect=self.connect)
        self.host = SimpleNamespace(enforce=self.enforce)

    @contextmanager
    def enforce(self, **controls):
        self.assertEqual(controls, dict(tokens=None, seconds=900, reserve=None,
                                        concurrency=5, paid_credits=False))
        yield self.scope

    @contextmanager
    def connect(self, *args):
        self.calls.append(args)
        yield [self.worker, self.reviewer][len(self.calls) - 1]

    @staticmethod
    def collect(root, run, *, target, stage):
        return dict(status="prepared", target="catalogue/alpha", packet=packet(),
                    firstQuestion="Test the gap.", publicEvidence=dict(problem={"id": "alpha"},
                    previousAttempts={}, lemmas=[], lemmaSearchHasMore=False), rejected=[], obligations=[])

    def run_trial(self, **kwargs):
        with patch.object(runtime, "prepare", self.collect), patch("subprocess.Popen", side_effect=AssertionError):
            return runtime.private_trial(self.root, self.host, self.events.append, **kwargs)

    def test_no_week_probe_and_no_publication_but_real_counter_receipts(self):
        with Store(project.settings(self.root)) as db:
            db.bind({"searchStrategy": "quick-wins"}, action="select")
        self.assertEqual(self.run_trial(authorized=True), 0)
        report = self.events[-1]
        self.assertTrue(report["closed"])
        self.assertEqual(report["strategy"], "quick-wins")
        self.assertEqual(report["budgetControl"], "private-time-only")
        self.assertEqual(report["tokens"], 700)
        self.assertIsNone(report["opening"])
        self.assertIsNone(report["closing"])
        self.assertIsNone(report["budget"])
        self.assertIsNone(report["reserve"])
        self.assertIsNone(progress.progress(self.root)["sessions"][0]["observedDrop"])
        self.assertFalse(onboarding.policy(self.root)["publicSubmission"])
        self.assertEqual(onboarding.policy(self.root)["reserve"], 30)

    def test_requires_consent_and_short_deadline(self):
        for value in ({}, {"authorized": True, "seconds": 901}):
            with self.assertRaises(ConfigError):
                self.run_trial(**value)
        self.assertEqual(self.calls, [])

    def test_refuses_unverified_host(self):
        self.scope.time_only = False
        with self.assertRaisesRegex(ConfigError, "enforce a deadline"):
            self.run_trial(authorized=True)
        self.assertEqual(self.calls, [])

    def test_will_not_start_without_included_only_or_when_stop_exists(self):
        self.scope.included_only = False
        with self.assertRaisesRegex(ConfigError, "included-only"):
            self.run_trial(authorized=True)
        (self.root / ".lts/STOP").touch()
        with self.assertRaisesRegex(ConfigError, "Stop signal"):
            self.run_trial(authorized=True)
        self.assertEqual(self.calls, [])

    def test_account_mismatch_stops_before_start(self):
        self.worker.authenticated_account = lambda: "someone-else"
        with self.assertRaisesRegex(ConfigError, "account changed"):
            self.run_trial(authorized=True)
        self.assertFalse(self.worker.started)

    def test_stop_after_collection_prevents_turn(self):
        def collect(*args, **kwargs):
            (self.root / ".lts/STOP").touch()
            return self.collect(*args, **kwargs)
        with patch.object(runtime, "prepare", collect), self.assertRaisesRegex(ConfigError, "Stop signal"):
            runtime.private_trial(self.root, self.host, self.events.append, authorized=True)
        self.assertEqual(self.worker.prompts, [])

    def test_autonomous_settings_and_saved_cap_cannot_be_bypassed(self):
        original = onboarding.policy(self.root)
        for change in (dict(publicSubmission=True), dict(tokens=90000)):
            onboarding.save(self.root, original | change)
            with self.assertRaises(ConfigError):
                self.run_trial(authorized=True)
        self.assertEqual(self.calls, [])
