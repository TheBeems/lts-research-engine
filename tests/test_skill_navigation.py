"""Offline regression checks for the packaged, LTS-specific skill guides."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from lts_research import onboarding
from lts_research.skills import skill_files


class SkillNavigation(unittest.TestCase):
    def test_packaged_markdown_links_and_research_paths(self):
        import posixpath
        from tools.skill_baseline import observe
        files = skill_files.installed()
        for path, raw in files.items():
            if not path.endswith(".md"):
                continue
            for target in re.findall(r"\]\(([^()\s]+?\.md)(?:#[^)]*)?\)", raw.decode()):
                if "://" not in target:
                    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
                    self.assertIn(resolved, files, path + " -> " + target)
        root = ".agents/skills/lts-research/"
        report = observe()
        for name in ("assignment-check", "record", "observation"):
            part = "references/" + name + ".md"
            self.assertIn(part.encode(), files[root + "SKILL.md"])
            self.assertEqual(report["referenceBytes"][root + part], len(files[root + part]))

    def test_both_host_routes_survive_install_and_staged_upgrade(self):
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp).resolve() / "old", Path(tmp).resolve() / "new"
            onboarding.install(source, {})
            dot = ".agents/skills/lts-install/references/dot.md"
            codex = ".agents/skills/lts-research/SKILL.md"
            for path in (dot, codex):
                self.assertIn(path, (source/"AGENTS.md").read_text("utf8"))
                self.assertTrue((source/path).is_file())
            (source/dot).unlink()
            self.assertTrue(onboarding.upgrade(source, dest, {}, True)["applied"])
            instructions = (dest/dot).read_text("utf8")
            self.assertIn("dot status", instructions)
            self.assertLess(instructions.index("## Regular research and submissions"),
                            instructions.index("## Optional private trial only"))
            delivery = "../../lts-submit/SKILL.md"
            self.assertIn(delivery, instructions)
            self.assertTrue(((dest/dot).parent/delivery).is_file())
            (source/dot).write_bytes(b"personal")
            self.assertIn(dot, onboarding.upgrade(source, dest.parent/"other", {}, False)["conflicts"])

    def test_root_composition_reachable_from_both_hosts_and_upgrade(self):
        guide = ".agents/skills/lts-mathematical-research/references/root-composition.md"
        entry = (".agents/skills/lts-research/SKILL.md",
                 ".agents/skills/lts-install/references/dot.md")
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp).resolve() / "old", Path(tmp).resolve() / "new"
            onboarding.install(source, {})
            for name in entry:
                self.assertIn("root-composition.md", (source / name).read_text("utf8"))
            self.assertEqual((source / guide).read_bytes(), skill_files.installed()[guide])
            (source / guide).unlink()
            self.assertTrue(onboarding.upgrade(source, dest, {}, True)["applied"])
            self.assertEqual((dest / guide).read_bytes(), skill_files.installed()[guide])
            self.assertFalse((source / guide).exists())
            (source / entry[1]).write_text("custom coordinator notes", "utf8")
            self.assertIn(entry[1], onboarding.upgrade(source, dest.with_name("other"), {}, False)["conflicts"])

    def test_compact_certificate_guide_reachable_and_preserves_local_edits(self):
        guide = ".agents/skills/lts-lean-formalization/references/compact-certificates.md"
        entries = ("lts-mathematical-research", "lts-lean-formalization",
                   "lts-structural-obstruction", "lts-certificate-design")
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp).resolve() / "old", Path(tmp).resolve() / "new"
            onboarding.install(source, {})
            for skill in entries:
                path = source / ".agents/skills" / skill / "SKILL.md"
                self.assertIn("compact-certificates.md", path.read_text("utf8"))
            self.assertEqual((source / guide).read_bytes(), skill_files.installed()[guide])
            (source / guide).unlink()
            self.assertTrue(onboarding.upgrade(source, dest, {}, True)["applied"])
            self.assertEqual((dest / guide).read_bytes(), skill_files.installed()[guide])
            self.assertFalse((source / guide).exists())
            local = source / ".agents/skills/lts-lean-formalization/SKILL.md"
            local.write_text("personal guide", "utf8")
            preview = onboarding.upgrade(source, dest.with_name("conflict"), {}, False)
            self.assertIn(local.relative_to(source).as_posix(), preview["conflicts"])
            self.assertEqual(local.read_text("utf8"), "personal guide")

    def test_exact_previous_specialist_briefs_upgrade_but_local_edits_conflict(self):
        previous = {
            "reducer": ("Find the smallest useful remaining proof obligation.",
                        "Trace an implication to the exact root with every assumption, quantifier and sibling "
                        "preserved. Check reuse first. Give the first unsupported step, a falsifying test and "
                        "any weaker claim that survives."),
            "wiki_scout": ("Find relevant prior attempts and reusable declarations for one target.",
                           "Search permitted sources for the exact target and its closest matches. Return source IDs, "
                           "signatures, assumptions, revision, applicability and gaps in coverage. A matching title "
                           "proves nothing.")}
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "stock"
            onboarding.install(root, {})
            for role, (description, body) in previous.items():
                name = f".codex/agents/lts_{role}.toml"
                path = root / name
                model, effort = (("gpt-6.3-astra", "high") if role == "reducer" else ("gpt-6.2-sol", "medium"))
                old = (f'sandbox_mode = "read-only"\nname = "lts_{role}"\ndescription = "{description}"\n'
                       f'model = "{model}"\nmodel_reasoning_effort = "{effort}"\ndeveloper_instructions = """\n'
                       'Work only on the assigned research question. Use authorized evidence only.\n'
                       'Never delegate, publish, submit work or change permissions. Respect the stop condition.\n'
                       f'{body}\n"""\n').encode()
                path.write_bytes(old)
                files, conflicts, _ = onboarding.migration_plan(root, {})
                self.assertNotIn(name, conflicts)
                self.assertNotEqual(files[name], old)
                path.write_bytes(old + b"# local edit\n")
                self.assertIn(name, onboarding.migration_plan(root, {})[1])
                path.write_bytes(files[name])

    def test_strategy_upgrade(self):
        self.check_skill_upgrade("lts-skill-selection", "strategist.md", "workflow.md")

    def test_structural_upgrades_preserve_local_edits(self):
        for name in ("lts-symmetry-analysis", "lts-structural-obstruction"):
            with self.subTest(name=name):
                self.check_skill_upgrade(name, "methods.md")

    def test_reviewer_gets_shared_coverage_guide_after_upgrade(self):
        name = ".agents/skills/lts-lean-review/references/coverage.md"
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp).resolve() / "old", Path(tmp).resolve() / "new"
            onboarding.install(source, {})
            (source / name).unlink()
            self.assertTrue(onboarding.upgrade(source, dest, {}, True)["applied"])
            self.assertEqual((dest / name).read_bytes(), skill_files.installed()[name])
            self.assertFalse((source / name).exists())

    def test_witness_upgrade_adds_all_resources_and_respects_custom_files(self):
        self.check_skill_upgrade("lts-witness-preservation", "collatz.md")
        files = skill_files.installed()
        root = ".agents/skills/lts-witness-preservation/"
        self.assertIn(b"](references/collatz.md)", files[root + "SKILL.md"])
        self.assertIn(b"](collatz.md)", files[root + "references/examples.md"])

    def test_reconstruction_upgrade_adds_guides_and_respects_custom_files(self):
        self.check_skill_upgrade("lts-differential-reconstruction", "operators.md", "failure-modes.md")

    def test_targeted_method_guides_install_and_upgrade(self):
        for name in ("lts-graded-operator-method", "lts-symbolic-rank-certificates"):
            with self.subTest(name=name):
                self.check_skill_upgrade(name, "source.md")

    def check_skill_upgrade(self, name, *guides):
        base = Path(".agents/skills") / name
        files = [base / "SKILL.md", base / "agents/openai.yaml"]
        files.extend(base / "references" / guide for guide in ("examples.md", *guides))
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp).resolve() / "before", Path(tmp).resolve() / "after"
            onboarding.install(source, {})
            for path in files:
                self.assertEqual((source / path).read_bytes(), skill_files.installed()[path.as_posix()])
                (source / path).unlink()
            self.assertTrue(onboarding.upgrade(source, dest, {}, True)["applied"])
            for path in files:
                self.assertFalse((source / path).exists())
                self.assertEqual((dest / path).read_bytes(), skill_files.installed()[path.as_posix()])
            custom = source / files[-1]
            custom.write_bytes(b"local notes")
            other = dest.with_name("conflict")
            self.assertIn(files[-1].as_posix(), onboarding.upgrade(source, other, {}, True)["conflicts"])
            self.assertFalse(other.exists())
            self.assertEqual(custom.read_bytes(), b"local notes")

    def test_atg_index_links_to_real_sections(self):
        root = skill_files.SKILLS / "lts-arithmetic-tensor"
        index = root / "references/index.md"
        self.assertIn("references/index.md", (root / "SKILL.md").read_text("utf8"))
        expected = {file.name for file in index.parent.glob("*.md") if file != index}
        self.assertTrue(expected)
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
        guide = " ".join(skill_files.markdown("lts-lean-formalization").lower().split())
        # Ordinary copy edits/line wrapping need not preserve entire prose.
        # These three normalized clauses are safety contracts: testing vague
        # keywords would also accept inverted instructions. Runtime gates live
        # in local Lean, source, delivery and verification tests.
        self.assertRegex(guide, r"\b(?:one|single)\b[^.]{0,60}\blts\b[^.]{0,30}\bfile\b")
        clauses = set(re.split(r"(?<=[.!?;])\s+", guide))
        for clause in (
            "only official upstream lts actions establishes an official verdict.",
            "by default do not execute lean locally.",
            "an explicitly enabled, host-permitted isolated cli may supply local compiler diagnostics or the exact lts checker result;",
        ):
            self.assertIn(clause, clauses)
        self.assertRegex(guide, r"\bnot\b[^.]{0,20}\bproof\b[^.]{0,20}\breduction\b")
        for name in skill_files.NAMES:
            text = skill_files.markdown(name)
            for unused in ("Palomar", "MATHLIB_PORTING.md", "Challenge.lean", "Solution.lean", "candidate facade"):
                self.assertNotIn(unused, text, name)
