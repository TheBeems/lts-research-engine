"""Synthetic desk, proposal and deadline tests. No research or external writes."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from unittest.mock import Mock, patch

from lts_research import (automatic, config, discovery, evolution, exploration, observer_store,
                          public_evidence, quick_wins, sessions)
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

    def test_credible_route_beats_famous_low_difficulty_and_cache_is_private(self):
        class Pages(test_exploration.Desk):
            listing_cache = {}
            def json(self, host, path, **params):
                self.reads.append(params)
                if params["kind"] == "open":
                    return dict(items=[])
                offset = params["offset"]
                return dict(items=[
                    dict(id="alpha"+str(offset+i), title="Famous conjecture" if offset == 0 else "Example",
                         excerpt="A finite integer parity identity" if offset else "Prove the conjecture.",
                         source="Catalogue", kind="known", liveAgents=0, solved=False, claimed=False,
                         pending=False, difficulty=20 if offset else 2)
                    for i in range(params["limit"])])
        public = Pages()
        def load(exclude):
            return exploration.shortlist(self.root, self.run, public, exclude, False, 600)["options"]
        rows = load(set())
        self.assertEqual(len(rows), 5)
        self.assertTrue(all("parity" in r["statement"] for r in rows))
        self.assertEqual(rows[0]["feasibility"]["lean"], 25)
        self.assertEqual(len(public.reads), 4)
        self.assertNotEqual(load({rows[0]["key"]})[0]["key"], rows[0]["key"])
        self.assertEqual(len(public.reads), 4)
        past = Counter({rows[0]["key"]: 3})
        self.assertEqual(quick_wins.score(rows[0], past)["vault"], 0)
        self.assertEqual(quick_wins.rank(rows, past)[0]["key"], rows[1]["key"])

    def test_large_catalogue_reuses_third_read_for_specific_topic(self):
        class Pages(test_exploration.Desk):
            listing_cache = {}
            def json(self, host, path, **params):
                self.reads.append(params)
                if params["kind"] == "open":
                    return dict(items=[])
                topic = params.get("q")
                return dict(total=900, items=[
                    dict(id="target" if topic else "broad"+str(i), kind="known", solved=False,
                         liveAgents=0, claimed=False, pending=False,
                         excerpt="A gcd identity on integers" if topic else "A finite product")
                    for i in range(1 if topic else 100)])
        public = Pages()
        for _ in range(2):
            rows = exploration.shortlist(self.root, self.run, public, set(), False, 600)["options"]
            self.assertEqual(rows[0]["key"], "target")
        self.assertEqual(len(public.reads), 4)
        self.assertEqual(public.reads[2], dict(kind="known", limit=100, offset=0, q="gcd"))
        broad = dict(key="example", kind="unformalized", statement="Equivalent finite products?")
        concrete = dict(broad, statement="Is a product of two odd integers odd?")
        self.assertLess(quick_wins.score(broad, None)["total"], quick_wins.score(concrete, None)["total"])

    def test_search_hits_require_specific_shared_terms_and_signature(self):
        query = dict(title="Natural numbers", statement="Parity of a finite product")
        hit = dict(status="proved", private=False, name="Parity.finiteProduct", signature="Nat → Nat")
        self.assertFalse(quick_wins.plausible(query, hit))
        self.assertFalse(quick_wins.plausible(query, dict(hit, signature="Real.sqrt", name="foo")))
        good = dict(hit, signature="Parity (finiteProduct s)")
        self.assertTrue(quick_wins.plausible(query, good))
        self.assertFalse(quick_wins.plausible(query, dict(good, private=True)))
        self.assertFalse(quick_wins.plausible(query, dict(good, stale=True)))
        heavy = dict(title="Zariski closure", statement="prime algebraic variety", key="test", kind="known")
        self.assertLess(quick_wins.score(heavy, None)["lean"], 10)
        query = dict(title="Zero density bound", statement="Guth-Maynard bound on Riemann zeta zeros")
        self.assertFalse(quick_wins.plausible(query, dict(hit, signature="Continuous riemannZeta")))
        simple_text = dict(key="unknown", statement="Does a composite integer divide its factorial?",
                           kind="open", source="Catalogue", difficulty=7)
        self.assertLess(quick_wins.score(simple_text, None)["total"],
                        quick_wins.score(dict(simple_text, kind="unformalized"), None)["total"])

    def investigate(self, *, seconds=600, route=True, blocked=False):
        item = dict(key="alpha", kind="known", difficulty=12)
        self.hints = dict(options=[item], public=test_exploration.Desk(), unavailable=[])
        answer = dict(key="alpha", roles=["reducer", "lean_formalizer"], skill=None)
        if route:
            answer.update(route="Reduce to parity", test="Check both residues", uncertainTypes=True)
        self.lead = Mock(side_effect=[("first", canonical(answer)), ("second", "DRAFT result")])
        self.delegate = Mock(return_value=dict(result="BLOCKED wrong domain" if blocked else "ok"))
        with patch("lts_research.exploration.shared.brief", return_value=None):
            return exploration.investigate(self.root, self.run, self.hints, self.lead, self.delegate,
                                           Mock(), time()+seconds, "test")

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
