from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.research import campaign
from lts_research import onboarding, preferences, project
from lts_research.evaluation import trial
from lts_research.config import ConfigError
from lts_research.store import Store


class Campaign(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()/"private"
        onboarding.install(self.root, dict(tokens=90000))
        trial.run(self.root, None)
        with Store(project.settings(self.root)) as db:
            preferences.confirm(self.root, db, "research-only")
        self.opts = dict(request="one", rounds=2, tokens=90500, seconds=600, reserve=40)
        self.calls = []
        self.rows = []
        self.enterContext(patch("lts_research.research.rounds.dispatch", self.dispatch))
        self.enterContext(patch("lts_research.research.sessions.report", lambda row: row))
        self.enterContext(patch.object(onboarding, "last", lambda root: self.rows[-1] if self.rows else None))

    def dispatch(self, root, host, emit, **kwargs):
        self.calls.append(kwargs)
        key = str(len(self.calls))
        emit(dict(mode="auto", session=key))
        self.rows.append(dict(id=key, closed=True, session=key, target="catalogue/"+key, tokens=89000,
                              cached=1000, overrun=False, closing=70))
        return 0

    def execute(self):
        return campaign.run(self.root, self.dispatch, lambda event: None, **self.opts)

    def test_aggregate_cost_and_exclusions(self):
        self.opts["tokens"] = 180000
        result = self.execute()
        self.assertEqual(result["remaining"], 0)
        self.assertEqual(self.calls[1]["exclude"], {"catalogue/1"})
        self.assertEqual(self.calls[0]["limits"]["reserve"], 40)
        self.assertIs(self.calls[0]["campaign"], self.calls[1]["campaign"])
        with self.assertRaises(ConfigError):
            self.execute()

    def test_lost_round_is_not_replayed(self):
        with patch("lts_research.research.rounds.dispatch", side_effect=OSError), self.assertRaises(OSError):
            self.execute()
        self.assertTrue(campaign.status(self.root)["inFlight"])
        self.assertIsNone(campaign.status(self.root)["remaining"])
        self.assertEqual(campaign.journey.route(self.root)["action"], "resume-required")
        from lts_research.research import sessions
        from lts_research.cli import main
        with patch("sys.stdin.readline", side_effect=AssertionError), patch("sys.stderr"):
            self.assertEqual(main(["--project", str(self.root), "start", "--managed"]), 1)
        with Store(project.settings(self.root)) as db, self.assertRaisesRegex(ConfigError, "pending campaign"):
            sessions.transition(db, self.root, "discover", {})
        with self.assertRaises(ConfigError):
            self.execute()
        self.assertIsNone(campaign.acknowledge(self.root, "one")["remaining"])

    def test_periodic_campaign_needs_no_shared_cap_and_preserves_project_limit(self):
        del self.opts["tokens"]
        with self.assertRaises(ConfigError):
            self.execute()
        with Store(project.settings(self.root)) as db:
            preferences.confirm(self.root, db, "research-only", periodic=True)
        result = self.execute()
        self.assertEqual([row["gross"] for row in result["completed"]], [90000, 90000])
        self.assertIsNone(result["remaining"])
        self.assertEqual([call["limits"]["tokens"] for call in self.calls], [90000, 90000])
        self.opts["request"] = "two"
        with patch("lts_research.research.sessions.report", lambda row: row | dict(tokens=None)):
            self.assertEqual(self.execute()["status"], "resume-required")

    def test_continuous_receipt_and_hold_respect_one_cap(self):
        with Store(project.settings(self.root)) as db:
            preferences.confirm(self.root, db, "research-only", periodic=True)
        def dispatch(root, host, emit, **kwargs):
            result = self.dispatch(root, host, emit, **kwargs)
            self.rows[-1].update(tokens=29000)
            emit(dict(delivery=dict(submitted=len(self.calls) == 1)))
            return result
        self.opts.update(rounds=None, tokens=90000)
        with patch("lts_research.research.rounds.dispatch", dispatch):
            outcome = self.execute()
        self.assertEqual(outcome["reason"], "budget")
        self.assertEqual([item["limits"]["tokens"] for item in self.calls], [90000, 60000, 30000])
        self.assertTrue(outcome["completed"][0]["delivery"]["submitted"])
        self.assertFalse(outcome["completed"][1]["delivery"]["submitted"])

    def test_unknown_cost_or_floor_stops(self):
        with patch("lts_research.research.sessions.report", lambda row: row | dict(tokens=None)):
            self.assertEqual(self.execute()["status"], "resume-required")
        self.assertEqual(len(self.calls), 1)
        campaign.acknowledge(self.root, "one")
        self.opts["request"] = "two"
        with patch("lts_research.research.sessions.report", lambda row: row | dict(closing=40)):
            self.assertEqual(self.execute()["reason"], "stop")
        self.assertEqual(len(self.calls), 2)
