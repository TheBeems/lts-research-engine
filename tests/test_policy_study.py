import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from tools.studies.adaptive import record, trial
from lts_research.memory.archive_remote import HISTORY
from lts_research.config import ConfigError
from tools.studies.field_study import POLICIES
from lts_research.ledger import digest
from tools.studies.policy_study import (
    PATH, compare, encode, historical, paired_order, propose, read_remote, verified_outcomes,
)
from lts_research.memory.vault import archive
from tests.test_adaptive import Fake


def observations():
    return [dict(arm=a, family="finite", grade="proof", role="author", turns=2,
                 study="a"*64, pin="b"*64, target=t, durationMs=100 if a == "B" else 60,
                 input=1000, output=50, cached=500, firstCached=100)
            for t, a in paired_order(["oeis-a123456.R1.H1", "oeis-a234567.R1.H3"])]


class PolicyStudyTests(unittest.TestCase):
    def test_quality_before_efficiency_and_role_separation(self):
        rows = observations()
        reviews = [dict(x, role="reviewer", grade="correct" if x["arm"] == "E"
                        else "incorrect") for x in rows]
        history = rows + reviews
        author = compare(history, "author")
        self.assertEqual(author["recommended"], "B")
        self.assertEqual(author["stats"]["B"]["score"], 96)
        self.assertEqual(author["stats"]["E"]["score"], 85)
        self.assertEqual(compare(history, "reviewer")["recommended"], "E")
        rows[0]["grade"] = "invalid"
        self.assertEqual(compare(history, "author")["recommended"], "E")
        self.assertIsNone(compare(rows, "reviewer")["recommended"])
        self.assertIsNone(compare(rows, "author", exclude="catalogue/oeis-a123456/p")["recommended"])
        self.assertIsNone(compare(rows, "author", family="structural")["recommended"])
        self.assertIsNone(compare([dict(x, grade="partial") for x in rows], "author")["recommended"])

    def test_cache_sensitivity_and_incomplete_pairs(self):
        rows = observations()
        warm = compare(rows, "author")
        cold = compare(rows, "author", cold=True)
        for arm in "BE":
            self.assertGreater(cold["stats"][arm]["credits"], warm["stats"][arm]["credits"])
        rows[0]["firstCached"] = None
        self.assertEqual(compare(rows, "author", cold=True)["omitted"], 1)
        self.assertEqual(compare(rows, "author")["pairs"], 2)
        self.assertEqual(compare(rows[:-1], "author")["omitted"], 1)
        rows[0].update(grade="interrupted", turns=0, input=None, cached=None,
                       durationMs=None, output=None)
        self.assertIsNone(compare(rows, "author")["recommended"])

    def test_attrition_can_veto_a_matched_winner(self):
        rows = observations()
        rows += [dict(x, target="oeis-a345678.R1.H1") for x in rows[:2]]
        rows[-2].update(grade="interrupted", turns=0, durationMs=None, firstCached=None,
                        input=None, cached=None, output=None)
        result = compare(rows, "author")
        self.assertEqual(result["pairs"], 2)
        self.assertEqual(result["stats"]["B"]["interrupted"], 1)
        self.assertIsNone(result["recommended"])

    def test_mismatch_and_unreviewed_data_fail_closed(self):
        rows = observations()
        self.assertEqual("".join(x["arm"] for x in rows), "BEEB")
        with self.assertRaises(ConfigError):
            paired_order([rows[0]["target"]]*2)
        with self.assertRaises(ConfigError):
            encode(rows + rows[:1])
        for mutation in (dict(pin="c"*64), dict(study="c"*64), dict(firstCached=501),
                         dict(answer="secret"), dict(target="private"), dict(grade="correct"),
                         dict(turns=3), dict(grade="unstarted"), dict(input=1)):
            with self.subTest(mutation=mutation), self.assertRaises(ConfigError):
                encode([dict(rows[0], **mutation), *rows[1:]])

    def test_local_to_private_remote(self):
        with TemporaryDirectory() as d:
            target = dict(id="oeis-a000001.R1.H1", revision="r", statement="s", definitions="d",
                          assumptions="private", snapshot="0"*64)
            model, *levels = POLICIES["B"]
            turns = [dict(model=model, effort=e, speed="standard", input=100, output=10,
                          cached=50, durationMs=20) for e in levels]
            with archive(Path(d)/"local", "vault", create=True) as vault:
                ref = record(vault, target, "finite", "enumeration", "B", "proof", turns, "a"*64)
                rows = historical(vault, [ref])
        raw = encode(rows)
        self.assertNotIn(b"private", raw)
        remote = Mock()
        parent = "c"*40
        remote.tree.return_value = {}
        propose(remote, parent, rows)
        args = remote.proposal.call_args.args
        self.assertEqual(args[:2], (HISTORY, parent))
        self.assertEqual(args[-1], {PATH: raw})
        remote.tree.return_value = {PATH: "f"*40}
        remote.blob.return_value = raw
        self.assertEqual(read_remote(remote, parent, digest(raw)), rows)
        with self.assertRaises(ConfigError):
            propose(remote, parent, rows)
        with self.assertRaises(ConfigError):
            read_remote(remote, parent, "d"*64)
        with self.assertRaises(ConfigError):
            read_remote(remote, parent, digest(raw+b" "))

    def test_reviewer_does_not_see_proposal_before_requirements(self):
        host = Fake()
        prompts = []

        def turn(thread, model, effort, prompt, limit):
            prompts.append(prompt)
            return dict(model=model, effort=effort, answer="PASS", id=effort, totals={})

        host.turn = turn
        events = []
        trial(host, "E", "def H3 : Prop := True", events.append, lambda: None, self.fail, proposal="SECRET")
        self.assertEqual(len(prompts), 2)
        self.assertIn("def H3", prompts[0])
        self.assertNotIn("H1", "".join(prompts))
        self.assertNotIn("SECRET", prompts[0])
        self.assertIn("SECRET", prompts[1])
        self.assertNotIn("SECRET", str(events))
        with self.assertRaises(ConfigError):
            trial(Fake(), "E", "source", events.append, lambda: None, self.fail, proposal="x")

    def test_awards_require_exact_link_and_never_include_held(self):
        link = dict(target="oeis-a234567.R1.H1", pr=23, blob="d"*40)
        record = dict(link, awarded=5, held=10)
        result = verified_outcomes([record], [link], 2)
        self.assertEqual(result["awardedPerWeeklyPoint"], 2.5)
        for links in ([], [dict(link, pr=2)], [dict(link, blob="a"*40)]):
            result = verified_outcomes([record], links, 2)
            self.assertEqual(result["verified"], 0)
            self.assertIsNone(result["awardedPerWeeklyPoint"])
            self.assertEqual(result["historicalAwarded"], 5)
        with self.assertRaises(ConfigError):
            verified_outcomes([record, record], [link])
        with self.assertRaises(ConfigError):
            verified_outcomes([record], [link, link])
