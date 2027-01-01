from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research import onboarding
from lts_research.skills import strategy, strategy_evidence as evidence
from lts_research.cli import parser
from lts_research.config import fingerprint
from lts_research.ledger import canonical


class Evidence(TestCase):
    def test_bounded_public_input(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            base = ["--project", str(root), "strategy", "preview", "example",
                    "--gap", "complete-mapping", "--principle-query", "shared-witness"]
            before = strategy.execute(parser().parse_args(base))
            result = strategy.execute(parser().parse_args(base + ["--evidence"]))
            packet = result.pop("theoremEvidence")
            self.assertEqual(result, before)
            self.assertLessEqual(len(canonical(packet)), evidence.LIMIT)
            self.assertEqual(packet.pop("sha256"), fingerprint(packet))
            self.assertEqual(packet["cards"][0]["id"], "shared-witness")
            self.assertTrue(any(c["signature"] for c in packet["cards"]))
            self.assertLessEqual(len(packet["cards"]), 3)
            self.assertTrue(all(not c["verified"] for c in packet["cards"]))

    def test_private_input_and_stale_matches_cannot_cross(self):
        ignored = dict(proofProgress="private", advice={"choice": "private"},
                       sourceDiscovery=dict(status="historical", candidates=[{"private": 1}]))
        self.assertEqual(evidence.packet(ignored), evidence.packet({}))
        self.assertFalse(evidence.packet(ignored)["cards"])
