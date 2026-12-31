"""Selective structural advice through the real local CLI; no live work or imports."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from lts_research.skills import methods, strategy, strategy_evidence, strategy_policy, structural_sources
from lts_research import onboarding
from lts_research.cli import main, parser
from lts_research.config import ConfigError, fingerprint, parse
from lts_research.ledger import canonical


class StructuralSources(TestCase):
    def test_local_reference_fit_and_bounded_evidence(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("no network")), \
             patch("subprocess.run", side_effect=AssertionError("no execution")):
            # Explicit concrete tags, not a subject title or generic rank.
            self.assertFalse(structural_sources.optional(["rank", "symmetry", "recurrence"]))
            result = structural_sources.search(["shared-boundary", "seam-correction"])
            self.assertEqual(result["entries"][0]["id"], "gln-exact-gluing")
            self.assertFalse(result["networkUsed"] or result["applied"])
            self.assertLessEqual(len(result["entries"]), structural_sources.LIMIT)
            manual = structural_sources.search(query="Riemann 8K")
            self.assertEqual([r["id"] for r in manual["entries"]], ["riemann-8k"])
            self.assertNotIn("riemann-8k", [r["id"] for r in result["entries"]])
            self.assertFalse(structural_sources.search(query="unrelated theorem")["entries"])
            for gap, declaration in (
                ("normalized-failure", "Sys.Tame.three_circles"),
                ("witness-descent", "exists_down_det"),
                ("rank-minor", "exists_down_det"),
                ("spectral-filtration", "filtration_mono"),
                ("minimal-polynomial-degree", "exists_isHomogeneous_forall_minpolyDegree_le"),
            ):
                result_for_gap = structural_sources.search([gap])["entries"]
                self.assertEqual([r["card"]["declaration"] for r in result_for_gap], [declaration])
            with self.assertRaises(ConfigError):
                structural_sources.search(query="x"*301)
        gluing = result["entries"][0]
        exact = gluing["card"]
        self.assertEqual(exact["source"]["revision"], "9924a353b78b2920c20fdf585ae0e302d6206451")
        self.assertEqual(exact["source"]["blob"], "afd7509589e44ad1cb339f7e7945544cce854b34")
        self.assertEqual(exact["declaration"], "partitionFunction_glued")
        self.assertFalse(exact["verified"] or exact["compatibility"]["importApproved"])
        self.assertTrue(exact["reviewRequired"])
        # No caller-provided card contents/query/private state enter the packet.
        forged = dict(gluing, card={"private": "DO NOT TRANSFER"})
        packet = strategy_evidence.packet(dict(structuralDiscovery={"entries": [forged]},
                                               proofProgress="private"))
        self.assertEqual(packet["cards"], [dict(exact, id=gluing["id"])])
        self.assertLessEqual(len(canonical(packet)), strategy_evidence.LIMIT)
        self.assertEqual(packet.pop("sha256"), fingerprint(packet))
        with patch("lts_research.skills.structural_sources.catalogue", side_effect=OSError("unavailable")):
            self.assertEqual(structural_sources.optional(["exact-gluing"])["structuralDiscovery"]["status"],
                             "unavailable")
            with self.assertRaises(OSError):
                structural_sources.optional(query="gluing")

    def test_actual_cli_lead_and_strategist(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            strategy_policy.configure(root, dict(mode="adaptive"))
            def preview(target, *args):
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(["--project", str(root), "strategy", "preview", target, *args]), 0)
                return parse(out.getvalue())
            faber = preview("extra/arxiv-2509.13432/R1/H2", "--gap", "exact-gluing", "--evidence")
            collatz = preview("catalogue/CollatzConjecture.collatz_conjecture.R2.H2",
                              "--gap", "temporal-observability", "--evidence")
            for result, name, card_id in (
                (faber, "lts-arithmetic-tensor", "gln-exact-gluing"),
                (collatz, "lts-witness-preservation", "duo-temporal-observation"),
            ):
                self.assertFalse(result["applied"])
                for role in ("lead", "strategist"):
                    self.assertEqual(result["advice"][role][0]["name"], name)
                self.assertEqual(result["theoremEvidence"]["cards"][0]["id"], card_id)
                self.assertFalse(result["theoremEvidence"]["cards"][0]["verified"])
                for ref in result["theoremEvidence"]["cards"]:
                    self.assertTrue(ref["reviewRequired"])
            self.assertTrue((root / ".agents/skills/lts-arithmetic-tensor/references/gluing.md").is_file())
            self.assertTrue((root / ".agents/skills/lts-witness-preservation/references/joint-observation.md").is_file())
            unrelated = preview("synthetic-other", "--gap", "rank", "--evidence")
            self.assertNotIn("structuralDiscovery", unrelated)
            self.assertFalse(unrelated["theoremEvidence"]["cards"])
            self.assertFalse(any(unrelated["advice"].values()))
            explicit = preview("synthetic-other", "--gap", "rank", "--structural-query", "Riemann 8K")
            self.assertEqual(explicit["advice"], unrelated["advice"])
            self.assertEqual(explicit["structuralDiscovery"]["entries"][0]["id"], "riemann-8k")
            for gap, name in (
                ("seam-correction", "lts-arithmetic-tensor"),
                ("residual-complexity", "lts-arithmetic-tensor"),
                ("joint-rank", "lts-arithmetic-tensor"),
                ("spectral-filtration", "lts-arithmetic-tensor"),
                ("joint-observation", "lts-witness-preservation"),
                ("distinguishing-witness", "lts-witness-preservation"),
                ("normalized-failure", "lts-structural-obstruction"),
                ("rank-minor", "lts-symbolic-rank-certificates"),
                ("minimal-polynomial-degree", "lts-symbolic-rank-certificates"),
            ):
                for role in ("lead", "strategist"):
                    self.assertEqual(methods.select([gap], [role])[role][0]["name"], name)

    def test_start_advisory_only_and_frozen_modes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            ctx = dict(target="synthetic-other", domain="algebra", gap="exact-gluing")
            data = canonical(dict(context=ctx, initial={}))
            base = ["--project", str(root), "strategy", "start", "20261229-demo", "1"]
            for mode, flags, expected in (
                ("lead", [], True), ("adaptive", [], True),
                ("shadow", [], False), ("off", [], False),
                ("adaptive", ["--test", "AB"], False),
                ("adaptive", ["--test", "BC"], False),
            ):
                strategy_policy.configure(root, dict(mode=mode))
                with patch("lts_research.skills.strategy.log.start", return_value=dict(applied=False)) as start, \
                     patch("lts_research.skills.strategy.sys.stdin", SimpleNamespace(buffer=BytesIO(data))):
                    result = strategy.execute(parser().parse_args(base + flags))
                    start.assert_called_once()
                    self.assertEqual(start.call_args.args[3], ctx)
                self.assertEqual("structuralDiscovery" in result, expected, (mode, flags))
                self.assertFalse(result["applied"])
