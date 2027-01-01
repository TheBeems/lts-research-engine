"""Synthetic periodic runs only. No app server, public reads or archive uploads."""
from contextlib import contextmanager
from time import time
import unittest
from unittest.mock import patch

from lts_research.research import campaign, rounds as runtime
from lts_research.lts import evidence as collector, scope
from lts_research.evaluation import trial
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

    def run_campaign(self, seconds):
        from uuid import uuid4
        from lts_research.config import policy
        saved = policy(self.root)
        events = []
        result = campaign.run(self.root, self.connect, events.append, request=uuid4().hex, rounds=None,
                              seconds=seconds, reserve=saved["reserve"], tokens=saved["tokens"])
        self.assertEqual(result["status"], "closed")
        return [*events, result]

    def test_no_substitution_for_an_assignment(self):
        with self.assertRaises(ConfigError):
            self.run_campaign(600)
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
            events = self.run_campaign(600)
        self.assertEqual(windows, [set(), busy, busy | {"catalogue/alpha"}])
        outcome = events[-1]
        self.assertEqual(outcome["reason"], "no-eligible-target")
        self.assertIsNone(outcome["budget"])
        report = next(event for event in events if event.get("closed") and event["target"])
        self.assertEqual({task["role"] for task in report["tasks"].values()},
                         {"wiki_scout", "lean_formalizer", "reducer", "proof_reviewer"})
        self.assertEqual(outcome["completed"][0]["gross"], 1280)
        self.assertNotIn("TAKING", self.calls[4].prompts[0])
        self.assertIn("TAKING", self.calls[4].prompts[1])
        self.assertFalse(self.calls[5].prompts)
        self.assertTrue(all(t["reserved"] is None for t in report["tasks"].values()))
        self.assertEqual(len({t["deadline"] for t in report["tasks"].values()}), 1)
        self.assertEqual(campaign.recent_targets(self.root, time()), {"catalogue/alpha"})
        self.assertFalse(campaign.recent_targets(self.root, time()+86401))
        windows.clear()
        with patch.object(runtime, "prepare", collect):
            started = time()
            result = self.run_campaign(7200)[-1]
        self.assertGreaterEqual(result["deadline"], started+7200)
        self.assertEqual(windows, [{"catalogue/alpha"}])

    def test_too_late_for_specialists_or_two_turn_review(self):
        self.assertFalse(runtime.work_window(1000, 991))
        self.assertTrue(runtime.work_window(1000, 730))
        self.assertFalse(runtime.work_window(1000, 881, review=True))
        self.assertTrue(runtime.work_window(1000, 880, review=True))
        trial.run(self.root, None)
        self.cli("confirm", "--delivery", "research-only", "--periodic")
        def collect(root, run, *, exclude, **options):
            if exclude:
                return dict(status="blocked", rejected=[])
            result = self.prepare(root, run, target="alpha", stage=False)
            return dict(result, selection=dict(kind="proof"))
        with patch.object(runtime, "prepare", collect):
            events = self.run_campaign(100)
        self.assertEqual(next(r["review"]["reason"] for r in events if "review" in r), "review-window")
        self.assertTrue(all(not r["tasks"] for r in events if r.get("closed")))

    def test_static_review_routing(self):
        self.assertEqual(runtime.review_blocker(b"An unsupported draft.", False, None, {}, True),
                         "incomplete-proof")
        self.assertEqual(runtime.review_blocker(b"draft", True, None, {}, True), "incomplete-statement")
        self.assertIsNone(runtime.review_blocker(b"draft", True, dict(checked=True), {}, True))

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
