"""Offline first-statement assignments through the real controller and fake transports."""
from hashlib import sha1
import unittest
from unittest.mock import patch, Mock

from lts_research.lts import delivery_session as automatic
from lts_research.research import rounds as runtime
from lts_research.lts import evidence as collector, preflight, statements, statement_sources as sources
from lts_research import preferences
from lts_research.evaluation import trial
from lts_research.config import ConfigError, parse
from lts_research.ledger import canonical, digest
from tests import test_automatic as proof, test_evidence_collection as evidence

PREPARE = collector.prepare
NAME = "mo-123"
PATH = "statements/mo-123.lean"
ANSWER = dict(faithful=True, definitions="def twice (n : ℕ) := n + n", proposition="∀ n : ℕ, n ≤ twice n",
              **{k: "private comparison " + k for k in statements.COMPARISON})
RAW = statements.draft(canonical(ANSWER), NAME, "example")[0]
SKELETON = """import Mathlib
/-! Synthetic question -/
namespace OMA.S_mo_123
-- definitions
theorem main : sorry := by
  sorry
end OMA.S_mo_123"""


class Sources(evidence.Sources):
    body = "Original doubling question"
    answered = 0

    def guides(self, subject):
        return dict(protocol=proof.GUIDE)

    def problem(self, node):
        if node != NAME:
            return super().problem(node)
        return dict(id=node, kind="unformalized", lean="", decl="", file="", solution=None, liveAgents=0,
                    steps=[], ref=statements.reference(node), title="Twice", license="synthetic",
                    statement="Every natural is at most its double.", pending=False, solved=False, claimed=False)

    def board(self, node, revision):
        return dict(revision=revision, complete=True, matches=[], notes=[])

    def request(self, host, path):
        assert path == "/p/mo-123/agent.txt"
        return ("STATEMENT ONLY FORMALIZE: "+PATH+" "+statements.reference(NAME)).encode()

    def permit(self, *args):
        raise ConfigError("Offline atlas")

    def limit(self, seconds):
        pass

    def json(self, host, path, **params):
        if path.startswith("/api/problems/"):
            return self.problem(path.split("/")[-1])
        if path == "/api/problems":
            if params["kind"] == "known":
                return dict(items=[dict(id="example.R1.H1", kind="step", solved=False, claimed=False,
                                        liveAgents=0, pending=False, difficulty=2)])
            if params["kind"] == "open":
                return dict(items=[])
            assert params["kind"] == "unformalized"
            return dict(total=1, items=[dict(self.problem(NAME), difficulty=1)])
        assert host == "api.stackexchange.com" and params["site"] == "mathoverflow"
        if path.endswith("/comments"):
            return dict(has_more=False, items=[dict(post_id=123, body="Correction includes zero")])
        assert path == "/2.3/questions/123"
        return dict(has_more=False, items=[dict(question_id=123, answer_count=self.answered, title="Twice",
                    body=self.body, owner=dict(display_name="Example"), content_license="synthetic")])


