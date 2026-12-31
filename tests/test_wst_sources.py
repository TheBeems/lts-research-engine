"""Contract-level tests: relevant external source discovery remains local and advisory."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research import onboarding
from lts_research.skills import strategy, wst_sources
from lts_research.cli import parser


class WstSourceDiscovery(TestCase):
    def test_chain_witnesses_and_conditional_step(self):
        target = "CollatzConjecture.collatz_conjecture"
        result = wst_sources.search(target, query="genuine42_133_027")
        card = next(r for r in result["entries"] if r["id"] == "genuine-terminal")
        self.assertTrue(card["path"].endswith("/ClosedForm.lean"))
        self.assertEqual(set(card["symbols"]), {"arith42_5_027", "arith42_5_not_genuine027",
                                                 "genuine42_133_027"})
        step = next(r for r in wst_sources.search(target, ["collatz-crossing"], limit=8)["entries"]
                    if r["id"] == "step3")
        for premise in ("n ≥ 5", "32 ≤ 2^A", "S ≤ 23", "2^A q = 27n + S"):
            self.assertIn(premise, step["summary"])
        self.assertFalse(step["verified"])

    def test_pinned_relevant_discovery_includes_failures_and_never_claims_proof(self):
        target = "catalogue/CollatzConjecture.collatz_conjecture.R2.H2"
        found = wst_sources.search(target, ["collatz-minimum-realizer"], limit=8)
        self.assertIn("genuine-terminal", {r["id"] for r in found["entries"]})
        self.assertIn("dual-bound", {r["id"] for r in found["entries"]})
        bad = wst_sources.search(target, query="external refuted", limit=8)
        self.assertIn("refuted-envelope", {r["id"] for r in bad["entries"]})
        self.assertIn("binding-alone", {r["id"] for r in bad["entries"]})
        for row in found["entries"] + bad["entries"]:
            self.assertIn("/blob/" + found["revision"] + "/labs/wst-collatz-lab/", row["url"])
            self.assertFalse(row["verified"])
            self.assertTrue(row["reviewRequired"])
        self.assertFalse(bad["networkUsed"])
        self.assertFalse(wst_sources.search("catalogue/arxiv-2509.13432.R2.H2", query="Collatz")["entries"])
        self.assertFalse(wst_sources.search(target, ["syntax"])["entries"])

    def test_preview_sources_do_not_override_method_advice(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            target = "catalogue/CollatzConjecture.collatz_conjecture.R2.H2"
            base = ["--project", str(root), "strategy", "preview", target, "--gap", "collatz-minimum-realizer"]
            plain = strategy.execute(parser().parse_args(base))
            queried = strategy.execute(parser().parse_args(base + ["--wst-query", "first crossing"]))
            self.assertTrue(plain["wstDiscovery"]["entries"])
            self.assertTrue(queried["wstDiscovery"]["entries"])
            self.assertEqual({k:v for k,v in plain.items() if k != "wstDiscovery"},
                             {k:v for k,v in queried.items() if k != "wstDiscovery"})
            self.assertFalse(queried["wstDiscovery"]["applied"])
