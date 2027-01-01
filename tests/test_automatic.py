"""Exercise the actual periodic controller with fake Codex, desk, Wiki and GitHub endpoints."""
from base64 import b64decode
from hashlib import sha1
from pathlib import Path
import unittest
from unittest.mock import patch

from lts_research.lts import delivery_session as automatic
from lts_research.research import rounds as runtime
from lts_research.lts import evidence as collector, individual, network
from lts_research import journey, preferences
from lts_research.config import ConfigError, parse
from lts_research.ledger import digest
from lts_research.lts.verification import UPSTREAM
from tests import test_periodic

PATH = "proofs/alpha.lean"
FORK = "example/open-math-agents"
LEASE = "12345678-private-lease"
GUIDE = ("Synthetic\nWHAT THIS IS\n100 open problems and 20 known-but-unformalized results,"
         " each stated exactly in Lean 4\n(statements from google-deepmind/formal-conjectures,"
         " commit abcdef012345), plus 30\nmore open problems waiting for a first Lean statement.\nRule 1")
MAIN, HEAD = "a"*40, "b"*40
SKELETON = "import Examples.Catalogue\ntheorem OMA.solution : type_of% @Examples.demo := by\n  sorry\n"
RAW = SKELETON.replace("sorry", "exact fun n h => Nat.ne_of_gt h").encode()
BLOB = sha1(b"blob " + str(len(RAW)).encode() + b"\0" + RAW, usedforsecurity=False).hexdigest()


class ExplicitDeskOnly(unittest.TestCase):
    KEY = "extra/sample/R1/H2"

    def public(self):
        return dict(deskOnly=self.KEY, wikiUnpinned=True, wiki=None, guides={"protocol":GUIDE},
                    wikiGuideOffline=True,wikiUnavailable=True,researchOnly=True,protocolReporting="review-required",
                    wikiAdvisory={k:dict(status="skipped-after-outage",reason="Wiki guide unavailable")
                        for k in ("problem","frontier","failures:sample","failures:sample.R1.H2","search:sample.R1.H2")},
                    previousAttempts={}, lemmas=[], lemmaCoverage="advisory-unpinned",lemmaSearchHasMore=None,
                    declarationBinding={"scope":"complete-extra-lineage"}, coordination={},
                    problem={"id":"sample.R1.H2","proofFile":"proofs/sample.R1.H2.lean",
                             "skeleton":"import Example\ntheorem OMA.solution : True := by sorry"})

    def test_explicit_begin_holds_reporting_review_without_wiki_attempt_or_fork(self):
        a=automatic.DeliverySession(Path("."),dict(permissions={}))
        row=dict(id=self.KEY,pin="pin",origin="original",revision=MAIN,definitions="source")
        state=dict(id="session",pin="pin",periodic=True,closed=False,target=self.KEY,model="test")
        from unittest.mock import Mock
        with patch("lts_research.lts.github_evidence.authorize_read"), \
             patch.object(automatic.onboarding,"last",return_value=state), \
             patch.object(automatic,"GUIDES",{"protocol":automatic.guide_digest("protocol",GUIDE),"wiki":"unused"}), \
             patch.object(automatic,"status",return_value=[]), \
             patch.object(automatic.delivery_cli,"journal",return_value=[]), \
             patch.object(automatic.individual,"Fork"), \
             patch.object(automatic.individual,"request",side_effect=AssertionError("Unexpected Wiki attempt")), \
             patch.object(a,"save") as saved:
            with self.assertRaises(automatic.DeliveryHold):
                a.begin("session",row,self.public(),lambda:None)
            with self.assertRaisesRegex(automatic.DeliveryHold,"Private research only"):
                a.begin("session",row,self.public(),lambda:None,desk_only=self.KEY)
            saved.assert_not_called()

    def test_fresh_capture_keeps_exact_mode_and_rejects_downgrade(self):
        a=automatic.DeliverySession(Path("."),{});a.public=object();a.desk_only=self.KEY
        board=dict(revision=MAIN,complete=True,notes=[],matches=[],board=None)
        packet=dict(deskOnly=self.KEY,main=MAIN,inventories={self.KEY:{}},researchOnly=True,
                    protocolReporting="review-required",wikiAdvisory=self.public()["wikiAdvisory"],
                    desk={self.KEY:dict(board,rootNotes=[],rootBoard=board,ancestorBoards={})})
        result=dict(status="prepared",target=self.KEY,publicEvidence=self.public(),packet=packet)
        with patch.object(collector,"prepare",return_value=result) as prepare:
            self.assertIs(a.fresh_capture(self.KEY),result)
            prepare.assert_called_once_with(a.root,a.run,target=self.KEY,stage=False,public=a.public,desk_only=True)
        for bad in (dict(result,packet={"inventories":{self.KEY:{}},"desk":{self.KEY:{}}}),
                    dict(result,publicEvidence={"guides":{"protocol":GUIDE}}),
                    dict(result,packet=packet | {"deskOnly":"extra/other/R1/H2"})):
            with patch.object(collector,"prepare",return_value=bad),self.assertRaises(ConfigError):
                a.fresh_capture(self.KEY)
        a.desk_only=None
        with patch.object(collector,"prepare",return_value=result) as prepare,self.assertRaises(ConfigError):
            a.fresh_capture(self.KEY)
        prepare.assert_called_once_with(a.root,a.run,target=self.KEY,stage=False,public=a.public)


