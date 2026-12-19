from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from lts_research import collector, controller, guided, onboarding, project
from lts_research.cli import main
from lts_research.config import MODELS, ConfigError, parse
from lts_research.store import Store
from tests.test_guided import packet
from tests.test_meter import event, totals


class Synthetic:
    def __init__(self, thread):
        self.thread = thread
        self.prompts = []
        self.interrupted = self.lost = False
        self.started = False
        self.account = "synthetic"
        self.allowed = True
        self.spend_limit = self.unlimited = False
        self.credits_disabled = True
        self.receipt = True

    def start(self, model, effort, instructions):
        self.started = True
        return dict(thread=self.thread, model=model, effort=effort, serviceTier="default", isolated=True, cancellation=True,
                    extraCreditsDisabled=self.credits_disabled, limit=5,
                    models={name: list(levels) for name, levels in MODELS.items()})

    def limits(self):
        return dict(accountId=self.account, ordinaryUsageAllowed=self.allowed, rateLimits=dict(
            spendControlReached=self.spend_limit, credits=dict(hasCredits=False, unlimited=self.unlimited), primary=dict(
            usedPercent=10, windowDurationMins=10080, resetsAt=int(time())//3600*3600+7200)))

    def interrupt(self):
        self.interrupted = True

    def turn(self, thread, model, effort, prompt, limit):
        self.prompts.append(prompt)
        index = len(self.prompts)
        total = totals(120*index, 20*index, 40*index)
        for kind in ("start", "usage", "completed"):
            if not self.lost or kind != "usage":
                self.on_event(event(thread, str(index), kind, total))
        final = dict(threadId=thread, turnId=str(index), total=total) if self.receipt else None
        return dict(id=str(index), model=model, effort=effort, answer=thread+" finding "+str(index), finalUsage=final)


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
                    publicEvidence=dict(problem={"id": "alpha"}, previousAttempts={}, lemmas=[], lemmaSearchHasMore=False),
                    prior="private marker", rejected=[], obligations=[])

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

    def test_investigation_uses_collected_public_evidence_only(self):
        from tests.test_evidence_collection import GitHub, REDUCTION, REDUCTION_SOURCE, Sources
        public = Sources()
        lemma = dict(id=5, name="OMA.R_example_R1.main", file=REDUCTION, signature="H1 → H2 → True",
                     status="proved", private=False)
        public.lemmas = lambda query: dict(hits=[lemma], hasMore=True)
        public.declaration = lambda number: dict(decl=lemma)
        public.previous = lambda node: dict(pages=[dict(text="Failed public route for "+node)], coverage="unconfirmed")

        def collect(root, run, **args):
            with patch.object(collector, "local_prior", return_value={"private": "vault-only"}):
                result = collector.prepare(root, run, public=public, github=GitHub(), **args)
            result["publicEvidence"]["guides"] = {"protocol": "local-guide-marker"}
            return result

        self.assertEqual(self.simulate("example.R1.H1", collect), 0)
        lead, reviewer = self.hosts
        investigation = parse(lead.prompts[1])["publicEvidence"]
        self.assertEqual(investigation["problem"]["id"], "example.R1.H1")
        for node in ("example", "example.R1.H1"):
            self.assertEqual(investigation["previousAttempts"][node], public.previous(node))
        self.assertTrue(investigation["lemmaSearchHasMore"])
        hit, = investigation["lemmas"]
        self.assertEqual(hit["declaration"]["decl"]["signature"], lemma["signature"])
        self.assertEqual(hit["definition"], REDUCTION_SOURCE)
        self.assertEqual(hit["applicability"], "unreviewed")
        self.assertIn(REDUCTION, hit["evidence"])
        for prompt in lead.prompts + reviewer.prompts:
            self.assertNotIn("vault-only", prompt)
            self.assertNotIn("local-guide-marker", prompt)
        for prompt in [lead.prompts[0], lead.prompts[2], *reviewer.prompts]:
            self.assertNotIn("Failed public route", prompt)

    def test_large_public_payload_is_bounded_without_truncating_the_saved_evidence(self):
        large = "α→β"*5000

        def collect(*args, **kwargs):
            result = self.collect(*args, **kwargs)
            result["publicEvidence"].update(
                previousAttempts={"alpha": dict(pages=[large], coverage="unconfirmed")},
                lemmas=[dict(declaration={"name": "lemma"}, definition=large,
                             evidence="pinned-source", applicability="unreviewed")],
                unexpected="excluded-field")
            return result

        self.assertEqual(self.simulate(collect=collect), 0)
        prompt = self.hosts[0].prompts[1]
        context = parse(prompt)["publicEvidence"]
        self.assertNotIn("excluded-field", prompt)
        for field in (context["previousAttempts"]["alpha"]["pages"], context["lemmas"][0]["definition"]):
            self.assertTrue(field["truncated"])
            self.assertLessEqual(len(field["jsonPrefix"].encode()), 4096)
            self.assertIn("α→β", field["jsonPrefix"])
        self.assertEqual(context["lemmas"][0]["evidence"], "pinned-source")
        saved = parse(Path(self.events[-2]["evidence"]).read_bytes())
        self.assertEqual(saved["lemmas"][0]["definition"], large)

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
        self.assertFalse(self.hosts[0].started)

    def test_denied_or_unconfirmed_allowance_stops_before_thread_or_evidence(self):
        for field, value in (("allowed", False), ("allowed", None), ("spend_limit", True),
                             ("unlimited", True), ("account", None)):
            with self.subTest(field=field, value=value):
                self.calls = 0
                with patch.object(self.hosts[0], field, value), self.assertRaises(ConfigError):
                    self.simulate(collect=lambda *a, **k: self.fail("unexpected discovery"))
                self.assertFalse(self.hosts[0].started)
                self.assertIsNone(onboarding.last(self.root))

    def test_unverified_spending_controls_cannot_be_inferred_from_the_saved_team(self):
        self.hosts[0].credits_disabled = False
        with self.assertRaisesRegex(ConfigError, "spending controls"):
            self.simulate()
        self.assertIsNone(onboarding.last(self.root))
        self.assertFalse(self.hosts[0].prompts)

    def test_revocation_after_discovery_turn_stops_further_dispatch(self):
        lead = self.hosts[0]
        limits = lead.limits
        with patch.object(lead, "limits", side_effect=lambda: limits() | dict(ordinaryUsageAllowed=not lead.prompts)):
            with self.assertRaisesRegex(ConfigError, "ordinary usage"):
                self.simulate()
        self.assertEqual(len(lead.prompts), 1)
        self.assertFalse(self.hosts[1].started)
        self.assertEqual(self.events[-1]["status"], "resume-required")

    def test_reviewer_must_use_the_same_account(self):
        self.hosts[1].account = "different"
        with self.assertRaisesRegex(ConfigError, "Account or weekly window"):
            self.simulate()
        self.assertFalse(self.hosts[1].started)
        self.assertEqual(self.events[-1]["status"], "resume-required")

    def test_reviewer_denial_stops_before_start(self):
        self.hosts[1].allowed = False
        with self.assertRaisesRegex(ConfigError, "ordinary usage"):
            self.simulate()
        self.assertFalse(self.hosts[1].started)
        self.assertEqual(self.events[-1]["status"], "resume-required")

    def test_completed_turn_without_final_receipt_needs_recovery(self):
        self.hosts[0].receipt = False
        with self.assertRaisesRegex(ConfigError, "final usage receipt"):
            self.simulate()
        self.assertEqual(self.events[-1]["status"], "resume-required")
        self.assertIsNone(self.events[-1]["usage"])
        self.assertEqual(len(self.hosts[0].prompts), 1)
        self.assertEqual(onboarding.last(self.root)["meter"]["status"], "open")

    def test_receipt_must_match_the_last_scoped_counter(self):
        lead = self.hosts[0]
        turn = lead.turn

        def late_correction(*args):
            answer = turn(*args)
            answer["finalUsage"]["total"] = totals(220)
            return answer

        with patch.object(lead, "turn", side_effect=late_correction), self.assertRaisesRegex(ConfigError, "receipt"):
            self.simulate()
        self.assertEqual(onboarding.last(self.root)["meter"]["status"], "open")
        self.assertEqual(self.events[-1]["status"], "resume-required")

    def test_mid_turn_account_update_requires_reconciliation(self):
        lead = self.hosts[0]

        def changed(thread, *args):
            lead.on_event(event(thread, "1", "start"))
            lead.on_event(dict(method="account/rateLimits/updated", params={}))
            self.fail("continued after account update")

        with patch.object(lead, "turn", side_effect=changed), self.assertRaisesRegex(ConfigError, "limits changed"):
            self.simulate()
        self.assertTrue(lead.interrupted)
        self.assertEqual(self.events[-1]["status"], "resume-required")
        self.assertEqual(onboarding.last(self.root)["meter"]["status"], "open")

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