class StatementDelivery(unittest.TestCase):
    cli = proof.Delivery.cli
    connect = proof.Delivery.connect
    github = proof.Delivery.github

    def setUp(self):
        self.sources = Sources()
        self.answer = canonical(ANSWER).decode()
        self.task = "formalize"
        blob = sha1(b"blob " + str(len(RAW)).encode() + b"\0" + RAW, usedforsecurity=False).hexdigest()
        self.enterContext(patch.multiple(proof, RAW=RAW, PATH=PATH, BLOB=blob))
        proof.Delivery.setUp(self)
        self.enterContext(patch.object(automatic.PublicEvidence, "problem", self.sources.problem))
        self.enterContext(patch.object(automatic.PublicEvidence, "json", self.sources.json))
        original = self.lead.turn

        def turn(*args):
            result = original(*args)
            if result["id"] == "1":
                result["answer"] = '{"risk":"Check zero","forecast_success":0.8,"forecast_minutes":10}'
            if result["id"] == "2":
                result["answer"] = self.answer
            return result
        self.lead.turn = turn

    def prepare(self, root, run, *, target, stage, public=None, **options):
        if public:
            public.interval = 0
        return PREPARE(root, run, target=target, stage=stage, github=evidence.GitHub(), public=self.sources, **options)

    def request(self, host, endpoint, *, query=None, attempt=None):
        if endpoint == "next":
            self.desk.append((endpoint, query))
            self.assertEqual((query["problem"], query["kind"], query["exact"]), (NAME, "formalize", 1))
            self.assertNotIn("batch", query)
            return dict(lease=proof.LEASE, problem=self.sources.problem(NAME), file=PATH,
                        task=self.task, lastNote=0, skeleton=SKELETON)
        return proof.Delivery.request(self, host, endpoint, query=query, attempt=attempt)

    def test_discovery_to_receipt(self):
        events = self.cli("start", "--statements")
        self.assertTrue(events[-1]["closed"])
        result = events[-2]["delivery"]
        self.assertEqual((result["kind"], result["pr"], result["humanReview"]), ("statement", 7, "pending"))
        self.assertIsNone(result["official"])
        self.assertEqual(self.desk[-1][1]["reason"], "submitted")
        self.assertEqual(self.wiki[-1]["final_sha"], digest(RAW))
        self.assertEqual(self.wiki[0]["forecast_success"], 0.8)
        self.assertNotIn("Check zero", str(self.wiki))
        self.assertIn(self.sources.body, self.reviewer.prompts[0])
        self.assertIn("Correction includes zero", self.reviewer.prompts[0])
        self.assertNotIn("def twice", self.reviewer.prompts[0])
        self.assertIn("def twice", self.reviewer.prompts[1])
        self.assertNotIn("private comparison", str([self.posts, self.wiki, RAW]))
        self.assertEqual(events[-3]["comparison"]["boundary"], ANSWER["boundary"])

    def test_research_only_exact_target(self):
        self.cli("confirm", "--delivery", "research-only", "--periodic")
        events = self.cli("start", "--target", PATH)
        self.assertEqual(events[-2]["target"], PATH[:-5])
        self.assertEqual(len(self.reviewer.prompts), 2)
        self.assertFalse(self.wiki or self.posts or self.desk)

    def unassigned(self, choice, mode="autonomous"):
        trial.run(self.root, None)
        self.cli("confirm", "--delivery", mode, "--periodic")
        original = self.lead.turn

        def turn(*args):
            result = original(*args)
            prompt = parse(args[3])
            if "choices" in prompt:
                keys = [item["key"] for item in prompt["choices"]]
                key = {"statement": PATH[:-5], "proof": "example.R1.H1"}.get(choice, choice)
                if len(keys) == 1:
                    key = keys[0]
                result["answer"] = canonical(dict(key=key, roles=[], skill=None, route="Use the doubling rule",
                                                  test="Check zero and one")).decode()
            elif "privateExploration" in prompt:
                result["answer"] = "DRAFT private test"
            elif result["id"] == "3":
                result["answer"] = '{"risk":"Check zero","forecast_success":0.8,"forecast_minutes":10}'
            elif result["id"] == "4":
                result["answer"] = self.answer
            return result
        self.lead.turn = turn

    def test_unindexed_question_still_requires_source_and_independent_review(self):
        self.db.bind({"searchStrategy": "quick-wins"}, action="select")
        self.unassigned("statement")
        self.sources.previous = lambda node: dict(coverage="not-indexed", pages=[])
        events = self.cli("start")
        self.assertEqual(len(self.reviewer.prompts), 2)
        self.assertEqual(events[-2]["delivery"]["humanReview"], "pending")
        self.assertIn("Correction includes zero", self.lead.prompts[1])
        self.assertIn("Twice", self.sources.queries)

    def test_auto_compares_then_submits_only_statement(self):
        self.unassigned("statement")
        self.assertTrue(self.cli("ready")[0]["mixedDiscovery"])
        events = self.cli("start")
        self.assertEqual(len(self.lead.prompts), 5)
        decision = events[-3]["selection"]
        self.assertCountEqual(decision["candidates"], ["example.R1.H1", PATH[:-5]])
        self.assertEqual(decision["kind"], "statement")
        self.assertEqual(events[-2]["delivery"]["pr"], 7)
        self.assertEqual([item["target"] for item in self.wiki], [NAME, NAME])
        self.assertNotIn(decision["reason"], str([self.wiki, self.posts, self.reviewer.prompts]))
        self.assertNotIn(evidence.KEY, self.reviewer.prompts[0])

    def test_auto_can_choose_proof_with_both_available(self):
        self.unassigned("proof", "research-only")
        self.answer = "Private test of the exact proof goal"
        events = self.cli("start")
        self.assertEqual(events[-2]["selection"]["kind"], "proof")
        self.assertEqual(events[-1]["target"], evidence.KEY)
        self.assertNotIn("Correction includes zero", self.reviewer.prompts[0])
        self.assertFalse(self.posts or self.desk or self.wiki)

    def test_invalid_choice_cannot_inject_assignment(self):
        self.unassigned("statements/mo-999.lean")
        events = self.cli("start", expected=2)
        self.assertEqual(events[-2]["status"], "skipped")
        self.assertTrue(events[-1]["closed"])
        self.assertFalse(self.posts or self.desk or self.wiki or self.reviewer.started)

    def test_old_proof_approval_does_not_enter_statement_discovery(self):
        self.unassigned("statement")
        path = self.root/preferences.CONFIRMATION
        path.write_bytes(canonical(dict(binding=parse(path.read_bytes())["binding"])))
        self.assertFalse(self.cli("ready")[0]["mixedDiscovery"])
        read = self.sources.json

        def proofs_only(host, path, **params):
            self.assertNotEqual(params.get("kind"), "unformalized")
            self.assertNotIn(NAME, path)
            return read(host, path, **params)

        with patch.object(self.sources, "json", side_effect=proofs_only), \
                patch.object(automatic.DeliverySession, "begin", side_effect=ConfigError("proof only")) as begin:
            with self.assertRaisesRegex(ConfigError, "proof only"):
                runtime.dispatch(self.root, self.connect, self.ignore)
            self.assertEqual(begin.call_args.args[1]["id"], evidence.KEY)

    def test_campaign_exclusion_selects_remaining_statement(self):
        self.unassigned("unused", "research-only")
        events = []
        runtime.dispatch(self.root, self.connect, events.append, exclude={evidence.KEY})
        self.assertEqual(events[-2]["selection"]["candidates"], [PATH[:-5]])
        self.assertFalse(self.posts or self.desk or self.wiki)

    def test_uncertain_question_kept_private(self):
        self.answer = '{"blocked":"Ambiguous domain"}'
        events = self.cli("start", "--statements")
        self.assertIsNone(events[-2]["comparison"])
        self.assertFalse(self.reviewer.started or self.posts or self.desk)

    def test_no_review_no_claim(self):
        self.approve = False
        self.cli("start", "--statements")
        self.assertFalse(self.posts or self.desk)

    def test_previous_proof_scope_does_not_expand(self):
        path = self.root/preferences.CONFIRMATION
        path.write_bytes(canonical(dict(binding=parse(path.read_bytes())["binding"])))
        self.assertEqual(self.cli("ready", "--statements")[0]["status"], "blocked")
        self.cli("start", "--statements", expected=1)
        self.assertFalse(self.calls or self.wiki or self.desk)

    def test_wrong_lease_released(self):
        self.task = "prove"
        self.held("skeleton")
        self.assertEqual(self.desk[-1][1]["reason"], "other")
        self.assertFalse(self.posts)

    def held(self, reason):
        events = []
        self.assertEqual(runtime.dispatch(self.root, self.connect, events.append, target=PATH), 0)
        self.assertTrue(events[-1]["closed"])
        self.assertFalse(events[-2]["delivery"]["submitted"])
        self.assertIn(reason, events[-2]["delivery"]["reason"])

    def test_stop_releases_before_any_branch(self):
        self.stop = True
        self.held("STOP")
        self.assertFalse(self.posts)
        self.assertEqual(self.desk[-1][1]["reason"], "other")

    def test_changed_source_before_lease(self):
        old = self.lead.turn

        def turn(*args):
            result = old(*args)
            if result["id"] == "3":
                self.sources.body = "Changed question"
            return result
        self.lead.turn = turn
        self.held("changed")
        self.assertFalse(self.desk or self.posts)

    @staticmethod
    def ignore(event):
        pass

    def test_correction_before_dispatch(self):
        changed = Sources()
        changed.body += " edited"
        with patch.object(automatic.PublicEvidence, "json", changed.json):
            self.held("changed")
        self.assertFalse(self.sent)
        self.assertEqual(self.desk[-1][1]["reason"], "other")

    def test_conflicting_batch_before_dispatch(self):
        self.inventory.return_value = [dict(number=3, state="closed", base="main", baseSha=proof.MAIN,
            filesBase=proof.MAIN, head=proof.HEAD, filesHead=proof.HEAD, changed=2,
            files=[dict(filename="other", status="added"), dict(filename=PATH, previous_filename="x", status="renamed")])]
        self.held("inventory")
        self.assertFalse(self.sent)


