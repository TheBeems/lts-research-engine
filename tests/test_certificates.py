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


class Certificate(unittest.TestCase):
    def setUp(self):
        self.graph = Graph(demo())
        self.pin = fingerprint(demo())
        self.req = dict(reviewer="independent", assumptions="positive integers",
                        question=dict(family="divisor-sum", upper=12, sum=12))
        self.plan = freeze(self.graph, self.pin, "catalogue/alpha", self.req)
        self.cert = dict(plan=fingerprint(self.plan), author="author", witnesses=[[6], [11]])

    def check(self, rows):
        return verify(self.graph, self.pin, self.plan, self.cert["plan"], "author",
                      self.cert | dict(witnesses=rows))

    def test_exact_witnesses_and_no_official_claim(self):
        result = self.check([[6], [11]])
        self.assertTrue(result["passed"])
        self.assertEqual(result["checked"], 12)
        self.assertFalse(result["rootVerified"])
        self.assertIsNone(result["official"])
        for rows in ([[6]], [[6], [6]], [[11], [6]], [[6.0], [11]], [[6], [12]]):
            self.assertFalse(self.check(rows)["passed"])

    def test_bounded_power_equation_with_repetitions(self):
        self.req["question"] = dict(family="power-sum", terms=2, exponent=2, upper=5)
        self.plan = freeze(self.graph, self.pin, "catalogue/alpha", self.req)
        self.cert["plan"] = fingerprint(self.plan)
        self.assertEqual(self.check([])["firstMismatch"], 0)
        result = self.check([[5, 3, 4]])
        self.assertEqual(result["checked"], 20)
        self.assertTrue(result["passed"])

    def test_zero_matches_and_repeated_values(self):
        for q, expected in [(dict(family="divisor-sum", sum=2, upper=2), []),
                            (dict(family="power-sum", terms=2, exponent=1, upper=3),
                             [[2, 1, 1], [3, 1, 2]])]:
            self.plan = freeze(self.graph, self.pin, "catalogue/alpha", self.req | dict(question=q))
            self.cert["plan"] = fingerprint(self.plan)
            self.assertTrue(self.check(expected)["passed"])
            self.assertFalse(self.check([[1]])["passed"])

    def test_against_literal_small_domains(self):
        from itertools import product
        from lts_research.lts.certificates import matches, size
        for target in range(1, 21):
            q = dict(family="divisor-sum", upper=20, sum=target)
            self.assertEqual(list(matches(q)), [[x] for x in range(1, 21)
                             if sum(d for d in range(1, x+1) if x % d == 0) == target])
        for k in (2, 3, 4):
            q = dict(family="power-sum", upper=6, terms=k, exponent=2)
            domain = [(z, xs) for z in range(1, 7) for xs in product(range(1, z), repeat=k)
                      if list(xs) == sorted(xs)]
            self.assertEqual(size(q), len(domain))
            self.assertEqual(list(matches(q)), [[z, *xs] for z, xs in domain if sum(x*x for x in xs) == z*z])

    def test_scope_and_identity(self):
        for changed in (dict(total=13), dict(revision="other"), dict(assumptions="different"),
                        dict(snapshot="b"*64), dict(reviewer="AUTHOR ")):
            plan = self.plan | changed
            with self.assertRaises(ConfigError):
                verify(self.graph, self.pin, plan, self.cert["plan"], "author", self.cert)
        with self.assertRaises(ConfigError):
            verify(self.graph, self.pin, self.plan, self.cert["plan"], "author",
                   self.cert | dict(command="untrusted"))
        self.plan["reviewer"] = "AUTHOR "
        self.cert["plan"] = fingerprint(self.plan)
        with self.assertRaises(ConfigError):
            self.check([])

    def test_domains_fail_closed(self):
        for q in (dict(family="divisor-sum", sum=12, upper=11),
                  dict(family="power-sum", exponent=6, upper=50000, terms=5),
                  dict(family="power-sum", exponent=True, upper=4, terms=2),
                  dict(family="unknown", upper=3)):
            with self.assertRaises(ConfigError):
                freeze(self.graph, self.pin, "catalogue/alpha", self.req | dict(question=q))

    def test_installed_shape_across_processes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            cli = [sys.executable, "-B", "-m", "lts_research", "--config-dir", str(d/"config")]
            def run(expected, *args):
                reply = subprocess.run(cli+list(args), capture_output=True)
                self.assertEqual(reply.returncode, expected, reply.stderr)
                return json.loads(reply.stdout)
            snap, req, plan, cert = (d/name for name in ("snap", "req", "plan", "cert"))
            snap.write_bytes(canonical(dict(snapshot=demo(), sha256=self.pin)))
            req.write_bytes(canonical(self.req))
            out = run(0, "verification", "freeze", snap, "catalogue/alpha", req, "--output", plan)
            for witnesses, code in (([], 2), ([[6], [11]], 0)):
                cert.write_bytes(canonical(self.cert | dict(witnesses=witnesses)))
                result = run(code, "verification", "check", snap, plan, cert,
                             "--digest", out["plan"], "--author", "author")
                self.assertEqual(result["passed"], code == 0)