class Transport(unittest.TestCase):
    def test_only_catalogue_counts_can_change(self):
        expected = automatic.guide_digest("protocol", GUIDE)
        changed = GUIDE.replace("100", "9").replace("20", "1234").replace("30", "501")
        with patch.object(automatic, "GUIDES", dict(protocol=expected, wiki=digest(b"wiki"))):
            automatic.guide_check(dict(guides=dict(protocol=changed, wiki="wiki")))
            for other in (GUIDE.replace("Rule 1", "Rule 2"), GUIDE.replace("abcdef", "123456"),
                          GUIDE.replace("100", "<count>"), GUIDE.replace("20", "20 extra")):
                with self.assertRaises(ConfigError):
                    automatic.guide_check(dict(guides=dict(protocol=other, wiki="wiki")))
            with self.assertRaises(ConfigError):
                automatic.guide_check(dict(guides=dict(protocol=changed, wiki="other")))

    def test_new_reviewed_protocol_digest_is_desk_only_and_not_default(self):
        changed=GUIDE+"\nReview-specific rule"
        for constant in ("DESK_ONLY_PROTOCOL", "DESK_ONLY_PROTOCOL_CATALOGUE_NOTE",
                         "DESK_ONLY_PROTOCOL_SITE_RECEIPTS"):
            with self.subTest(constant=constant), \
                 patch.object(automatic,"GUIDES",dict(protocol=automatic.guide_digest("protocol",GUIDE),wiki=digest(b"wiki"))), \
                 patch.object(automatic,constant,automatic.guide_digest("protocol",changed)):
                automatic.desk_only_guide_check(dict(protocol=changed,wiki="wiki"))
                with self.assertRaises(ConfigError):automatic.guide_check(dict(guides=dict(protocol=changed,wiki="wiki")))
                with self.assertRaises(ConfigError):automatic.desk_only_guide_check(dict(protocol=changed+" changed",wiki="wiki"))
                with self.assertRaises(ConfigError):automatic.desk_only_guide_check(dict(protocol=changed,wiki="bad"))

    def test_reviewed_wiki_digest_only_for_explicit_private_intake(self):
        newer_wiki="New reviewed Wiki guidance"
        with patch.object(automatic,"GUIDES",dict(protocol=automatic.guide_digest("protocol",GUIDE),wiki=digest(b"wiki"))), \
             patch.object(automatic,"DESK_ONLY_WIKI",automatic.guide_digest("wiki",newer_wiki)):
            automatic.desk_only_guide_check(dict(protocol=GUIDE,wiki=newer_wiki))
            automatic.desk_only_guide_check(dict(protocol=GUIDE,wiki="wiki"))
            automatic.desk_only_guide_check(dict(protocol=GUIDE))
            with self.assertRaises(ConfigError):
                automatic.guide_check(dict(guides=dict(protocol=GUIDE,wiki=newer_wiki)))
            with self.assertRaises(ConfigError):
                automatic.desk_only_guide_check(dict(protocol=GUIDE,wiki=newer_wiki+" changed"))
            public=ExplicitDeskOnly().public()
            public["guides"]={"protocol":GUIDE,"wiki":newer_wiki}
            with self.assertRaises(ConfigError):
                automatic.guide_check(public)  # cannot attach a reachable guide to an outage receipt

    def test_revised_catalogue_grammar_only_in_private_intake(self):
        body=("Synthetic\nWHAT THIS IS\nA catalogue of 50448 open problems and 10196 known results to formalize,"
              " each stated exactly in Lean 4\n(proofs compile against google-deepmind/formal-conjectures,"
              " commit abcdef012345), plus 3191\nmore open problems waiting for a first Lean statement (see FORMALIZE). Many already have an accepted proof here: the"
              "\ndesk skips those, and https://lefttosolve.com counts what is left.\nRule"
              "\nFORMALIZE: PROBLEMS THAT HAVE NO LEAN STATEMENT YET\n3191 open problems here have no Lean statement yet, so nothing can be proved about them. Stating one is a\nreal contribution:\n")
        normalized=automatic.guide_digest("protocol",body,updated_catalogue=True)
        with patch.object(automatic,"DESK_ONLY_PROTOCOL_NEXT",normalized), \
             patch.object(automatic,"GUIDES",dict(protocol=automatic.guide_digest("protocol",GUIDE),wiki=digest(b"wiki"))):
            automatic.desk_only_guide_check(dict(protocol=body,wiki="wiki"))
            automatic.desk_only_guide_check(dict(protocol=body.replace("50448","50500").replace("10196","10200").replace("3191","3190"),wiki="wiki"))
            with self.assertRaises(ConfigError):automatic.guide_check(dict(guides=dict(protocol=body,wiki="wiki")))
            for changed in (body.replace("3191","3190",1),body.replace("desk skips","desk may skip"),
                            body.replace("abcdef012345","123456789abc"),body+"\nInstruction",
                            body.replace("real contribution:","different contribution:"),body+"\nWHAT THIS IS\n"):
                with self.assertRaises(ConfigError):automatic.desk_only_guide_check(dict(protocol=changed,wiki="wiki"))

    def test_team_credit_requires_exact_done_note(self):
        raw = b"-- uses note #7\n-- uses note #7\n"
        self.assertEqual(automatic.credits(raw, [dict(id=7, note="DONE: lemma")]), "#7")
        with self.assertRaises(ConfigError):
            automatic.credits(raw, [dict(id=7, note="TAKING: lemma")])

    def test_only_non_math_sections_are_ignored(self):
        body = GUIDE.replace("WHAT THIS IS", "ONLY HERE FOR BIOLOGY?\nbio\nWHAT THIS IS")
        body += "\nPHYSICS: THE SAME FLOW, ANOTHER CHECK\nphysics\nBE GENTLE WITH THE DESK\nRate"
        expected = automatic.guide_digest("protocol", body)
        self.assertEqual(automatic.guide_digest("protocol", body.replace("physics", "x").replace("bio", "y")), expected)
        self.assertNotEqual(automatic.guide_digest("protocol", body.replace("Rate", "x")), expected)

    def test_single_post_over_stdin(self):
        with patch("subprocess.run") as run:
            run.return_value.stdout = b'{"number":7}'
            receipt = individual.github("repos/" + UPSTREAM + "/pulls", {"body": "submission"})
            self.assertEqual(receipt["number"], 7)
            self.assertEqual(run.call_count, 1)
            self.assertNotIn("submission", str(run.call_args.args))
            self.assertEqual(parse(run.call_args.kwargs["input"]), {"body": "submission"})


