"""Offline controller integration with simulated desk, Codex and GitHub reads."""
from contextlib import contextmanager
from time import time
import unittest
from unittest.mock import patch

from lts_research.research import campaign, discovery as exploration, rounds as runtime
from lts_research.lts import evidence as collector
from lts_research import guided, onboarding
from lts_research.evaluation import observer, trial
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


class Agent(test_periodic.Observed):
    draft = False

    def turn(self, *args):
        result = super().turn(*args)
        prompt = parse(args[3])
        if "choices" in prompt:
            result["answer"] = '{"key":"'+prompt["choices"][0]["key"]+'","skill":null,' \
                               '"route":"Try a finite witness","test":"Check zero and one first",' \
                               '"roles":["reducer","lean_formalizer","wiki_scout"]}'
        if "privateExploration" in prompt:
            result["answer"] = ("DRAFT" if self.draft else "INCOMPLETE")+" checked zero"
        return result


class Directed(unittest.TestCase):
    cli = test_periodic.Periodic.cli
    prepare = test_periodic.Periodic.prepare

    def setUp(self):
        test_periodic.Periodic.setUp(self)
        trial.run(self.root, None)
        self.cli("configure", "--no-token-limit")
        self.cli("confirm", "--delivery", "research-only", "--periodic")
        self.enterContext(patch.object(runtime, "prepare", collector.prepare))
        self.enterContext(patch.object(collector, "PublicEvidence", Desk))
        self.verify = self.enterContext(patch.object(collector, "prepare", side_effect=OSError("GitHub offline")))

    @contextmanager
    def connect(self, models, efforts, *, roster):
        worker = Agent("host-"+str(len(self.calls)))
        self.calls.append(worker)
        yield worker

    def test_three_hours_private_attempts_learn_and_move_on(self):
        started = time()
        events = self.cli("start", "--continuous", "--seconds", "10800")
        closed = [r for r in events if r.get("lesson")]
        self.assertEqual([r["exploration"]["key"] for r in closed], ["alpha", "statements/mo-7"])
        self.assertAlmostEqual(events[-1]["deadline"] - started, 10800, delta=30)
        for attempt in closed:
            self.assertLessEqual(attempt["deadline"] - attempt["start"], 3600)
            self.assertLess(attempt["deadline"], events[-1]["deadline"])
        self.assertEqual([r["lesson"] for r in closed], ["incomplete"]*2)
        self.assertEqual(len(closed[0]["tasks"]), 3)
        self.assertIsNone(closed[0]["pin"])
        self.assertTrue(all(r["tokens"] for r in closed))
        self.assertEqual(events[-1]["reason"], "no-eligible-target")
        self.assertEqual(campaign.recent_targets(self.root, time()), {"alpha", "statements/mo-7"})
        self.assertNotIn("experience", parse(self.calls[4].prompts[0]))
        status = self.cli("observer", "status")[0]
        self.assertEqual(status["metrics"]["attempts"], 2)
        self.assertEqual(status["roles"]["lead"]["turns"], 4)
        self.assertEqual(status["byMethod"]["proof"]["trials"], 1)
        self.assertIn("wiki", parse(self.calls[0].prompts[1])["privateExploration"]["evidence"]["missing"])
        self.assertEqual(len(list((self.root/"reports").glob("*-exploration.json"))), 2)
        self.verify.assert_not_called()
        self.assertFalse(any("delivery" in r for r in events))

    def test_draft_kept_when_github_unavailable(self):
        with patch.object(Agent, "draft", True):
            result = self.cli("start")
        self.assertEqual(result[-1]["lesson"], "unverified")
        self.assertIsNone(result[-1]["target"])
        self.assertEqual(self.verify.call_args.kwargs["target"], "alpha")
        self.assertFalse(any("delivery" in r for r in result))

    def test_verified_route_still_gets_fresh_reviewer(self):
        self.verify.side_effect = test_periodic.Periodic.prepare.__get__(self)
        with patch.object(Agent, "draft", True):
            result = self.cli("start")
        self.assertEqual(result[-1]["target"], "catalogue/alpha")
        self.assertEqual(result[-1]["lesson"], "pending")
        self.assertEqual(len(self.calls), 5)
        self.assertNotIn("checked zero", self.calls[-1].prompts[0])

    def test_observation_does_not_change_order_and_can_be_disabled(self):
        run = self.db.bind({})
        stats = observer.learn([dict(closed=True, start=0, end=60, strategy=run["searchStrategy"],
                                     exploration=dict(version=1, key="alpha"), lesson="incomplete")],
                               run["searchStrategy"])
        with patch.object(observer, "advice", return_value=stats):
            hints = exploration.shortlist(self.root, run, Desk(), set(), True, 600)
        self.assertEqual(hints["options"][0]["key"], "alpha")
        run["permissions"]["learning"] = "off"
        with patch("sqlite3.connect", side_effect=AssertionError):
            self.assertEqual(observer.advice(self.root, run), {})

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
