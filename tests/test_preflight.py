from unittest import TestCase

from lts_research.config import ConfigError
from lts_research.ledger import digest
from lts_research.preflight import inspect
from tests import test_native


def sample(second, helper=""):
    return ("def H1 : Prop := A\n" + "def H2 : Prop := " + second + "\n" +
            helper + "theorem main : H1 → H2 → A := by intro h _; exact h\n").encode()


class Preflight(TestCase):
    def test_lengths_and_private_boundary(self):
        helper = "private theorem aux : A := " + "x"*2000 + "\n"
        bad = inspect(sample("B", helper), True)
        self.assertIn("H2 spans", bad["issues"][0])
        self.assertTrue(inspect(helper.encode()+sample("B"), True)["passed"])
        self.assertTrue(inspect(sample("α"*2000), True)["passed"])
        self.assertFalse(inspect(sample("α"*2001), True)["passed"])
        self.assertFalse(inspect(sample(""), True)["passed"])
        self.assertFalse(inspect(sample("B").replace(b"H2", b"H3"), True)["passed"])

    def test_comments_and_quotes(self):
        data = sample('P "--" «/-» /- outer /- nested -/ -/ -- sorry')
        self.assertTrue(inspect(data)["passed"])
        self.assertFalse(inspect(data + b"\nsorry")["passed"])
        with self.assertRaises(ConfigError):
            inspect(data + b"/-")

    def test_quick_review_waits_for_exact_candidate_without_leaking_it(self):
        f = test_native.Native()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.db.bind({"researchMode": "quick"}, action="select")
        f.begin()
        row = f.call("status")
        task = f.task | dict(role="proof_reviewer", question="PRIVATE DRAFT")
        with self.assertRaisesRegex(ConfigError, "Defer review"):
            f.call("reserve", **task)
        file = f.root/"workspace"/"private.R1.lean"
        file.write_bytes(sample("B"*2001))
        spec = dict(file="workspace/private.R1.lean", pin=row["pin"], sha256=digest(file.read_bytes()))
        with self.assertRaisesRegex(ConfigError, "H2 spans"):
            f.call("reserve", **task, candidate=spec)
        file.write_bytes(sample("B"))
        with self.assertRaisesRegex(ConfigError, "changed"):
            f.call("reserve", **task, candidate=spec)
        self.assertEqual(f.call("status")["held"], row["held"])
        spec.update(sha256=digest(file.read_bytes()))
        with self.assertRaisesRegex(ConfigError, "different declaration"):
            f.call("reserve", **task, candidate=spec | dict(pin="stale"))
        ticket = f.call("reserve", **task, candidate=spec)
        for word in ("PRIVATE", "private.R1", spec["sha256"], "def H1"):
            self.assertNotIn(word, ticket["message"])
        state = f.call("status")
        self.assertEqual(state["tasks"][ticket["task"]]["candidateDigest"], spec["sha256"])