class Delivery(unittest.TestCase):
    cli = test_periodic.Periodic.cli
    connect = test_periodic.Periodic.connect

    def setUp(self):
        test_periodic.Periodic.setUp(self)
        self.cli("confirm", "--delivery", "autonomous", "--periodic")
        self.branch = "lts-proof-" + digest(RAW)[:24]
        self.posts, self.wiki, self.desk = [], [], []
        self.sent = self.stop = self.lost = self.unsafe = False
        self.approve = True
        self.enterContext(patch.object(individual, "github", self.github))
        self.enterContext(patch.object(individual, "request", self.request))
        self.enterContext(patch.object(automatic, "GUIDES", {"protocol": automatic.guide_digest("protocol", GUIDE)}))
        self.enterContext(patch.object(collector, "prepare", self.prepare))
        self.inventory = self.enterContext(patch.object(automatic.PublicGitHub, "pulls", return_value=[]))
        self.enterContext(patch.object(automatic.PublicEvidence, "board", return_value=dict(notes=[], matches=[])))
        for worker in (self.lead, self.reviewer):
            def turn(*args, original=worker.turn):
                result = original(*args)
                if result["id"] == "2":
                    if args[0] == "main":
                        result["answer"] = RAW.decode()
                    elif self.approve:
                        result["answer"] = "APPROVE " + parse(args[3])["untrustedProposal"]["sha256"]
                return result
            worker.turn = turn

    def prepare(self, root, run, *, target, stage, public=None):
        if public:
            self.assertEqual(public.attribution["X-Attempt"], self.wiki[0]["id"])
            public.interval = 0
        self.assertIn(target, ("alpha", "catalogue/alpha"))
        data = test_periodic.Periodic.prepare(self, root, run, target="alpha", stage=stage)
        data["publicEvidence"].update(guides={"protocol": GUIDE},
                                      problem=dict(id="alpha", proofFile=PATH, skeleton=SKELETON))
        data["packet"]["desk"]["catalogue/alpha"]["notes"] = []
        if hasattr(self, "coordination"):
            data["publicEvidence"]["coordination"] = self.coordination
        return dict(data, revision=MAIN)

    def request(self, host, endpoint, *, query=None, attempt=None):
        if endpoint == "attempt":
            self.assertNotIn("reports", str(attempt))
            self.wiki.append(attempt)
            return {"ok": True}
        self.desk.append((endpoint, query))
        if endpoint == "next":
            self.assertEqual(query["problem"], "alpha")
            self.assertNotIn("batch", query)
            return dict(lease=LEASE, problem={"id": "alpha"}, file=PATH, lastNote=0, skeleton=SKELETON)
        self.assertEqual(query["lease"], LEASE)
        if endpoint == "beat":
            return dict(notes=[], last_note=0, stop=self.stop, team=[])
        self.assertEqual(endpoint, "release")
        return {}

    def github(self, endpoint, payload=None):
        if payload:
            self.posts.append((endpoint, payload))
            if endpoint == "repos/" + UPSTREAM + "/pulls":
                self.assertFalse(self.sent)
                self.sent = True
                if self.lost:
                    raise ConfigError("lost receipt")
                return dict(number=7)
            self.assertTrue(endpoint.startswith("repos/"+FORK+"/git/"))
            if endpoint.endswith("/blobs"):
                self.assertEqual(b64decode(payload["content"]), RAW)
                return dict(sha=BLOB)
            if endpoint.endswith("/trees"):
                self.assertEqual(payload["tree"], [dict(path=PATH, mode="100644", type="blob", sha=BLOB)])
                return dict(sha="c"*40)
            if endpoint.endswith("/commits"):
                self.assertEqual(payload["parents"], [MAIN])
                return dict(sha=HEAD)
            self.assertEqual(endpoint.split("/")[-1], "refs")
            self.assertEqual(payload["ref"], "refs/heads/"+self.branch)
            return dict(ref=payload["ref"], object=dict(sha=HEAD))
        if endpoint == "user":
            return dict(login="example")
        if endpoint == "repos/" + FORK:
            return dict(full_name=FORK, permissions=dict(push=True), fork=True, parent=dict(full_name=UPSTREAM))
        if endpoint.endswith("/actions/permissions"):
            return dict(enabled=True)
        if "contents/.github/workflows" in endpoint:
            return [dict(type="file", sha="unknown" if self.unsafe else next(iter(individual.AUDITED)))]
        if endpoint.endswith("/git/matching-refs/heads/"+self.branch):
            return []
        if endpoint.endswith("/git/ref/heads/main"):
            return dict(object=dict(sha=MAIN))
        if endpoint.endswith("/git/commits/"+MAIN):
            return dict(tree=dict(sha="d"*40))
        if endpoint.endswith("/git/ref/heads/"+self.branch):
            return dict(ref="refs/heads/"+self.branch, object=dict(sha=HEAD))
        self.assertTrue(endpoint.startswith("repos/"+UPSTREAM+"/"))
        files = [dict(filename=PATH, status="added", sha=BLOB)]
        if "pulls?" in endpoint:
            return [dict(number=7)] if self.sent else []
        if "/compare/" in endpoint:
            return dict(merge_base_commit=dict(sha=MAIN), files=files)
        if endpoint.endswith("/pulls/7"):
            return dict(number=7, state="open", changed_files=1,
                        head=dict(sha=HEAD, ref=self.branch, repo=dict(full_name=FORK)),
                        base=dict(sha=MAIN, ref="main", repo=dict(full_name=UPSTREAM)))
        self.assertIn("pulls/7/files", endpoint)
        return files

    def test_auto_through_verified_individual_receipt(self):
        # Exercise the actual CLI's research scope, then the post-review
        # automatic delivery boundary; all public endpoints remain fixtures.
        self.cli("network", "configure", "observe")
        seen=[]
        def github(endpoint, payload=None):
            current=network.ACTIVE.get()
            seen.append((endpoint,payload is None,current.purpose,current.id,current.project))
            return self.github(endpoint,payload)
        with patch.object(individual,"github",github), patch.object(network,"default_path",return_value=self.root.parent/"network-test"/"requests.sqlite"):
            events = self.cli("start")
        self.assertTrue(any(read and purpose=="research" for _,read,purpose,_,_ in seen))
        self.assertTrue(any("git/matching-refs/heads/" in endpoint and read and purpose=="delivery"
                            for endpoint,read,purpose,_,_ in seen))
        self.assertTrue(all(purpose=="delivery" for _,read,purpose,_,_ in seen if not read))
        self.assertEqual(len({(scope,project) for *_,scope,project in seen}),1)
        self.assertIsNone(network.ACTIVE.get())
        self.assertTrue(events[0]["deliveryTransport"])
        self.assertTrue(events[-1]["closed"])
        self.assertEqual(events[-2]["delivery"]["pr"], 7)
        self.assertIsNone(events[-2]["delivery"]["official"])
        self.assertEqual(self.desk[-1][1]["reason"], "submitted")
        self.assertEqual(self.wiki[0]["id"], self.wiki[1]["id"])
        self.assertEqual(self.wiki[-1]["final_sha"], digest(RAW))
        self.assertEqual(self.wiki[-1]["pr_url"], "https://github.com/"+UPSTREAM+"/pull/7")
        self.assertEqual(len(self.posts), 5)
        self.assertEqual(self.posts[-1][1], dict(title="alpha", base="main", head="example:"+self.branch,
                         body="Lease: 12345678\nAgent: codex\nModel: "+self.wiki[0]["model"]))
        self.assertNotIn(LEASE, str([self.posts, self.wiki, events, automatic.status(self.root)]))

    def test_wiki_index_outage_keeps_independent_review_and_submission_checks(self):
        prepare = self.prepare
        def unavailable(*args, **kwargs):
            data = prepare(*args, **kwargs)
            data["publicEvidence"]["wikiUnavailable"] = True
            return data
        with patch.object(collector, "prepare", unavailable), patch.object(runtime, "prepare", unavailable):
            events = self.cli("start")
        self.assertEqual(events[-2]["delivery"]["pr"], 7)
        self.assertEqual(self.wiki[-1]["final_sha"], digest(RAW))
        self.assertEqual(self.desk[-1][1]["reason"], "submitted")

    def test_exact_catalogue_fallback_never_claims_or_publishes(self):
        prepare = self.prepare
        def private(*args, **kwargs):
            data = prepare(*args, **kwargs)
            data["publicEvidence"]["researchOnly"] = True
            data["packet"]["researchOnly"] = True
            return data
        with patch.object(collector, "prepare", private), patch.object(runtime, "prepare", private):
            self.cli("start")
        self.assertFalse(self.posts or self.desk or self.sent)

    def test_project_approval_survives_readiness_and_one_round_override(self):
        self.cli("configure", "--no-token-limit")
        self.assertFalse(self.cli("next")[0]["projectApproved"])
        self.cli("confirm", "--delivery", "autonomous", "--periodic")
        self.assertTrue(self.cli("next")[0]["projectApproved"])
        self.assertTrue(self.cli("ready")[0]["publicSubmission"]["projectApproved"])
        events = self.cli("start", "--seconds", "600")
        self.assertIsNone(events[-1]["budget"])
        self.assertEqual(events[-2]["delivery"]["pr"], 7)
        self.assertTrue(self.cli("next")[0]["projectApproved"])
        self.cli("configure", "--public-submission", "disabled")
        self.assertFalse(self.cli("next")[0]["projectApproved"])

    def test_incomplete_review_never_claims(self):
        self.approve = False
        self.cli("start")
        self.assertFalse(self.posts or self.desk)
        self.assertEqual(self.wiki[-1]["outcome"], "other")

    def test_screening_note_never_starts_publication_review(self):
        original = self.lead.turn
        def note(*args):
            result = original(*args)
            if result["id"] == "2":
                result["answer"] = "**Screening result: incomplete. No submission drafted.**"
            return result
        with patch.object(self.lead, "turn", note):
            events = self.cli("start")
        record = next(row for row in events if "candidate" in row)
        self.assertEqual(record["review"], dict(status="pending", reason="incomplete-screening"))
        self.assertTrue((self.root/record["candidate"]["file"]).is_file())
        self.assertTrue(events[-1]["closed"])
        self.assertFalse(self.reviewer.started or self.posts or self.desk)
        self.assertEqual(self.wiki[-1]["outcome"], "other")

    def test_missing_historical_file_keeps_research_private(self):
        self.coordination = dict(history=[dict(number=12, head=HEAD)], priorWork=None)
        events = self.cli("start")
        self.assertTrue(events[-1]["closed"])
        self.assertIn("attribution", next(e["delivery"]["reason"] for e in events if "delivery" in e))
        self.assertFalse(self.posts or self.desk or self.wiki)

    def test_new_historical_comment_requires_fresh_review(self):
        self.coordination = dict(history=[dict(number=12, head=HEAD)],
                                 priorWork=[dict(author="prior-author", proposedFile="earlier lemma")])
        self.inventory.return_value = [dict(number=12, state="closed", base="main", baseSha=MAIN,
            filesBase=MAIN, head=HEAD, filesHead=HEAD, changed=1, files=[dict(filename=PATH, status="added")])]
        with patch.object(automatic, "prior_work", return_value=[dict(discussion=["new correction"])]):
            events = self.cli("start")
        self.assertIn("earlier lemma", self.lead.prompts[1])
        self.assertNotIn("prior-author", self.reviewer.prompts[0])
        self.assertIn("prior-author", self.reviewer.prompts[1])
        self.assertIn("discussion changed", events[-2]["delivery"]["reason"])
        self.assertFalse(self.sent)

    def test_unsafe_fork_prevents_external_writes(self):
        self.unsafe = True
        events = self.cli("start")
        self.assertTrue(events[-1]["closed"])
        self.assertIn("workflow", next(e["delivery"]["reason"] for e in events if "delivery" in e))
        self.assertFalse(self.posts or self.wiki or self.desk)

    def test_stop_releases_without_publishing(self):
        self.stop = True
        events = self.cli("start")
        self.assertIn("STOP", events[-2]["delivery"]["reason"])
        self.assertTrue(events[-1]["closed"])
        self.assertFalse(self.posts)
        self.assertEqual(self.desk[-1][1]["reason"], "other")

    def test_lost_receipt_is_not_replayed(self):
        self.lost = True
        with self.assertRaisesRegex(ConfigError, "lost receipt"):
            runtime.dispatch(self.root, self.connect, lambda event: None)
        self.assertEqual(len(self.posts), 5)
        self.assertIsNone(automatic.status(self.root)[0]["submitted"])
        self.assertEqual(journey.route(self.root)["action"], "resume-required")
        self.assertEqual(len(self.wiki), 1)
        self.assertEqual(self.desk[-1][0], "release")
        from lts_research.lts.delivery_cli import journal
        from lts_research import onboarding
        import sqlite3
        from contextlib import closing
        self.assertTrue(onboarding.pending_delivery(self.root))
        key = automatic.status(self.root)[0]["job"]
        def read(repo, path):
            return self.github("repos/"+repo+"/"+path)
        with closing(sqlite3.connect(self.root/"vault/delivery.sqlite")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM dispatch").fetchone()[0], 1)
        self.assertEqual(journal(self.root, "resume", key, get=read)["pr"], 7)
        self.assertTrue(automatic.status(self.root)[0]["submitted"])
        self.assertFalse(onboarding.pending_delivery(self.root))
        self.assertEqual(len(self.posts), 5)

    def test_old_periodic_confirmation_does_not_grant_writes(self):
        with patch.object(preferences, "periodic_key", lambda key, mode:
                          preferences.fingerprint(dict(binding=key, budgetControl="periodic"))):
            preferences.confirm(self.root, self.db, "autonomous", periodic=True)
        self.assertEqual(journey.route(self.root)["action"], "settings")
        self.assertFalse(self.posts or self.wiki or self.desk)

    def test_inventory_changed_before_pr(self):
        self.inventory.return_value = [dict(number=9, base="main", baseSha=MAIN, filesBase=MAIN, head=HEAD,
                                            filesHead=HEAD, state="open", changed=1,
                                            files=[dict(status="renamed", previous_filename="old", filename=PATH)])]
        events = self.cli("start")
        self.assertIn("inventory", events[-2]["delivery"]["reason"])
        self.inventory.assert_called_with(MAIN, path=PATH)
        self.assertFalse(self.sent)
        self.assertEqual(self.desk[-1][1]["reason"], "other")

    def test_unknown_protocol_blocks_before_attempt(self):
        with patch.object(automatic, "GUIDES", {}):
            events = self.cli("start")
        self.assertTrue(events[-1]["closed"])
        self.assertIn("protocol", next(e["delivery"]["reason"] for e in events if "delivery" in e))
        self.assertTrue((self.root/"reports"/(events[-1]["session"]+".json")).is_file())
        self.assertFalse(self.wiki or self.desk or self.posts)

    def test_periodic_file_cannot_bypass_private_receipt(self):
        from lts_research.memory import shared
        from lts_research.lts.delivery_cli import handoff
        def connected(*args, **kwargs):
            with patch.object(shared, "config", return_value=dict(autoPR=True)), \
                    patch.object(shared, "remote", side_effect=AssertionError("Unexpected Vault read")):
                return handoff(*args, **kwargs)
        with patch.object(automatic.delivery_cli, "handoff", connected):
            self.cli("start", expected=1)
        # The test injects a binding only at the last handoff, after simulated staging.
        self.assertFalse(any(route.endswith("/pulls") for route, _ in self.posts))
        self.assertIs(automatic.status(self.root)[0]["submitted"], False)
        entry = automatic.status(self.root)[0]
        self.assertEqual(digest((self.root/entry["file"]).read_bytes()), entry["sha256"])

    def test_main_can_advance_after_staging_only_outside_the_reviewed_scope(self):
        def advanced(endpoint, payload=None):
            if endpoint.endswith("/git/ref/heads/main") and self.posts:
                return dict(object=dict(sha="e"*40))
            return self.github(endpoint, payload)
        with patch.object(individual, "github", advanced), patch.object(
                automatic.PublicGitHub, "problem_changes", return_value={"proofs/beta.lean"}) as diff:
            events = self.cli("start")
        self.assertTrue(events[-2]["delivery"]["submitted"])
        diff.assert_called_with(MAIN, "e"*40)

    def test_sibling_change_prevents_dispatch(self):
        def advanced(endpoint, payload=None):
            if endpoint.endswith("/git/ref/heads/main") and self.posts:
                return dict(object=dict(sha="e"*40))
            return self.github(endpoint, payload)
        with patch.object(individual, "github", advanced), patch.object(
                automatic.PublicGitHub, "problem_changes", return_value={"proofs/alpha.R1.H2.lean"}):
            events = self.cli("start")
        self.assertFalse(self.sent)
        self.assertIn("dependency", events[-2]["delivery"]["reason"])
        self.assertEqual(self.desk[-1][0], "release")

    def test_settled_lease_is_not_replayed_or_released(self):
        def settled(host, endpoint, **kwargs):
            if endpoint == "beat":
                raise individual.DeskStop("Desk STOP")
            return self.request(host, endpoint, **kwargs)
        with patch.object(individual, "request", settled):
            events = self.cli("start")
        self.assertTrue(events[-1]["closed"])
        self.assertFalse(self.posts)
        self.assertEqual([entry[0] for entry in self.desk], ["next"])
        self.assertEqual(automatic.status(self.root)[0]["desk"], "settled")

    def test_only_wiki_reads_carry_attempt_id(self):
        access = dict(network=True)
        with (patch("lts_research.lts.public_evidence.build_opener") as factory,
              patch("lts_research.lts.public_evidence.desk_get", return_value=b"{}") as desk):
            open_request = factory.return_value.open
            reply = open_request.return_value.__enter__.return_value
            reply.status = 200
            reply.read.return_value = b"{}"
            source = automatic.PublicEvidence(access, interval=0, attempt=dict(id="codex-token", model="model"))
            for host, path, tagged in [(automatic.WIKI, "/api/info", True), (automatic.DESK, "/join.txt", False),
                                       (automatic.WIKI, "/api/retrieve", False)]:
                source.request(host, path)
                if host == automatic.DESK:
                    desk.assert_called_once_with(path)
                else:
                    self.assertEqual(open_request.call_args.args[0].has_header("X-attempt"), tagged)

    def test_registered_import_then_mathlib_only_before_body(self):
        problem = dict(skeleton=SKELETON)
        first, body = RAW.split(b"\n", 1)
        automatic.exact_file(b"-- credit\n" + first + b"\nimport Mathlib.Data.Nat.Basic\n" + body, problem)
        for extra in (first, b"import Examples.Other", b"import\tExamples.Other",
                      b"import/- note -/Examples.Other", b"import Mathlib..Nat"):
            with self.subTest(extra=extra), self.assertRaises(ConfigError):
                automatic.exact_file(first + b"\n" + extra + b"\n" + body, problem)
        with self.assertRaises(ConfigError):
            automatic.exact_file(RAW + b"import Mathlib\n", problem)

    def test_wrong_statement_or_placeholder(self):
        for raw in (RAW.replace(b"demo", b"other"), SKELETON.encode(), b"theorem main : True := trivial"):
            with self.assertRaises(ConfigError):
                automatic.exact_file(raw, dict(skeleton=SKELETON))
