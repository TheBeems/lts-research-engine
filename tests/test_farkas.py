"""Core contract: exact algebra, non-vacuity and independent frozen scope."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from lts_research.lts.certificates import freeze, verify
from lts_research.config import ConfigError, fingerprint
from lts_research.ledger import canonical
from lts_research.evaluation.target_fixture import demo
from lts_research.lts.targets import Graph


def weighted():
    # (1/2) * (2x-y <= 3/2) + (2/3) * (3y <= 2)
    # yields x + 3/2*y <= 25/12 exactly, hence <= 9/4.
    return dict(family="farkas", kind="weighted-conclusion",
                matrix=[[2, -1], [0, 3]], bounds=[[3, 2], 2],
                conclusion=dict(coefficients=[1, [3, 2]], bound=[9, 4]))


def impossible():
    # x <= 0 and -x <= -1.
    return dict(family="farkas", kind="infeasible", matrix=[[1], [-1]], bounds=[0, -1])


class FarkasCertificate(unittest.TestCase):
    def setUp(self):
        self.graph = Graph(demo())
        self.pin = fingerprint(demo())

    def requirements(self, question):
        return dict(reviewer="independent", assumptions="All unrestricted rational variables",
                    question=question)

    def freeze(self, question):
        return freeze(self.graph, self.pin, "catalogue/alpha", self.requirements(question))

    def verify(self, plan, weights, **extra):
        certificate = dict(plan=fingerprint(plan), author="author", multipliers=weights) | extra
        return verify(self.graph, self.pin, plan, fingerprint(plan), "author", certificate)

    def test_exact_rational_conclusion_and_tampered_weight(self):
        plan = self.freeze(weighted())
        result = self.verify(plan, [[1, 2], [2, 3]])
        self.assertTrue(result["passed"])
        self.assertEqual(result["kind"], "weighted-conclusion")
        self.assertEqual(result["scope"], "linear-inequality-only")
        self.assertEqual(result["checked"], 2)
        self.assertEqual(result["independentReview"], "pending")
        self.assertIsNone(result["official"])
        self.assertFalse(result["rootVerified"])
        # Tight bound proves exact rational arithmetic (not approximate tolerance).
        plan = self.freeze(weighted() | dict(conclusion=dict(coefficients=[1, [3, 2]], bound=[25, 12])))
        self.assertTrue(self.verify(plan, [[1, 2], [2, 3]])["passed"])
        # The exact same coefficients with an insufficient bound must fail.
        plan = self.freeze(weighted() | dict(conclusion=dict(coefficients=[1, [3, 2]], bound=2)))
        result = self.verify(plan, [[1, 2], [2, 3]])
        self.assertTrue(result["coefficientMatch"])
        self.assertFalse(result["boundMatch"])
        self.assertFalse(result["passed"])
        result = self.verify(self.freeze(weighted()), [[1, 2], [1, 2]])
        self.assertFalse(result["coefficientMatch"])
        self.assertFalse(result["passed"])

    def test_individual_zero_is_a_present_weight(self):
        question = dict(family="farkas", kind="weighted-conclusion",
                        matrix=[[1], [1]], bounds=[1, 2],
                        conclusion=dict(coefficients=[1], bound=1))
        result = self.verify(self.freeze(question), [1, 0])
        self.assertTrue(result["passed"])
        self.assertEqual(result["checked"], 2)
        self.assertIsNone(result["official"])

    def test_infeasible_is_not_a_weighted_conclusion(self):
        plan = self.freeze(impossible())
        result = self.verify(plan, [1, 1])
        self.assertTrue(result["passed"])
        self.assertEqual(result["kind"], "infeasible")
        self.assertFalse(self.verify(plan, [2, 1])["passed"])
        # Cancellation alone is not a contradiction: boundary zero fails strictly.
        result = self.verify(self.freeze(impossible() | dict(bounds=[0, 0])), [1, 1])
        self.assertTrue(result["coefficientMatch"])
        self.assertFalse(result["boundMatch"])
        self.assertFalse(result["passed"])
        with self.assertRaises(ConfigError):
            self.freeze(impossible() | dict(conclusion=dict(coefficients=[1], bound=0)))
        with self.assertRaises(ConfigError):
            self.freeze(weighted() | dict(conclusion=dict(coefficients=[0, 0], bound=1)))

    def test_malformed_shapes_scalars_and_vacuous_or_negative_weights(self):
        for matrix, bounds in (([], []), ([[], []], [0, 0]), ([[1], [1, 2]], [0, 0]),
                               ([[1], [-1]], [0]), ([[1], [-1]], [0, 0, 0])):
            with self.subTest(matrix=matrix, bounds=bounds), self.assertRaises(ConfigError):
                self.freeze(impossible() | dict(matrix=matrix, bounds=bounds))
        for wrong in (True, 1.0, "1/2", [2, 4], [1, 0], [1, -2], [1, 1], [1, 2, 3]):
            with self.subTest(scalar=wrong), self.assertRaises(ConfigError):
                self.freeze(impossible() | dict(bounds=[wrong, -1]))
        for weights in ([], [1], [1, 1, 1], [0, 0], [1, -1], [1, [-1, 2]], [True, 1]):
            with self.subTest(weights=weights), self.assertRaises(ConfigError):
                self.verify(self.freeze(impossible()), weights)
        with self.assertRaises(ConfigError):
            self.freeze(weighted() | dict(conclusion=dict(coefficients=[1], bound=0)))
        with self.assertRaises(ConfigError):
            self.verify(self.freeze(impossible()), [1, 1], executable="untrusted")

    def test_independent_plan_reconstruction_pins_original_coefficients(self):
        plan = self.freeze(weighted())
        # An independent literal JSON reconstruction gives the same canonical plan.
        independently = self.freeze(json.loads('{"kind":"weighted-conclusion","bounds":[[3,2],2],'
            '"matrix":[[2,-1],[0,3]],"family":"farkas",'
            '"conclusion":{"bound":[9,4],"coefficients":[1,[3,2]]}}'))
        self.assertEqual(fingerprint(plan), fingerprint(independently))
        cert = dict(plan=fingerprint(plan), author="author", multipliers=[[1, 2], [2, 3]])
        self.assertTrue(verify(self.graph, self.pin, independently, fingerprint(plan),
                               "author", cert)["passed"])
        tampered = deepcopy(plan)
        tampered["question"]["matrix"][0][0] = 4
        # Re-signing a modified plan cannot satisfy the reviewer's separately held digest.
        with self.assertRaises(ConfigError):
            verify(self.graph, self.pin, tampered, fingerprint(plan), "author",
                   cert | dict(plan=fingerprint(tampered)))
        other = self.freeze(weighted() | dict(matrix=[[4, -1], [0, 3]]))
        self.assertFalse(self.verify(other, cert["multipliers"])["passed"])
        with self.assertRaises(ConfigError):
            verify(self.graph, self.pin, plan, fingerprint(plan), "independent",
                   cert | dict(author="independent"))

    def test_cli_roundtrip_and_rejected_certificate(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            cli = [sys.executable, "-B", "-m", "lts_research", "--config-dir", str(d/"config")]
            def run(code, *args):
                result = subprocess.run(cli + list(args), capture_output=True, check=False)
                self.assertEqual(result.returncode, code, result.stderr)
                return json.loads(result.stdout)
            snap, req, plan, cert = (d/name for name in ("snap", "req", "plan", "cert"))
            snap.write_bytes(canonical(dict(snapshot=demo(), sha256=self.pin)))
            req.write_bytes(canonical(self.requirements(weighted())))
            out = run(0, "verification", "freeze", snap, "catalogue/alpha", req, "--output", plan)
            self.assertEqual(out["plan"], hashlib.sha256(plan.read_bytes()).hexdigest())
            for weights, code in (([[1, 2], [2, 3]], 0), ([[1, 2], [1, 2]], 2)):
                cert.write_bytes(canonical(dict(plan=out["plan"], author="author", multipliers=weights)))
                result = run(code, "verification", "check", snap, plan, cert,
                             "--digest", out["plan"], "--author", "author")
                self.assertEqual(result["passed"], code == 0)
