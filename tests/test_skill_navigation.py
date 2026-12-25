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
        section_links = 0
        for target in re.findall(r"\]\(([^)]+)\)", index.read_text("utf8")):
            file, _, anchor = target.partition("#")
            self.assertIn(file, expected, "Index must reference existing local guides only.")
            visited.add(file)
            text = (index.parent / file).read_text("utf8")
            if anchor:
                headings = re.findall(r"^#{1,6}\s+(.+)$", text, flags=re.M)
                slugs = {re.sub(r"[^\w\s-]", "", h.lower()).replace(" ", "-") for h in headings}
                self.assertIn(anchor, slugs, target)
                section_links += 1
        self.assertEqual(visited, expected)
        self.assertGreaterEqual(section_links, 20)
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

    def test_exact_previous_managed_guide_upgrades_but_edited_copy_does_not(self):
        # Actual bytes from main fa9f590 (#110), a public managed guide.
        name = ".agents/skills/lts-proof-architecture/SKILL.md"
        old = b'---\nname: lts-proof-architecture\ndescription: Trace the implication from each leaf to the root and account for every sibling.\n---\n\n# Map a reduction\n\nPin the exact conclusion and work backwards. List each required implication with its direction, hypotheses, dependencies and first use. Check that the conjunction of all children suffices. Identify missing siblings, circular dependencies and hidden existence assumptions.\n\nBefore creating separate modules, map each case and its exact complement to the declarations that handle them. Check endpoints under the parent hypotheses. Name the declaration that combines the results and verify that each branch supplies its required conclusion. Repeat for nested cases.\n\nFor each existing lemma use $lts-lemma-transfer. Mark remaining leaves as open until verified. Return the smallest unproved leaf, a falsifying test and the effect on the root if it closes. Keep dependent submissions on hold until their parent has merged and its path is verified.\n'
        self.assertEqual(onboarding.digest(old),
                         "ba4207e06a52bdbec14a3664d9fcb4614e4fd2f38ff3125579d811e88ebcd698")
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp).resolve() / "before", Path(tmp).resolve() / "after"
            onboarding.install(source, {})
            (source / name).write_bytes(old)
            self.assertFalse(onboarding.migration_plan(source, {})[1])
            self.assertTrue(onboarding.upgrade(source, dest, {}, True)["applied"])
            self.assertEqual((dest / name).read_bytes(), skill_files.installed()[name])
            self.assertEqual((source / name).read_bytes(), old)
            (source / name).write_bytes(old+b"custom edit\n")
            self.assertIn(name, onboarding.migration_plan(source, {})[1])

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
