"""Offline controller integration with simulated desk, Codex and GitHub reads."""
from contextlib import contextmanager
from time import time
import unittest
from unittest.mock import patch

from tools.studies import investigation as exploration
from lts_research.research import campaign, rounds as runtime
from lts_research.lts import evidence as collector
from lts_research import guided, onboarding
from tools.studies import observer_replay as observer
from lts_research.config import ConfigError, parse
from tests import test_periodic


class Desk:
    def __init__(self, *args):
        self.reads = []

    def limit(self, *args):
        pass

    stop_after = limit

    def json(self, host, path, **params):
        self.reads.append(path)
        if host == "api.stackexchange.com":
            return dict(has_more=False, items=[] if path.endswith("comments") else [
                dict(question_id=7, title="Example", body="Question", owner=dict(display_name="Author"),
                     content_license="CC", answer_count=0)])
        if params:
            kind = params["kind"]
            if kind == "open":
                raise OSError("listing offline")
            names = ["alpha"] if kind == "known" else ["mo-7"]
            return dict(items=[dict(id=n, kind=kind, claimed=False, solved=False, pending=False,
                                    liveAgents=0, difficulty=2, title="test") for n in names])
        return dict(id=path.split("/")[-1], statement="Test a witness.", ref="https://mathoverflow.net/questions/7")

    def permit(self, *args):
        raise ConfigError("offline")

    def previous(self, name):
        raise OSError("wiki offline")


class Directed(unittest.TestCase):
    def test_learning_rewards_reviewed_work_and_discounts_slow_routes(self):
        def attempt(key, duration, outcome):
            return dict(closed=True, strategy="quick-wins", start=0, end=duration,
                        exploration=dict(version=1, key=key, skill="template/research-progress"),
                        lesson=outcome)
        stats = observer.learn([attempt("alpha", 60, "reviewed"),
                                attempt("beta.R1.H1", 300, "reviewed"),
                                attempt("statements/mo-22", 300, "unverified")], "quick-wins")
        self.assertGreater(stats["proof"]["score"], stats["step"]["score"])
        self.assertGreater(stats["step"]["score"], stats["mo"]["score"])
        self.assertEqual(stats["template/research-progress"]["reviewed"], 2)

    def test_unverified_record_preserves_problem_without_credentials(self):
        from lts_research.memory import shared
        notes = exploration.summary(dict(skill=None, finding="INCOMPLETE bearer secret"), "incomplete")
        row = shared.checkpoint(dict(id="a"*32, target=None, exploration=dict(key="alpha"),
                                     revision=None, start=1, end=2, strategy="quick-wins", mode="focused"),
                                notes, 42)
        self.assertNotIn("secret", str(row))
        self.assertEqual((row["target"], row["verification"]), ("alpha", "unconfirmed"))

    def test_allow_only_exact_public_question_reads(self):
        from lts_research.lts.public_evidence import public_request
        for site in ("math", "mathoverflow"):
            path = "/2.3/questions/12/comments?site="+site+"&filter=withbody&pagesize=100"
            self.assertEqual(public_request("api.stackexchange.com", path).full_url,
                             "https://api.stackexchange.com"+path)
            for changed in (path+"&key=x", path.replace("comments", "answers"), path.replace("12", "0")):
                with self.assertRaises(ConfigError):
                    public_request("api.stackexchange.com", changed)

    def test_plan_only_uses_offered_roles_targets_and_skills(self):
        for answer in ('{"key":"other","roles":[]}', '{"key":"alpha","roles":["proof_reviewer"]}',
                       '{"key":"alpha","skill":"unknown","roles":[]}', 'bad'):
            self.assertIsNone(exploration.plan(answer, [dict(key="alpha")], []))
        saved = onboarding.DEFAULT | dict(seconds=300)
        self.assertEqual(guided.effective_policy(saved, dict(seconds=10800), continuous=True)["seconds"], 300)
        with self.assertRaises(ConfigError):
            guided.effective_policy(onboarding.DEFAULT, dict(seconds=10800))
