"""Offline integration of the imported research references and optional methods."""
from tools import migrate
from contextlib import redirect_stdout
from fractions import Fraction
from hashlib import sha1
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research.skills import desk_skills, methods, skill_files, strategy_policy
from lts_research import onboarding
from lts_research.cli import main
from lts_research.config import parse


def blob(raw):
    return sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


class MethodExtensions(TestCase):
    def test_upstream_text_is_reproduced_with_only_documented_navigation_changes(self):
        files = skill_files.installed()
        root = ".agents/skills/"
        gaussian = files[root + "lts-arithmetic-tensor/references/gaussian-model.md"]
        self.assertEqual(blob(gaussian), "93315a6b4a2001ce54a1f080955220c54fc62020")
        gln = files[root + "lts-mathematical-research/references/gln-proof-methods.md"].decode()
        # Undo only the documented Engine notice and two navigation replacements.
        title = gln.splitlines()[0]
        original = title + "\n\n" + gln[gln.index("These notes extract"):]
        original = original.replace("../../lts-arithmetic-tensor/references/gaussian-model.md",
                                    "../../arithmetic-tensor-geometry/references/gaussian-model.md")
        original = original.replace("https://github.com/kimihiro64/math-research-template/blob/"
                                    "cc777781ced92efa78514926b1c5274a7fc9479b/"
                                    ".agents/skills/absolute-shtuka/SKILL.md",
                                    "../../absolute-shtuka/SKILL.md")
        self.assertEqual(blob(original.encode()), "4c6529815681306537a2bcdf443b6db2a6421d9d")

    def test_advisory_end_to_end_selection_and_installed_guides(self):
        root_prefix = ".agents/skills/"
        references = {
            "gln-constructive-improvement": ("lts-mathematical-research", "gln-proof-methods.md"),
            "gln-bounded-deficit": ("lts-mathematical-research", "gln-proof-methods.md"),
            "weighted-planar-cut": ("lts-arithmetic-tensor", "gaussian-model.md"),
            "gaussian-patch-response": ("lts-arithmetic-tensor", "gaussian-model.md"),
            "invariant-synthesis": ("lts-invariant-synthesis", "examples.md"),
            "transfer-operator": ("lts-transfer-operator", "examples.md"),
        }
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            strategy_policy.configure(root, dict(mode="adaptive"))
            def preview(*tags):
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(["--project", str(root), "strategy",
                                           "preview", "synthetic-transition", "--gap", *tags]), 0)
                return parse(out.getvalue())
            with patch("urllib.request.urlopen", side_effect=AssertionError("no network")):
                for tag, (method, ref) in references.items():
                    with self.subTest(tag=tag):
                        result = preview(tag)
                        self.assertFalse(result["applied"])
                        self.assertTrue(result["reviewRequired"])
                        for role in ("lead", "strategist"):
                            self.assertEqual(result["advice"][role][0]["name"], method)
                        relative = root_prefix + method + "/references/" + ref
                        self.assertEqual((root / relative).read_bytes(), skill_files.installed()[relative])
                for gap, veto in (("invariant-synthesis", "unrealized-transition"),
                                  ("transfer-operator", "negative-weights")):
                    self.assertFalse(any(preview(gap, veto)["advice"].values()))
                # Generic topics do not silently imply any specialized method.
                self.assertFalse(any(preview("collatz", "graph", "spectral")["advice"].values()))
            # The installer includes new optional skill descriptors and all examples.
            for name in ("lts-invariant-synthesis", "lts-transfer-operator"):
                self.assertIn(name, desk_skills.OPTIONAL)
                self.assertTrue((root / root_prefix / name / "SKILL.md").is_file())
                self.assertTrue((root / root_prefix / name / "agents/openai.yaml").is_file())
                self.assertTrue(methods.registry()[name]["stop"])
            # A missing new guide installs side-by-side; a local edited guide
            # remains a conflict and must not be silently overwritten.
            path = Path(root_prefix + "lts-transfer-operator/references/examples.md")
            (root / path).unlink()
            target = root.with_name("updated")
            self.assertTrue(migrate.upgrade(root, target, {}, True)["applied"])
            self.assertEqual((target / path).read_bytes(), skill_files.installed()[path.as_posix()])
            (root / path).write_text("local guide", "utf8")
            blocked = root.with_name("conflict")
            self.assertIn(path.as_posix(), migrate.upgrade(root, blocked, {}, True)["conflicts"])
            self.assertFalse(blocked.exists())
            self.assertEqual((root / path).read_text("utf8"), "local guide")

    def test_exact_failure_drills_distinguish_mass_and_actual_paths(self):
        # Two labeled legal self-loops: weight decays even though escape from
        # the nonterminal state never occurs. Another independent route/return
        # premise is essential to use such a bound for termination.
        one_step_mass = Fraction(1, 4) + Fraction(1, 4)
        for depth in (1, 2, 10):
            self.assertEqual(2**depth * Fraction(1, 4)**depth, one_step_mass**depth)
        self.assertLess(one_step_mass, 1)
        # A strictly decreasing potential on the original two-step chain
        # survives exact replay. Merging a and b introduces a fake self-loop.
        transitions = (("a", "b"), ("b", "exit"))
        potential = {"a": Fraction(2), "b": Fraction(1), "exit": Fraction(0)}
        self.assertTrue(all(potential[source] - potential[target] >= 1
                            for source, target in transitions))
        quotient = {"a": "ab", "b": "ab", "exit": "exit"}
        self.assertIn(("ab", "ab"), {(quotient[x], quotient[y]) for x, y in transitions})
