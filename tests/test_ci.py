"""Regression checks for CI selection and distribution privacy."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools.check_distribution import PATTERNS, inspect

SCRIPT = Path(__file__).resolve().parents[1] / "tools/check-pr.sh"


class DeliveryChecks(unittest.TestCase):
    def test_detector_source_and_private_values(self):
        with TemporaryDirectory() as tmp:
            wheel = Path(tmp) / "example.whl"
            name = "lts_research/sample.py"

            def scan(data, license_text=None, *, omit=None, tamper=None, extra=False):
                tracked = {name}
                with ZipFile(wheel, "w") as archive:
                    archive.writestr(name, data)
                    for leaf in PATTERNS:
                        source = "docs/certificates/" + leaf
                        tracked.add(source)
                        if leaf != omit:
                            raw = (SCRIPT.parents[1]/source).read_bytes()
                            archive.writestr("lts_research/patterns/" + leaf,
                                             raw if leaf != tamper else raw + b"-- changed")
                    if extra:
                        archive.writestr("lts_research/patterns/Other.lean", b"-- unlisted")
                    for path in ("LICENSE", "CREDITS.md", "licenses/Apache-2.0.txt", "licenses/lean4-skills-MIT.txt"):
                        body = (SCRIPT.parents[1]/path).read_bytes()
                        if path == "LICENSE" and license_text is not None:
                            body = license_text
                        archive.writestr("lts_research_engine-1.dist-info/licenses/"+path, body)
                return inspect(wheel, tracked)

            self.assertEqual(scan("pattern = 'github_pat_|bearer'")["files"], 5 + len(PATTERNS))
            for change in (dict(omit="FiniteCoverage.lean"), dict(tamper="WitnessPreservation.lean"),
                           dict(extra=True)):
                with self.subTest(change=change), self.assertRaises(AssertionError):
                    scan("example", **change)
            with self.assertRaises(AssertionError):
                scan("example", b"wrong license")
            for value in ("github_pat_" + "x", "GITHUB_PAT_" + "x"*30, "/home/example/data"):
                with self.subTest(value=value), self.assertRaises(AssertionError):
                    scan(value)

    @unittest.skipUnless(shutil.which("sh"), "POSIX shell required, exercised by Ubuntu CI")
    def test_pr_scope(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output(["git", "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                    *args], cwd=root, text=True).strip()

            def change(path):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text("Example\n", encoding="utf-8")
                git("add", ".")
                git("commit", "-qm", "test")

            def scope(base="HEAD~1", title="test: sample"):
                return subprocess.check_output(["sh", SCRIPT.as_posix(), title, base, "HEAD"],
                                               cwd=root, stderr=subprocess.PIPE, text=True).strip()

            git("init", "-q")
            change("engine.py")
            log = root / "CHANGELOG.md"
            log.write_text("## Unreleased\n")
            change("docs/nested/guide.md")
            self.assertEqual(scope(), "full=false")
            for base, title in (("missing", "test: sample"), ("HEAD~1", "invalid")):
                with self.assertRaises(subprocess.CalledProcessError):
                    scope(base, title)
            change("README.md")
            with self.assertRaises(subprocess.CalledProcessError):
                scope()
            for path in ("lts_research/templates/research/AGENTS.md", ".agents/skills/lts-research/SKILL.md",
                         "docs/demo.py", ".github/workflows/ci.yml"):
                log.write_text(log.read_text() + "Change\n")
                change(path)
                self.assertEqual(scope(), "full=true")
            log.write_text(log.read_text() + "Move\n")
            (root / "engine.py").rename(root / "docs/moved.md")
            change("DESIGN.md")
            self.assertEqual(scope(), "full=true")