class Contract(unittest.TestCase):
    def test_only_statement_permits_one_hole(self):
        self.assertEqual(preflight.require_path(RAW, PATH), digest(RAW))
        for raw, path in [(RAW, "proofs/mo-123.lean"), (RAW, "statements/mo-124.lean"),
                          (RAW.replace(b"sorry", b"trivial"), PATH), (RAW.replace(b"n + n", b"sorry"), PATH),
                          (RAW.replace(b"def twice", b"axiom missing : Nat\ndef twice"), PATH),
                          (RAW.replace(b"def twice", b"set_option x true\ndef twice"), PATH)]:
            with self.assertRaises(ConfigError):
                preflight.require_path(raw, path)
        with self.assertRaises(ConfigError):
            statements.require(RAW, PATH, "other")

    def test_closed_missing_or_mismatched_source(self):
        self.assertTrue(sources.same_reference("mse-12", "https://math.stackexchange.com/questions/12/slug"))
        self.assertFalse(sources.same_reference(NAME, "https://mathoverflow.net/questions/1234"))
        public = Sources()
        public.answered = 1
        with self.assertRaises(ConfigError):
            sources.original(public, None, NAME)
        with patch.object(public, "json", return_value=dict(items=[], has_more=True)), self.assertRaises(ConfigError):
            sources.original(public, None, NAME)

    def test_sequence_uses_pinned_original_and_offset(self):
        github = Mock()
        github.read.return_value = dict(object=dict(sha=proof.MAIN))
        github.oeis_source.return_value = "%I A123456 synthetic\n%N A123456 Synthetic.\n%O A123456 1,1"
        self.assertIn("sequence", sources.original(None, github, "oeis-a123456"))
        github.oeis_source.assert_called_once_with(proof.MAIN, "seq/A123/A123456.seq")
        github.oeis_source.return_value = "%I A123456 incomplete"
        with self.assertRaises(ConfigError):
            sources.original(None, github, "oeis-a123456")

    def test_missing_page_or_reserved(self):
        public = Sources()
        self.assertIsNone(sources.collect(public, None, [NAME], proof.MAIN, {PATH}, 0)[0])
        self.assertFalse(sources.candidates(public, (PATH[:-5],)))
        with patch.object(public, "json", return_value=dict(total=1, items=[])), self.assertRaises(ConfigError):
            sources.candidates(public, ())

    def test_quick_win_ties_rotate_only_within_a_difficulty(self):
        rows = [(1, n, f"mo-{n}") for n in range(1, 10)] + [(2, 1, "mo-10")]
        initial = sources.rank_statements(rows, "a"*40)
        self.assertEqual(initial, sources.rank_statements(rows[::-1], "a"*40))
        self.assertNotEqual(initial, sources.rank_statements(rows, "b"*40))
        self.assertEqual(initial[-1], "mo-10")
        self.assertCountEqual(initial, sources.rank_statements(rows))

    def test_pagination_and_pending(self):
        public = Sources()
        rows = [dict(public.problem(NAME), id=f"mo-{n}", difficulty=n, pending=n <= 200) for n in range(1, 202)]
        with patch.object(public, "json", side_effect=[dict(total=201, items=rows[:200]),
                                                       dict(total=201, items=rows[200:])]) as get:
            self.assertEqual(sources.candidates(public, ()), ["mo-201"])
            self.assertEqual(get.call_args.kwargs["offset"], 200)

    def test_forecast_and_translation_fail_closed(self):
        with self.assertRaises(ConfigError):
            statements.screening('{"risk":"uncertain","forecast_success":1.1,"forecast_minutes":4}')
        for change in (dict(faithful=False), dict(boundary=" "), dict(proposition="Nonempty (Decidable P)"),
                       dict(proposition="∀ n : ℕ, n = n"), dict(definitions="def X := _")):
            with self.assertRaises(ConfigError):
                statements.draft(canonical(ANSWER | change), NAME, "example")
