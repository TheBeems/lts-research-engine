import unittest

from lts_research.config import ConfigError
from tests import test_native
from tests.test_meter import event, totals


class Reuse(unittest.TestCase):
    def setUp(self):
        self.f = test_native.Native()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.begin()

    def start(self, role="reducer"):
        self.key = self.f.worker(role=role)
        self.thread = self.key + "-agent"
        self.req = dict(session=self.f.sid, task=self.key, thread=self.thread,
                        finalTurn="first", balance=63, snapshot=str(self.f.snapshot), delta="Test n=2.")

    def record(self, turn, n, cached=20):
        for kind in ("start", "usage", "completed"):
            self.f.call("meter", session=self.f.sid, event=event(self.thread, turn, kind, totals(n, cached)))

    def revise(self, **changes):
        return self.f.call("revise", **(self.req | changes))

    def test_pinned_review_sends_once_then_diff(self):
        import json
        from lts_research.ledger import digest
        def file(name, body):
            (self.f.root/name).write_bytes(body)
            return dict(file=name, sha256=digest(body), pin=self.f.call("status")["pin"])
        original = b"evidence\n"*200 + b"old\n"
        a = file("workspace/one.md", original)
        b = file("workspace/two.md", original[:-4]+b"new\n")
        self.key = self.f.worker(role="proof_reviewer", candidate=a)
        self.thread = self.key+"-agent"
        self.req = dict(session=self.f.sid, task=self.key, thread=self.thread,
                        finalTurn="first", balance=63, snapshot=str(self.f.snapshot), delta="Check the end")
        self.record("first", 3000)
        for bad in (dict(proposal=a), dict(proposal=b, requirements="derive")):
            with self.assertRaises(ConfigError):
                self.revise(**bad)
        first = self.revise(requirements="blind requirements", proposal=a)
        self.assertNotIn("blind requirements", first["message"])
        self.assertEqual(json.loads(first["message"])["untrustedProposal"]["content"], original.decode())
        self.record("second", 3500)
        for old in (None, b, a | dict(file=b["file"])):
            with self.assertRaises(ConfigError):
                self.revise(finalTurn="second", proposal=b, previous=old)
        edit = self.revise(finalTurn="second", proposal=b, previous=a)
        packet = json.loads(edit["message"])["untrustedProposal"]
        self.assertEqual((packet["format"], packet["base"], packet["sha256"]), ("diff", a["sha256"], b["sha256"]))
        self.assertIn("-old\n+new", packet["content"])
        self.assertLess(len(edit["message"]), len(first["message"]))
        self.assertEqual(edit["startupTokens"], 0)
        self.assertNotIn("evidence", str(self.f.call("status")["tasks"][self.key]))
        self.record("third", 3900)
        small = file("workspace/short.md", b"new")
        updated = self.revise(finalTurn="third", proposal=small, previous=b)
        self.assertEqual(json.loads(updated["message"])["untrustedProposal"]["format"], "full")

    def test_packets_are_reviewer_only(self):
        self.start()
        self.record("first", 200)
        with self.assertRaisesRegex(ConfigError, "independent reviewer"):
            self.revise(proposal={})

    def test_one_hold_and_delta_only(self):
        self.start()
        self.record("first", 3900)
        state = self.f.call("status")
        self.assertEqual(state["tasks"][self.key]["reserved"], 13000)
        revision = self.revise()
        self.assertEqual(revision["startupTokens"], 0)
        self.assertEqual(revision["thread"], self.thread)
        self.assertNotIn("statement", revision["message"])
        self.assertEqual(revision["remaining"], 500)
        with self.assertRaises(ConfigError):
            self.revise()
        with self.assertRaises(ConfigError):
            self.f.finish(self.key, usage=None, finalTurn="first")
        self.record("second", 7900, 3900)
        with self.assertRaises(ConfigError):
            self.revise(finalTurn="second")
        result = self.f.finish(self.key, usage=None, finalTurn="second")
        self.assertEqual(result["known"], 4040)
        self.assertEqual(result["tasks"][self.key]["firstTurnCost"], 3920)
        self.assertEqual(result["held"], 2000)
        with self.assertRaises(ConfigError):
            self.revise(finalTurn="second")

    def test_original_scope_required(self):
        self.start()
        with self.assertRaises(ConfigError):
            self.revise()
        self.record("first", 12800)
        for changes in (dict(thread="wrong"), dict(balance=35), dict(finalTurn="foreign")):
            with self.assertRaises(ConfigError):
                self.revise(**changes)
        self.assertEqual(self.revise()["remaining"], 180)
        self.record("second", 12820)
        self.f.db.bind({"researchMode": "quick"}, action="select")
        with self.assertRaises(ConfigError):
            self.revise(finalTurn="second", delta="Changed scope")

    def test_reviewer_and_expiry(self):
        self.start("proof_reviewer")
        self.record("first", 3000)
        with self.assertRaises(ConfigError):
            self.revise()
        issued = self.revise(requirements="Independently derived scope")
        self.assertNotIn("Independently", str(issued))
        self.record("second", 3200)
        self.f.now = 151
        with self.assertRaises(ConfigError):
            self.revise(finalTurn="second", delta="One more case")

    def test_startup_is_inside_cap(self):
        with self.assertRaises(ConfigError):
            self.f.call("reserve", **(self.f.task | dict(role="proof_reviewer", tokens=501)))
        ticket = self.f.call("reserve", **(self.f.task | dict(role="proof_reviewer", tokens=500)))
        self.assertEqual(ticket["reserved"], 13000)
        self.assertEqual(ticket["startupTokens"], 12500)

    def test_unapproved_reuse_is_charged_but_quarantined(self):
        self.start()
        self.record("first", 300)
        self.record("second", 400)
        with self.assertRaises(ConfigError):
            self.revise(finalTurn="second")
        result = self.f.finish(self.key, usage=None, finalTurn="second")
        self.assertEqual(result["known"], 420)
        self.assertEqual(result["tasks"][self.key]["status"], "quarantined")
