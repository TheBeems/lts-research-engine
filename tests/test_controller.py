from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from lts_research import controller, guided, onboarding, project
from lts_research.cli import main
from lts_research.config import ConfigError, parse
from lts_research.store import Store
from tests.test_guided import packet
from tests.test_meter import event, totals


class Synthetic:
    def __init__(self, thread):
        self.thread = thread
        self.prompts = []
        self.interrupted = self.lost = False

    def start(self, *args):
        return self.thread

    def limits(self):
        return dict(rateLimits=dict(credits=dict(hasCredits=False), primary=dict(
            usedPercent=10, windowDurationMins=10080, resetsAt=int(time())//3600*3600+7200)))

    def interrupt(self):
        self.interrupted = True

    def turn(self, thread, model, effort, prompt, limit):
        self.prompts.append(prompt)
        index = len(self.prompts)
        for kind in ("start", "usage", "completed"):
            if not self.lost or kind != "usage":
                self.on_event(event(thread, str(index), kind, totals(120*index, 20*index, 40*index)))
        return dict(id=str(index), model=model, effort=effort, answer=thread+" finding "+str(index))


class Controller(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()/"guided"
        onboarding.install(self.root, dict(tokens=90000))
        self.db = self.enterContext(Store(project.settings(self.root)))
        self.events = []
        self.hosts = [Synthetic("lead"), Synthetic("reviewer")]
        self.calls = 0

    @contextmanager
    def connect(self, *args):
        self.calls += 1
        yield self.hosts[self.calls-1]

    def collect(self, root, run, *, target, stage):
        self.assertFalse(stage)
        self.assertIsNone(onboarding.last(root)["target"])
        return dict(status="prepared", target="catalogue/alpha", packet=packet(), firstQuestion="Test the gap.",
                    publicEvidence={}, prior="private marker", rejected=[], obligations=[])

    def simulate(self, target=None, collect=None):
        data = guided.describe(self.root, self.db, "math", target)
        return controller._run(self.root, self.db, data, self.events.append, collect or self.collect, self.connect)

    def test_auto_never_dispatches_without_enforcement(self):
        with patch("subprocess.Popen", side_effect=AssertionError), redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["--project", str(self.root), "start", "--auto", "--target", "alpha"]), 2)
        report = parse(out.getvalue())
        self.assertEqual(report["target"], "alpha")
        self.assertIn("included-only", report["host"]["blockers"])
        self.assertIsNone(onboarding.last(self.root))
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["--project", str(self.root), "start", "--auto", "--text"]), 2)
        self.assertIn("Automatic research blocked", out.getvalue())
        self.assertIn("Next action", out.getvalue())

    def test_discovery_review_and_report(self):
        self.assertEqual(self.simulate(), 0)
        lead, reviewer = self.hosts
        self.assertEqual((len(lead.prompts), len(reviewer.prompts)), (3, 2))
        self.assertNotIn("private marker", str(lead.prompts))
        self.assertNotIn("lead finding", reviewer.prompts[0])
        self.assertIn("lead finding 2", reviewer.prompts[1])
        self.assertIn("reviewer finding 2", lead.prompts[2])
        result = self.events[-1]
        self.assertTrue(result["closed"])
        self.assertEqual(result["tokens"], 700)
        self.assertEqual(result["held"], 0)
        self.assertTrue((self.root/"reports"/(result["session"]+".json")).is_file())

    def test_changed_assignment_stops_before_turn(self):
        with self.assertRaisesRegex(ConfigError, "Assignment changed"):
            self.simulate("beta")
        self.assertEqual(self.hosts[0].prompts, [])

    def test_exact_assignment_with_insufficient_review_pool(self):
        onboarding.save(self.root, dict(onboarding.policy(self.root), tokens=64000))
        self.assertEqual(self.simulate("alpha"), 0)
        self.assertEqual(self.events[-1]["target"], "catalogue/alpha")
        self.assertEqual(self.events[-2]["review"]["status"], "pending")
        self.assertEqual(self.calls, 1)

    def test_reserve_prevents_collection_and_turns(self):
        onboarding.save(self.root, dict(onboarding.policy(self.root), reserve=90))
        with self.assertRaisesRegex(ConfigError, "weekly floor"):
            self.simulate()
        self.assertIsNone(onboarding.last(self.root))
        self.assertEqual(self.hosts[0].prompts, [])

    def test_missing_counters_stop_and_block_restart(self):
        self.hosts[0].lost = True
        with self.assertRaises(ConfigError):
            self.simulate("alpha")
        self.assertTrue(self.hosts[0].interrupted)
        self.assertEqual(self.events[-1]["status"], "resume-required")
        self.assertIsNone(self.events[-1]["usage"])
        with self.assertRaises(ConfigError):
            self.simulate("alpha")
        self.assertEqual(self.calls, 1)

    def test_incomplete_capture_closes_before_turn(self):
        self.assertEqual(self.simulate(collect=lambda *a, **k: dict(status="blocked")), 2)
        self.assertTrue(self.events[-1]["closed"])
        self.assertEqual(self.hosts[0].prompts, [])
