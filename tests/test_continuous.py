"""Synthetic periodic runs only. No app server, public reads or archive uploads."""
from contextlib import contextmanager
from time import time
import unittest
from unittest.mock import patch

from lts_research import collector, runtime, scope, trial
from lts_research.config import ConfigError
from tests import test_periodic


class Continuous(unittest.TestCase):
    cli = test_periodic.Periodic.cli
    setUp = test_periodic.Periodic.setUp
    prepare = test_periodic.Periodic.prepare

    @contextmanager
    def connect(self, models, efforts, *, roster):
        worker = test_periodic.Observed("synthetic-"+str(len(self.calls)))
        self.calls.append(worker)
        yield worker

    def test_no_substitution_for_an_assignment(self):
        self.cli("start", "--auto", "--continuous", expected=1)
        self.assertFalse(self.calls)

    def test_busy_window_five_roles_then_exhaustion(self):
        trial.run(self.root, None)
        self.cli("configure", "--no-token-limit")
        self.cli("confirm", "--delivery", "research-only", "--periodic")
        windows = []
        busy = {"catalogue/busy"+str(i) for i in range(5)}

        def collect(root, run, *, target, stage, exclude, **options):
            self.assertIsNone(target)
            windows.append(exclude)
            if not exclude:
                return dict(status="blocked", rejected=[dict(target=k) for k in sorted(busy)])
            if "catalogue/alpha" in exclude:
                return dict(status="blocked", rejected=[])
            result = self.prepare(root, run, target="alpha", stage=False)
            result.update(selection=dict(kind="proof"))
            result["publicEvidence"]["coordination"] = dict(notes=["TAKING: another idea"])
            return result

        with patch.object(runtime, "prepare", collect):
            events = self.cli("start", "--auto", "--continuous", "--seconds", "600")
        self.assertEqual(windows, [set(), busy, busy | {"catalogue/alpha"}])
        campaign = events[-1]
        self.assertEqual(campaign["reason"], "no-eligible-target")
        self.assertIsNone(campaign["budget"])
        report = next(event for event in events if event.get("closed") and event["target"])
        self.assertEqual({task["role"] for task in report["tasks"].values()},
                         {"wiki_scout", "lean_formalizer", "reducer", "proof_reviewer"})
        self.assertEqual(campaign["completed"][0]["gross"], 1280)
        self.assertNotIn("TAKING", self.calls[4].prompts[0])
        self.assertIn("TAKING", self.calls[4].prompts[1])
        self.assertFalse(self.calls[5].prompts)

    def test_refresh_is_bounded_and_rechecks_budget(self):
        checks = []
        def stale(*args, **kwargs):
            raise scope.Refresh("stale")
        result = collector.refill(stale, None, dict(permissions={}), exclude=set(), deadline=time()+30,
                                  until=time()+30, checkpoint=lambda: checks.append(True), target=None, stage=False)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(len(checks), 2)
        with self.assertRaisesRegex(ConfigError, "budget"):
            collector.refill(stale, None, dict(permissions={}), exclude=set(), deadline=time()+30,
                             until=time()+30, checkpoint=lambda: (_ for _ in ()).throw(ConfigError("budget")),
                             target=None, stage=False)
