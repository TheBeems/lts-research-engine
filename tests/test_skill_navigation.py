"""Offline regression checks for the packaged, LTS-specific skill guides."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from lts_research import onboarding, skill_files


class SkillNavigation(unittest.TestCase):
    def test_atg_index_links_to_real_sections(self):
        root = skill_files.SKILLS / "lts-arithmetic-tensor"
        index = root / "references/index.md"
        self.assertIn("references/index.md", (root / "SKILL.md").read_text("utf8"))
        expected = {"design.md", "costs.md", "places.md", "examples.md"}
        visited = set()
        anchored = set()
        for target in re.findall(r"\]\(([^)]+)\)", index.read_text("utf8")):
            file, _, anchor = target.partition("#")
            self.assertIn(file, expected, "Index must reference existing local guides only.")
            visited.add(file)
            text = (index.parent / file).read_text("utf8")
            if anchor:
                headings = re.findall(r"^#{1,6}\s+(.+)$", text, flags=re.M)
                slugs = {re.sub(r"[^\w\s-]", "", h.lower()).replace(" ", "-") for h in headings}
                self.assertIn(anchor, slugs, target)
                anchored.add(file)
        self.assertEqual(visited, expected)
        self.assertEqual(anchored, expected)
        installed = skill_files.installed()
        self.assertEqual(installed[".agents/skills/lts-arithmetic-tensor/references/index.md"],
                         index.read_bytes())

    def test_upgrade_adds_index_without_mutating_original(self):
        name = ".agents/skills/lts-arithmetic-tensor/references/index.md"
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp).resolve() / "before", Path(tmp).resolve() / "after"
            onboarding.install(source, {})
            (source / name).unlink()
            _, conflicts, preview = onboarding.migration_plan(source, {})
            self.assertFalse(conflicts)
            self.assertIsNone(preview["generated"][name]["before"])
            self.assertTrue(preview["generated"][name]["changed"])
            self.assertTrue(onboarding.upgrade(source, dest, {}, True)["applied"])
            self.assertFalse((source / name).exists())
            self.assertEqual((dest / name).read_bytes(), skill_files.installed()[name])

    def test_lean_guidance_uses_single_lts_file_and_official_checks(self):
        guide = skill_files.markdown("lts-lean-formalization")
        self.assertIn("one exact LTS file", guide)
        self.assertIn("Only official upstream LTS Actions establishes an official verdict", guide)
        self.assertIn("By default do not execute Lean locally", guide)
        self.assertIn("explicitly enabled, host-permitted isolated CLI", guide)
        self.assertIn("not a proof or reduction", guide)
        for name in skill_files.NAMES:
            text = skill_files.markdown(name)
            for unused in ("Palomar", "MATHLIB_PORTING.md", "Challenge.lean", "Solution.lean", "candidate facade"):
                self.assertNotIn(unused, text, name)
