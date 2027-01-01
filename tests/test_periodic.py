"""Exercise the real auto entry with a synthetic Codex stdio boundary."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research import journey, onboarding, preferences, project
from lts_research.evaluation import trial
from lts_research.research import rounds as runtime
from lts_research.cli import main
from lts_research.config import MODELS, ConfigError, parse
from lts_research.store import Store


class Observed(trial.Synthetic):
    available_models = {name: list(levels) for name, levels in MODELS.items()}
    balance = 90

    def start(self, *args):
        super().start(*args)
        return self.thread

    def limits(self):
        raw = super().limits()
        raw["rateLimits"]["primary"]["usedPercent"] = 100-self.balance
        return raw

    def turn(self, *args):
        answer = super().turn(*args)
        counters = answer.pop("finalUsage")["total"]
        answer["totals"] = dict(input=counters["inputTokens"], cached=counters["cachedInputTokens"],
                                output=counters["outputTokens"])
        return answer


class Periodic(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()/"project"
        onboarding.install(self.root, dict(tokens=90000))
        trial.run(self.root, "alpha")
        self.db = self.enterContext(Store(project.settings(self.root)))
        self.lead, self.reviewer = Observed("main"), Observed("reviewer")
        self.calls = []
        self.collect = self.enterContext(patch.object(runtime, "prepare", self.prepare))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))
        self.cli("confirm", "--delivery", "research-only", "--periodic")

    @contextmanager
    def connect(self, models, efforts, *, roster):
        self.assertIn("proof_reviewer", roster["specialists"])
        self.calls.append(models)
        yield (self.lead, self.reviewer)[len(self.calls)-1]

    def prepare(self, root, run, *, target, stage):
        self.assertEqual(target, "alpha")
        return dict(status="prepared", target="catalogue/alpha", packet=trial.packet(),
                    firstQuestion="What remains?", rejected=[], obligations=[],
                    publicEvidence=dict(problem={}, previousAttempts={}, lemmas=[], lemmaSearchHasMore=False))

    def cli(self, *args, expected=0):
        if args[0] != "start":
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(["--project", str(self.root), *args]), expected)
            return [parse(line) for line in out.getvalue().splitlines()]
        events = []
        changes = {k: int(args[args.index("--"+k)+1]) for k in ("tokens", "seconds", "reserve") if "--"+k in args}
        target = args[1] if len(args)>1 and not args[1].startswith("--") else None
        try:
            if not journey.route(self.root)["periodic"]:
                events.append(dict(started=False))
                code = 2
            else:
                code = runtime.dispatch(self.root, self.connect, events.append, target=target, limits=changes,
                                        archive_authorized="--archive-authorized" in args)
        except runtime.ReserveReached as exc:
            events.append(dict(status="blocked", mode="auto", periodic=True, remaining=exc.balance,
                               nextAction=str(exc), started=False))
            code = 2
        except ConfigError:
            if expected != 1:
                raise
            code = 1
        self.assertEqual(code, expected)
        return events

    def test_auto_uses_observations_and_preserves_target(self):
        self.assertTrue(journey.route(self.root)["periodic"])
        self.assertEqual(self.cli("ready")[0]["budgetControl"], "periodic")
        events = self.cli("start")
        self.assertFalse(events[0]["deliveryTransport"])
        self.assertEqual(events[-1]["target"], "catalogue/alpha")
        self.assertTrue(events[-1]["periodic"] and events[-1]["closed"])
        self.assertEqual(events[-1]["tokens"], 700)
        self.assertGreater(self.lead.turn_timeout, 90)
        self.assertGreater(self.reviewer.turn_timeout, 90)
        self.assertEqual((len(self.lead.prompts), len(self.reviewer.prompts)), (3, 2))

    def uncapped(self):
        self.cli("configure", "--no-token-limit")
        self.assertEqual(journey.route(self.root)["action"], "settings")
        self.cli("confirm", "--delivery", "research-only", "--periodic")

    def test_weekly_control_preserves_accounting_and_review(self):
        self.uncapped()
        self.assertFalse(self.cli("next")[0]["projectApproved"])
        self.assertTrue(self.cli("ready")[0]["independentReview"]["fits"])
        self.assertFalse(self.cli("ready", "--tokens", "5000")[0]["independentReview"]["fits"])
        self.cli("start", expected=2)
        with self.assertRaises(ConfigError):
            runtime.dispatch(self.root, object(), self.fail)
        self.assertFalse(self.calls)
        result = self.cli("start")[-1]
        self.assertIsNone(result["budget"])
        self.assertFalse(result["overrun"])
        self.assertEqual((result["tokens"], result["cached"]), (700, 100))
        self.assertEqual(len(self.reviewer.prompts), 2)

    def test_optional_one_round_ceiling_is_enforced(self):
        self.uncapped()
        result = self.cli("start", "--tokens", "5000")[-1]
        self.assertEqual(result["budget"], 5000)
        self.assertFalse(self.reviewer.started)
        self.assertIsNone(onboarding.policy(self.root)["tokens"])

    def test_no_individual_ceiling_even_on_review_revision(self):
        self.uncapped()
        original = trial.totals
        def large(n, cached=20, out=40):
            return original(n*140, cached, out)
        with patch.object(trial, "totals", large), patch.object(
                self.reviewer, "turn", wraps=self.reviewer.turn) as turns:
            result = self.cli("start")[-1]
        task, = result["tasks"].values()
        self.assertEqual([c.args[-1] for c in turns.call_args_list], [None, None])
        self.assertTrue(task["cost"] > 20500 and task["status"] == "ok")
        self.assertIsNone(task["reserved"])
        self.assertIsNone(task["workTokens"])
        self.assertIsNone(parse(self.reviewer.prompts[-1])["remaining"])
        self.assertEqual(result["tokens"]+result["cached"], 84200)
        self.assertFalse(result["overrun"])

    def test_optional_cap_is_shared_including_cache(self):
        self.uncapped()
        with patch.object(self.reviewer, "turn", wraps=self.reviewer.turn) as review, patch.object(
                self.lead, "turn", wraps=self.lead.turn) as lead:
            result = self.cli("start", "--tokens", "30000")[-1]
        self.assertEqual([c.args[-1] for c in lead.call_args_list], [30000, 30000, 29680])
        self.assertEqual([c.args[-1] for c in review.call_args_list], [29680, 29680])
        self.assertEqual(result["tokens"]+result["cached"], 800)
        self.assertTrue(result["closed"])

    def test_shared_gross_overrun_still_stops(self):
        self.uncapped()
        self.cli("start", "--tokens", "155", expected=1)
        self.assertTrue(onboarding.last(self.root)["meter"]["overrun"])
        self.assertFalse(self.reviewer.started)

    def test_uncapped_stops_on_weekly_floor(self):
        self.uncapped()
        self.assert_floor_stop()

    def test_uncapped_requires_measured_balance(self):
        self.uncapped()
        self.assert_limits_block_start()

    def test_at_floor_and_stricter_assignment_do_not_start(self):
        for floor in (30, 55):
            self.calls.clear()
            self.lead.balance = floor
            result = self.cli("start", "--reserve", str(floor), expected=2)
            self.assertFalse(result[-1]["started"])
            self.assertFalse(self.lead.started)
            self.assertIsNone(onboarding.last(self.root))

    def test_crossing_reserve_closes_after_one_turn(self):
        self.assert_floor_stop()

    def assert_floor_stop(self):
        limits = self.lead.limits
        def read():
            self.lead.balance = 29 if self.lead.prompts else 31
            return limits()
        with patch.object(self.lead, "limits", read):
            event = self.cli("start", expected=2)[-1]
        self.assertTrue(event["closed"])
        self.assertEqual((event["reason"], event["closing"], event["tokens"]), ("weekly-reserve", 29, 140))
        self.assertEqual(len(self.lead.prompts), 1)
        self.assertFalse(self.reviewer.started)

    def test_reviewer_at_floor_releases_reservation(self):
        self.reviewer.balance = 30
        result = self.cli("start", expected=2)[-1]
        self.assertTrue(result["closed"])
        self.assertFalse(self.reviewer.started)
        self.assertIsNone(result["tokens"])

    def test_approval_is_specific_and_not_inferred(self):
        preferences.confirm(self.root, self.db, "research-only")
        self.assertFalse(journey.route(self.root)["periodic"])
        self.assertFalse(self.cli("start", expected=2)[-1]["started"])
        self.assertFalse(self.calls)
        with self.assertRaises(ConfigError):
            runtime.dispatch(self.root, self.connect, self.fail)

    def test_campaign_blocked_before_first_session_does_not_consume_tokens(self):
        from lts_research.research import campaign
        self.uncapped()
        trial.run(self.root, None)
        preferences.confirm(self.root, self.db, "research-only", periodic=True)
        self.lead.balance = 30
        result = campaign.run(self.root, self.connect, self.fail_if_started, request="weekly", rounds=2,
                              tokens=100000, seconds=1000, reserve=30)
        self.assertEqual((result["status"], result["reason"], result["remaining"]),
                         ("closed", "weekly-reserve", 100000))
        self.assertFalse(self.lead.started)
        self.assertIsNone(onboarding.last(self.root))

    def test_changed_observation_leaves_usage_open(self):
        turn = self.lead.turn
        def wrong(*args):
            result = turn(*args)
            result["totals"]["input"] += 10
            return result
        with patch.object(self.lead, "turn", wrong), self.assertRaisesRegex(ConfigError, "Observed usage"):
            runtime.dispatch(self.root, self.connect, lambda event: None)
        self.assertEqual(journey.route(self.root)["action"], "resume-required")
        self.assertFalse(self.reviewer.started)

    def test_paid_or_unknown_limits_never_start(self):
        self.assert_limits_block_start()

    def assert_limits_block_start(self):
        for limits in ({}, dict(ordinaryUsageAllowed=True, rateLimits=dict(credits=dict(hasCredits=True)))):
            self.calls.clear()
            with patch.object(self.lead, "limits", return_value=limits), self.assertRaises(ConfigError):
                runtime.dispatch(self.root, self.connect, self.fail_if_started)
            self.assertFalse(self.lead.started)
            self.assertIsNone(onboarding.last(self.root))

    def fail_if_started(self, event):
        self.assertNotIn("session", event)
