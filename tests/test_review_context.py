import json
import unittest

from lts_research.config import ConfigError
from tools.studies.effort_probe import run
from lts_research.ledger import canonical, digest
from lts_research.research.review_context import packet
from tools.studies.review_experiment import schedule, request
from tests import test_native
from tests.test_effort_probe import Fake


class Layout(unittest.TestCase):
    def setUp(self):
        f = self.f = test_native.Native()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.begin()
        self.options = dict(role="proof_reviewer", reviewLayout="stable-v1")
        self.req = dict(f.task, **self.options)
        self.req["question"] = "AUTHOR SECRET"
        file = "workspace/draft.md"
        data = b"PRIVATE PROPOSAL"
        (f.root/file).write_bytes(data)
        self.req["candidate"] = dict(file=file, pin=f.call("status")["pin"], sha256=digest(data))

    def test_blind(self):
        ticket = self.f.call("reserve", **self.req)
        self.assertEqual(ticket["fork_turns"], "none")
        ctx = ticket["reviewContext"]
        self.assertEqual(ticket["contextDigest"], digest(canonical(ctx)))
        self.assertEqual((ctx["tools"], ctx["skills"]), ([], []))
        body = json.loads(ticket["message"])
        original = json.loads(self.f.snapshot.read_bytes())["snapshot"]
        row = next(v for v in original["pages"][0]["rows"] if v["id"] == body["target"])
        for field in ("statement", "definitions", "declaration", "revision", "source", "pin"):
            self.assertEqual(body[field], row[field])
        for private in (self.req["candidate"]["sha256"], "PRIVATE PROPOSAL", "AUTHOR SECRET", ticket["task"],
                        self.f.sid, "draft.md"):
            self.assertNotIn(private, str(ctx) + ticket["message"])
        self.assertEqual(ticket["startupTokens"], 12500)
        with self.assertRaises(ConfigError):
            packet(dict(body, definitions="large"*6000), body["declaration"])

    def test_no_hidden_opt_in(self):
        for req in (dict(self.req, role="reducer"), dict(self.req, reviewLayout="unknown"),
                    {k:v for k,v in self.req.items() if k != "candidate"}):
            with self.assertRaises(ConfigError):
                self.f.call("reserve", **req)
        del self.req["reviewLayout"]
        self.assertNotIn("reviewContext", self.f.call("reserve", **self.req))


class ReviewHost(Fake):
    def turn(self, thread, model, effort, prompt, limit):
        if not self.i:
            body, note = prompt.split("\nMarker ")
            evidence = json.loads(body)
            self.lower = int(evidence["target"][-1])
            self.marker = note.split(".")[0]
            answer = f"NONE {self.marker} {self.lower} {self.lower+7}"
        else:
            answer = f"{self.marker} {self.lower}"
        self.i += 1
        return dict(id=str(self.i), model=model, effort=effort, answer=answer,
                    totals=dict(input=1000*self.i, cached=500 if self.i == 1 else 1400,
                                output=50*self.i, reasoning=30*self.i))


class Matched(unittest.TestCase):
    def test_quality_and_cost(self):
        plan = schedule(17)
        r = run(ReviewHost(), plan, 0, lambda _: None, 100000, review=True)
        self.assertEqual(len(r["turns"]), 16)
        self.assertEqual(r["comparisons"]["pairs"], [0,1,2,3])
        self.assertEqual(r["comparisons"]["stable"]["medianFirstNet"], 550)
        self.assertEqual(r["comparisons"]["stable"]["followUp"]["cacheRatio"], .9)
        self.assertEqual(r["comparisons"]["stable"], r["comparisons"]["control"])
        self.assertTrue(r["comparisons"]["targetsMet"])
        self.assertIsNone(run(ReviewHost(), plan, 20, lambda _: None, 15000, review=True)
                          ["comparisons"]["targetsMet"])
        self.assertEqual(run(ReviewHost(), plan, 20, lambda _: None, 15000, review=True)
                         ["comparisons"]["pairs"], [])
        with self.assertRaises(ConfigError):
            run(ReviewHost(), plan, 20, lambda _: None, 100000)
        for case in plan:
            first, _ = request(case, 0, "marker123")
            later, _ = request(case, 1, "marker123")
            self.assertNotIn("untrustedProposal", first)
            self.assertNotIn("marker123", later)
