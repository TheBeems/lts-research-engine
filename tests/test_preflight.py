from unittest import TestCase

from lts_research.config import ConfigError
from lts_research.ledger import digest
from lts_research.lts.preflight import inspect, require_path
from tests import test_native


def sample(second, helper=""):
    return ("def H1 : Prop := A\n" + "def H2 : Prop := " + second + "\n" +
            helper + "theorem main : H1 → H2 → A := by intro h _; exact h\n").encode()


class Preflight(TestCase):
    def test_short_helpers_must_precede_the_entire_hypothesis_group(self):
        for helper in ("private theorem t : True := trivial", "lemma l : True := trivial",
                       "private noncomputable def x := 1", "@[simp] theorem t : True := trivial"):
            raw = sample("B", helper + "\n")
            self.assertIn("H2 contains", inspect(raw)["issues"][0])
            mid = sample("B").replace(b"def H2", helper.encode()+b"\ndef H2")
            self.assertIn("H1 contains", inspect(mid)["issues"][0])
            self.assertTrue(inspect(helper.encode()+b"\n"+sample("B"))["passed"])
        self.assertTrue(inspect(sample("\n  B", "/- private theorem x -/\n"))["passed"])
        self.assertFalse(inspect(sample("A").replace(b":= A\n", b":=\n"))["passed"])

    def test_lengths_and_private_boundary(self):
        helper = "private theorem aux : A := " + "x"*2000 + "\n"
        bad = inspect(sample("B", helper), True)
        self.assertIn("H2 spans", bad["issues"][0])
        self.assertTrue(inspect(helper.encode()+sample("B"), True)["passed"])
        self.assertTrue(inspect(sample("α"*2000), True)["passed"])
        self.assertFalse(inspect(sample("α"*2001), True)["passed"])
        self.assertFalse(inspect(sample(""), True)["passed"])
        self.assertFalse(inspect(sample("B").replace(b"H2", b"H3"), True)["passed"])

    def test_scoped_option_chain_belongs_to_main_not_hypothesis(self):
        options = ("set_option maxRecDepth 4096 in -- local budget\n"
                   "\n/- options apply only to main -/\n"
                   'set_option trace.test "in" in\n'
                   "set_option pp.all false in\n")
        raw = sample("α"*2000, options)
        result = inspect(raw, True)
        self.assertTrue(result["passed"], result["issues"])
        self.assertEqual(result["lengths"], {"H1": 1, "H2": 2000})
        self.assertFalse(result["verified"])
        self.assertEqual(require_path(raw, "reductions/example.R1.lean"), digest(raw))

    def test_scoped_options_do_not_hide_intervening_commands_or_empty_body(self):
        scope = "set_option maxRecDepth 4096 in\n"
        for middle in ("set_option pp.all false\n" + scope,
                       scope + "private theorem helper : True := trivial\n" + scope,
                       scope + "open Nat\n" + scope,
                       "set_option pp.all false in private theorem helper : True := trivial\n" + scope):
            with self.subTest(middle=middle):
                self.assertIn("H2 contains", " ".join(inspect(sample("B", middle), True)["issues"]))
        between_headers = sample("B").replace(b"def H2", scope.encode()+b"def H2")
        self.assertIn("H1 contains", " ".join(inspect(between_headers, True)["issues"]))
        self.assertIn("H2 has no body.", inspect(sample("", scope), True)["issues"])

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
