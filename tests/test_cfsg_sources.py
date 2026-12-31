"""Core behavior: selective public theorem advice is local and never proof authority."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from lts_research.skills import cfsg_sources, methods, strategy, strategy_policy
from lts_research import onboarding
from lts_research.cli import main, parser
from lts_research.config import ConfigError, parse
from lts_research.ledger import canonical

FABER = "extra/arxiv-2509.13432/R1/H2"
COLLATZ = "catalogue/CollatzConjecture.collatz_conjecture.R1.H2"


class CfsgDiscovery(TestCase):
    def test_flow_domain_and_distinct_conclusions(self):
        from itertools import permutations
        cards = {r["id"]: r for r in cfsg_sources.catalogue()["entries"]}
        self.assertIn("nonnegative integer", cards["orbital-flow"]["hypotheses"].lower())
        for key, names in (("three-prime-simple", {"herzog_orders", "herzog_iso"}),
                           ("two-arc-normal", {"lemma_6_1", "lemma_6_2"})):
            for status in ("conditional", "unconditional"):
                self.assertEqual({s["symbol"].split(".")[-1] for s in cards[key]["sources"]
                                  if s["status"] == status}, names)

        # Independent matching check for the worked examples.
        def matches(matrix):
            return any(all(matrix[i][j] for i, j in enumerate(p))
                       for p in permutations(range(len(matrix))))

        signed = [[1, 0, 0], [1, 0, 0], [-1, 1, 1]]
        self.assertEqual(list(map(sum, signed)), [1] * 3)
        self.assertEqual(list(map(sum, zip(*signed))), [1] * 3)
        self.assertFalse(matches(signed))
        self.assertTrue(matches([[1, 0, 0], [0, 1, 0], [0, 0, 1]]))
        self.assertFalse(matches([[1, 0], [1, 0]]))
        self.assertFalse(matches([[1, 1], [0, 0]]))

    def test_precise_sources_scope_and_external_status(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("no network")), \
             patch("subprocess.run", side_effect=AssertionError("no clone or execute")):
            odd = cfsg_sources.search(FABER, ["odd-group-order"], query="Feit Thompson")
            ft = next(r for r in odd["entries"] if r["id"] == "odd-group-order")
            self.assertIn("Odd permutation degree", ft["limits"])
            paired = cfsg_sources.search(FABER, ["complete-mapping"], query="Hall Paige")
            hp = next(r for r in paired["entries"] if r["id"] == "hall-paige")
            self.assertIn("not equivalent", hp["limits"])
            self.assertEqual({s["status"] for s in hp["sources"]}, {"conditional", "unconditional"})
            flow = cfsg_sources.search(FABER, ["weighted-matching"], query="orbital flow")
            self.assertIn("orbital-flow", {r["id"] for r in flow["entries"]})
            self.assertFalse(cfsg_sources.search(COLLATZ, ["symmetry", "sylow-structure"])["entries"])
            self.assertFalse(cfsg_sources.search(COLLATZ, query="Hall Paige")["entries"])
            self.assertFalse(cfsg_sources.search("catalogue/other", ["symmetry"])["entries"])
            self.assertTrue(cfsg_sources.search("catalogue/other", ["normal-components"])["entries"])
        for result in (odd, paired, flow):
            self.assertFalse(result["networkUsed"] or result["applied"])
            self.assertIn("4.33.1", result["compatibility"])
            for row in result["entries"]:
                self.assertFalse(row["verified"])
                self.assertTrue(row["reviewRequired"])
                for source in row["sources"]:
                    meta = result["repositories"][source["repo"]]
                    self.assertIn("/blob/" + meta["revision"] + "/", source["url"])
                    self.assertEqual(source["lean"], meta["lean"])
        self.assertEqual(odd["repositories"]["cfsg"]["lean"], "4.37.0")
        self.assertEqual(paired["repositories"]["applications"]["cfsgRevision"],
                         "b74053fde8c09f763d5537cedc5270ef8a8676b0")
        self.assertEqual(paired["repositories"]["applications"]["lean"], "4.36.0")
        bad = deepcopy(cfsg_sources.catalogue())
        bad["entries"][0]["sources"][0]["path"] = "CFSG/../secret.lean"
        with self.assertRaises(ConfigError):
            cfsg_sources.validate(bad)
        with patch("lts_research.skills.cfsg_sources.catalogue", side_effect=OSError("unavailable")):
            self.assertEqual(cfsg_sources.optional(FABER, ["normal-components"])["cfsgDiscovery"]["status"],
                             "unavailable")
            self.assertEqual(cfsg_sources.optional(COLLATZ, ["normal-components"]), {})

    def test_real_cli_preview_and_existing_method_ranking(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            base = ["--project", str(root), "strategy", "preview", FABER,
                    "--gap", "double-coset", "weighted-matching"]
            def run(args):
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(args), 0)
                return parse(out.getvalue())
            plain = run(base)
            queried = run(base + ["--cfsg-query", "orbital flow"])
            self.assertTrue(plain["cfsgDiscovery"]["entries"])
            self.assertIn("orbital-flow", {x["id"] for x in queried["cfsgDiscovery"]["entries"]})
            self.assertEqual(plain["advice"], queried["advice"])
            self.assertFalse(queried["applied"] or queried["cfsgDiscovery"]["applied"])
            for role, picks in methods.select(["double-coset", "weighted-matching"],
                                              ["lead", "strategist"]).items():
                self.assertEqual(picks[0]["name"], "lts-coset-witness-lifting", role)
            off = run(["--project", str(root), "strategy", "preview", COLLATZ, "--gap", "symmetry"])
            self.assertNotIn("cfsgDiscovery", off)

    def test_specialist_routing_uses_exact_gap_and_installed_resources(self):
        from lts_research.skills import desk_skills, skill_files
        cases = [
            ("normal-series", "component-action", "lts-normal-series"),
            ("hall-inheritance", "sylow-normalizer", "lts-sylow-hall-analysis"),
            ("coset-witness-lift", "pin-preserving-lift", "lts-coset-witness-lifting"),
        ]
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            for first, second, skill in cases:
                self.assertIn(skill, desk_skills.OPTIONAL)
                self.assertTrue(all((root / f".agents/skills/{skill}/{name}").is_file()
                                    for name in ("SKILL.md", "references/sources.md",
                                                 "references/examples.md")))
                for role in ("lead", "strategist"):
                    picks = methods.select([first, second], [role])[role]
                    self.assertEqual(picks[0]["name"], skill)
                result = cfsg_sources.search(FABER, [first, second])
                self.assertTrue(any(skill in row["skills"] for row in result["entries"]))
                self.assertFalse(result["networkUsed"] or result["applied"])
            specialists = {case[2] for case in cases}
            arithmetic = methods.select(["recurrence", "descent"], ["lead", "strategist"])
            self.assertFalse(any(pick["name"] in specialists
                                 for picks in arithmetic.values() for pick in picks))
            self.assertFalse(cfsg_sources.search(COLLATZ, ["normal-series"])["entries"])
            for tag, expected in (("quotient-lift", "lts-witness-preservation"),
                                  ("orbit-label", "lts-symmetry-analysis")):
                self.assertEqual(methods.select([tag], ["lead"])["lead"][0]["name"], expected)
            # The registered skill descriptor is the one actually installed.
            self.assertTrue(all(skill_files.description(skill)
                                for _, _, skill in cases))

    def test_lead_context_only_not_shadow_or_trial(self):
        # Actual CLI dispatch with existing plan writer mocked: we test the
        # advisory augmentation rather than duplicate plan/storage tests.
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            ctx = dict(target="arxiv-2509.13432.R1.H2", domain="finite-groups", gap="normal-components")
            data = canonical(dict(context=ctx, initial={}))
            base = ["--project", str(root), "strategy", "start", "20261228-demo", "1"]
            def run(mode, extra=()):
                strategy_policy.configure(root, dict(mode=mode))
                with patch("lts_research.skills.strategy.log.start", return_value=dict(applied=False)) as start, \
                     patch("lts_research.skills.strategy.sys.stdin", SimpleNamespace(buffer=BytesIO(data))):
                    result = strategy.execute(parser().parse_args(base + list(extra)))
                    start.assert_called_once()
                    return result
            self.assertTrue(run("lead")["cfsgDiscovery"]["entries"])
            self.assertTrue(run("adaptive")["cfsgDiscovery"]["entries"])
            self.assertNotIn("cfsgDiscovery", run("shadow"))
            self.assertNotIn("cfsgDiscovery", run("adaptive", ["--test", "AB"]))
