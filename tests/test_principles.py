from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research import onboarding
from lts_research.skills import strategy, witness_principles as w
from lts_research.cli import parser
from lts_research.config import ConfigError


class Principles(TestCase):
    def test_all_have_falsifiers_and_context(self):
        rows = w.knowledge("principles")
        self.assertEqual(len({r["id"] for r in rows}), 10)
        for row in rows:
            hit = w.search(row["id"])["entries"][0]
            self.assertEqual(hit["id"], row["id"])
            self.assertTrue(hit["pages"] and hit["failureCases"] and hit["transferObligations"])
            self.assertFalse(hit["verified"])
        self.assertFalse(w.search("unrelated")["entries"])
        with self.assertRaises(ConfigError):
            w.search(" ")

    def test_no_lab_leakage(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            base = ["--project", str(root), "strategy", "preview", "example", "--gap", "quotient"]
            plain = strategy.execute(parser().parse_args(base))
            result = strategy.execute(parser().parse_args(base + ["--principle-query", "cancellation"]))
            self.assertIn("Q²", result.pop("principleDiscovery")["entries"][0]["conclusion"])
            self.assertNotIn("wstDiscovery", result)
            self.assertEqual(result, plain)
