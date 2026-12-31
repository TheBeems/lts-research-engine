"""Synthetic desk, proposal and deadline tests. No research or external writes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from unittest.mock import Mock, patch

from lts_research.lts import delivery_session as automatic
from tools.studies import investigation as exploration
from lts_research.research import sessions
from lts_research import config
from lts_research.lts import discovery, public_evidence
from tools.studies import evolution
from tools.studies import experiments as observer_store
from lts_research.ledger import canonical
from tests import test_exploration


class Triage(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.root/"reports").mkdir()
        (self.root/"vault").mkdir()
        permissions = config.resolve_profile(config.TEMPLATES["profile"]["deep-research"])
        self.run = dict(searchStrategy="quick-wins", permissions=permissions, team=dict(workers={
            name: dict(status="eligible") for name in exploration.QUESTIONS}))

    def investigate(self, *, seconds=600, route=True, blocked=False):
        item = dict(key="alpha", kind="known", difficulty=12)
        self.hints = dict(options=[item], public=test_exploration.Desk(), unavailable=[])
        answer = dict(key="alpha", roles=["reducer", "lean_formalizer"], skill=None)
        if route:
            answer.update(route="Reduce to parity", test="Check both residues", uncertainTypes=True)
        self.lead = Mock(side_effect=[("first", canonical(answer)), ("second", "DRAFT result")])
        self.delegate = Mock(return_value=dict(result="BLOCKED wrong domain" if blocked else "ok"))
        with patch("tools.studies.investigation.shared.brief", return_value=None):
            return exploration.investigate(self.root, self.run, self.hints, self.lead, self.delegate,
                                           Mock(), time()+seconds, "test")

    def test_long_guide_keeps_the_evidence_and_decisive_test_within_the_worker_limit(self):
        with patch.object(exploration, "markdown", return_value="large guide "*1000):
            self.investigate()
        role, question, packet = self.delegate.call_args.args
        self.assertEqual(role, "reducer")
        self.assertIn("Prove or refute", question)
        self.assertIn("summary only", packet["guide"])
        self.assertIn("lts-mathematical-research", packet["guide"])
        self.assertEqual(packet["unverified"]["plan"]["test"], "Check both residues")
        self.assertLessEqual(len(canonical(packet)), 8192)

    def test_no_route_does_not_spend_specialist_turns(self):
        _, attempt = self.investigate(route=False)
        self.assertTrue(attempt["skipped"])
        self.delegate.assert_not_called()

    def test_early_type_check_can_stop_expensive_work(self):
        last, attempt = self.investigate(blocked=True)
        self.assertEqual(last, "first")
        self.assertFalse(attempt["draft"])
        self.assertEqual(self.delegate.call_count, 1)
        self.assertEqual(self.delegate.call_args.args[0], "lean_formalizer")

    def test_preserve_room_for_closeout(self):
        self.assertEqual(sessions.work_deadline(dict(periodic=True, deadline=600, start=0)), 510)
        last, attempt = self.investigate(seconds=100)
        self.assertEqual(last, "first")
        self.delegate.assert_not_called()
        self.assertFalse(attempt["draft"])
        self.assertTrue((self.root/"reports/test-exploration.json").exists())

    def test_slow_scout_alone_does_not_imply_waste(self):
        self.assertEqual(evolution.diagnose("INCOMPLETE", {"wiki_scout":"word "*500},
                                            "", "incomplete", ["wiki_scout"]), [])
        self.assertIn("missing-lemma", evolution.diagnose("INCOMPLETE missing lemma",
                      {"wiki_scout":"summary"}, "", "incomplete", ["wiki_scout"]))

    def test_advice_across_windows_never_enrolls_trials(self):
        for i in range(3):
            row = dict(session=str(i), scope="window"+str(i), problem="root"+str(i), family="mo",
                       signals=["broad-search", "repeated-gap"], missing=["wiki"], usable=True,
                       version=None, skills={})
            observer_store.record(self.root, row, "observe")
            advice = observer_store.recommendations(self.root)
            self.assertEqual(len(advice["suggestions"]), int(i == 2))
        self.assertEqual(advice["suggestions"][0]["signal"], "wiki")
        self.assertFalse(advice["applied"])
        with observer_store.database(self.root) as db:
            self.assertFalse(observer_store.load(db, "versions"))

    def test_specific_signal_can_span_teams_for_advice_only(self):
        for i in range(3):
            row = dict(session=str(i), scope="team"+str(i), problem=str(i), family="proof",
                       signals=["type-mismatch"], missing=[], usable=True, version=None,
                       skills={"lean_formalizer":"lean4/draft"})
            observer_store.record(self.root, row, "evolve")
        advice, = observer_store.recommendations(self.root)["suggestions"]
        self.assertEqual(advice["evidence"], ["0","1","2"])
        self.assertIsNone(observer_store.schedule(self.root, "team1", "fresh")[0])

    def test_only_exact_unknown_subject_is_optional(self):
        wiki = discovery.PublicWiki()
        wiki.capabilities = {"math_dead_ends": {}}
        public = public_evidence.PublicEvidence(self.run["permissions"], wiki=wiki)
        for message, known in [('Unknown subject: "mo-7" is not in the index: give a problem id', True),
                               ('Unknown subject: "mo-8" is not in the index: wrong problem', False),
                               ("Access denied", False)]:
            wiki.request = Mock(return_value=canonical(dict(id=1, result=dict(
                isError=True, content=[dict(type="text", text=message)]))))
            if known:
                self.assertEqual(public.previous("mo-7"), dict(pages=[], coverage="not-indexed"))
            else:
                with self.assertRaises(config.ConfigError):
                    public.previous("mo-7")

    def test_guide_outage_does_not_hide_a_changed_protocol(self):
        from tests.test_automatic import GUIDE
        with patch.object(automatic, "GUIDES", dict(protocol=automatic.guide_digest("protocol", GUIDE), wiki="other")):
            automatic.guide_check(dict(guides=dict(protocol=GUIDE), wikiGuideOffline=True))
            for guides in [dict(protocol=GUIDE+" change"), dict(protocol=GUIDE, wiki="changed")]:
                with self.assertRaises(config.ConfigError):
                    automatic.guide_check(dict(guides=guides, wikiGuideOffline=True))
