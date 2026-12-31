from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from lts_research.lts import collector
from lts_research.research import controller
from lts_research import guided, onboarding, project
from lts_research.cli import main
from lts_research.config import ConfigError, parse
from lts_research.store import Store
from tests.test_guided import packet
from tests.test_meter import event, totals
from lts_research.evaluation.rehearsal import Synthetic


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

    def test_embedding_requires_authority_and_enforcement(self):
        from lts_research.research import runtime
        from lts_research import preferences
        from lts_research.evaluation import trial
        from types import SimpleNamespace
        @contextmanager
        def enforce(**limits):
            self.assertFalse(limits["paid_credits"])
            self.assertEqual(limits["tokens"], 70000)
            yield scope
        scope = SimpleNamespace(included_only=False, hard_limits=True, final_receipts=True,
                                enforce=enforce, connect=self.connect)
        def run():
            return runtime.dispatch(self.root, scope, self.events.append, limits=dict(tokens=70000))
        with self.assertRaises(ConfigError):
            run()
        trial.run(self.root, "alpha")
        preferences.confirm(self.root, self.db, "research-only")
        with self.assertRaisesRegex(ConfigError, "included-only"):
            run()
        self.assertEqual(self.calls, 0)
        scope.included_only = True
        with patch.object(runtime, "prepare", self.collect):
            self.assertEqual(run(), 0)
        self.assertEqual(self.events[-1]["budget"], 70000)
        self.assertEqual(self.events[-1]["target"], "catalogue/alpha")

    def test_revoke_while_collecting_stops_before_turn(self):
        def collect(*args, **kwargs):
            result = self.collect(*args, **kwargs)
            onboarding.save(self.root, dict(onboarding.policy(self.root), reserve=40))
            return result
        data = guided.describe(self.root, self.db, "math", None)
        def current():
            if onboarding.policy(self.root) != data["policy"]:
                raise ConfigError("revoked")
        with self.assertRaisesRegex(ConfigError, "revoked"):
            controller._run(self.root, self.db, data, self.events.append, collect, self.connect, validate=current)
        self.assertFalse(self.hosts[0].prompts)
        self.assertEqual(self.events[-1]["status"], "resume-required")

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
        with patch.object(self.hosts[0], "turn", wraps=self.hosts[0].turn) as turns:
            self.assertEqual(self.simulate(), 0)
        self.assertEqual([call.args[-1] for call in turns.call_args_list], [45000, 44840, 44680])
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

    def test_two_chat_workflow_rehearsal_to_individual_receipt(self):
        from types import SimpleNamespace
        from lts_research.lts import delivery_cli
        from lts_research import journey, preferences
        from lts_research.research import runtime
        from lts_research.evaluation import trial
        from lts_research.lts.verification import UPSTREAM
        self.assertEqual(journey.route(self.root)["action"], "trial")
        trial.run(self.root, "alpha")
        self.assertEqual(journey.route(self.root)["action"], "settings")
        preferences.confirm(self.root, self.db, "autonomous")
        self.assertEqual(journey.route(self.root)["target"], "alpha")
        sent = []
        main, head = "a"*40, "b"*40
        path, owner, branch = "proofs/alpha.lean", "example", "work/alpha"
        fork = owner+"/open-math-agents"

        @contextmanager
        def enforce(**limits):
            yield host

        @contextmanager
        def contribution(record):
            candidate = record["candidate"]
            (self.root/path).write_bytes((self.root/candidate["file"]).read_bytes())
            spec = dict(owner=owner, branch=branch, head=head, origin="original", path=path,
                        file=path, sha256=candidate["sha256"])
            review = dict(path=path, sha256=spec["sha256"], revision=main, author="lead", reviewer="reviewer",
                          review="approved", scope="exact", verification="synthetic")
            evidence = dict(authorized=True, observedAt=time(), leaseUntil=time()+300, target="catalogue/alpha",
                            revision=main, review=review, screen=packet(), deskClear=True, workflowSafe=True,
                            protocolCurrent=True, stop=False)
            files = [dict(filename=path, status="added", sha=delivery_cli.blob(self.root, spec))]
            def read(repo, url):
                if url.startswith("pulls?"):
                    return [dict(number=7)] if sent else []
                if url.startswith("compare/"):
                    return dict(merge_base_commit=dict(sha=main), files=files)
                if url == "pulls/7":
                    return dict(number=7, state="open", changed_files=1,
                                head=dict(sha=head, ref=branch, repo=dict(full_name=fork)),
                                base=dict(sha=main, ref="main", repo=dict(full_name=UPSTREAM)))
                if url.startswith("pulls/7/files"):
                    return files
                if url == "git/ref/heads/main":
                    return dict(object=dict(sha=main))
                self.assertEqual((repo, url), (fork, "git/ref/heads/"+branch))
                return dict(ref="refs/heads/"+branch, object=dict(sha=head))
            def create(payload):
                sent.append(payload)
                return 7
            yield spec, evidence, SimpleNamespace(read=read, create_individual=create)

        host = SimpleNamespace(included_only=True, hard_limits=True, final_receipts=True,
                               enforce=enforce, connect=self.connect, contribution=contribution)
        for worker in self.hosts:
            def turn(*args, original=worker.turn):
                result = original(*args)
                if result["id"] == "2":
                    result["answer"] = ("theorem demo (n : ℕ) (h : 0 < n) : n ≠ 0 := by exact Nat.ne_of_gt h"
                                        if args[0] == "lead" else "APPROVE "+parse(args[3])["untrustedProposal"]["sha256"])
                return result
            worker.turn = turn
        with patch.object(runtime, "prepare", self.collect), patch("subprocess.Popen", side_effect=AssertionError):
            self.assertEqual(runtime.dispatch(self.root, host, self.events.append), 0)
        self.assertEqual(len(sent), 1)
        self.assertEqual(self.events[-2]["delivery"]["pr"], 7)
        self.assertIsNone(self.events[-2]["delivery"]["official"])
        self.assertTrue(self.events[-1]["closed"])
        self.assertIsNone(journey.route(self.root)["target"])

    def test_campaign_owns_the_new_ledger_and_stops_at_gross_cost(self):
        from types import SimpleNamespace
        from lts_research.research import campaign, runtime
        from lts_research import preferences
        from lts_research.evaluation import trial
        trial.run(self.root, None)
        preferences.confirm(self.root, self.db, "research-only")

        @contextmanager
        def enforce(**limits):
            yield host

        host = SimpleNamespace(included_only=True, hard_limits=True, final_receipts=True,
                               enforce=enforce, connect=self.connect)
        with patch.object(runtime, "prepare", self.collect):
            result = campaign.run(self.root, host, self.events.append, request="test-round",
                                  rounds=1, tokens=90000, seconds=1000, reserve=30)
        self.assertEqual(result["status"], "closed")
        self.assertEqual(result["remaining"], 89200)
        self.assertEqual(result["completed"][0]["session"], self.events[-1]["session"])
        self.assertEqual(campaign.status(self.root), result)

    def test_advisory_progress_from_real_ledger(self):
        from lts_research.evaluation.progress import progress
        self.assertFalse(progress(self.root)["rounds"])
        before = self.db.bind({})["digest"]
        self.assertEqual(self.simulate(), 0)
        data = progress(self.root)
        self.assertEqual(data["grossTokens"], 800)
        self.assertEqual(data["sessions"][0]["reviewResponses"], 1)
        self.assertIsNone(data["official"])
        self.assertEqual(before, self.db.bind({})["digest"])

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
        from lts_research.evaluation.progress import progress
        self.assertIsNone(progress(self.root)["grossTokens"])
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
        from lts_research.evaluation.progress import progress
        self.assertIsNone(progress(self.root)["grossTokens"])
        with self.assertRaises(ConfigError):
            self.simulate("alpha")
        self.assertEqual(self.calls, 1)

    def test_reducer_is_metered_and_separate_from_review(self):
        reducer = Synthetic("dependency")
        self.hosts.insert(1, reducer)
        from lts_research.research import managed
        tree = managed.tree_test
        def unresolved(graph, key):
            return tree(graph, key) | dict(unresolved=["catalogue/beta"])
        with patch.object(managed, "tree_test", unresolved):
            self.assertEqual(self.simulate(), 0)
        self.assertEqual(len(reducer.prompts), 1)
        self.assertEqual(parse(reducer.prompts[0])["dependency"], controller.Graph(packet()["snapshot"]).open("catalogue/beta"))
        self.assertIn("dependency finding", self.hosts[0].prompts[1])
        self.assertNotIn("dependency finding", self.hosts[2].prompts[0])
        self.assertEqual(self.events[-1]["tokens"], 840)
        self.assertEqual(self.events[-1]["cached"], 120)
        self.assertFalse(self.events[-2]["dependency"]["verified"])

    def test_incomplete_capture_closes_before_turn(self):
        self.assertEqual(self.simulate(collect=lambda *a, **k: dict(status="blocked")), 2)
        self.assertTrue(self.events[-1]["closed"])
        self.assertEqual(self.hosts[0].prompts, [])
