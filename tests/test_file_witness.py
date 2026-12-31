"""Whole-package identity, including the independently reviewed method notes."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase

from lts_research.lts import file_witness
from lts_research.skills import procedures, subjects
from lts_research import project
from lts_research.cli import parser
from lts_research.config import ConfigError
from lts_research.ledger import canonical, digest


class FileWitness(TestCase):
    folder = "workspace/review/evidence/cs/cs-01/Example-1"

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve() / "private"
        project.initialize(self.root)
        self.base = self.root / self.folder
        self.base.mkdir(parents=True)
        self.data = {"README.md": b"Method, sources and tools. " * 9,
                     "answer.txt": b"0 1 2\n",
                     "claim.json": b'{"problem":"cs-01","by":"example","value":11}'}
        for name, data in self.data.items():
            (self.base/name).write_bytes(data)

    def describe(self):
        return subjects.execute(parser().parse_args(
            ["--project", str(self.root), "subjects", "file-package", self.folder]))

    def test_manifest_order_and_path(self):
        result = self.describe()
        path = "evidence/cs/cs-01/Example-1"
        files = {name: digest(content) for name, content in reversed(self.data.items())}
        self.assertEqual(result["files"], files)
        expected = digest(canonical(dict(format="lts-cs-package-v1", path=path, files=files)))
        self.assertEqual(result["artifactSha256"], expected)
        self.assertFalse(result["publicationAuthorized"])
        self.assertNotEqual(file_witness.identity(path[:-1]+"2", "cs-01", files), expected)
        for name in self.data:
            item = self.base/name
            item.write_bytes(self.data[name] + b" ")
            self.assertNotEqual(self.describe()["artifactSha256"], expected)
            item.write_bytes(self.data[name])

    def test_reject_mismatched_claim_extra_missing_and_redirected_inputs(self):
        for bad in ("../" + self.folder, "vault/" + self.folder, self.folder + "/../Example-1"):
            with self.assertRaises(ConfigError):
                file_witness.describe(self.root, bad)
        extra = self.base/"other"
        extra.write_text("extra")
        with self.assertRaises(ConfigError):
            self.describe()
        extra.unlink()
        claim = self.base/"claim.json"
        for bad in (b"{}", self.data[claim.name].replace(b"11", b"true"),
                    self.data[claim.name].replace(b"11", b"NaN"),
                    self.data[claim.name].replace(b"cs-01", b"cs-02"),
                    self.data[claim.name].replace(b"example", b"other")):
            claim.write_bytes(bad)
            with self.assertRaises(ConfigError):
                self.describe()
        claim.unlink()
        with self.assertRaises(ConfigError):
            self.describe()
        claim.mkdir()
        with self.assertRaises(ConfigError):
            self.describe()

    def test_oversize_answer(self):
        item = self.base/"answer.txt"
        with item.open("wb") as stream:
            stream.truncate(10_000_001)
        with self.assertRaises(ConfigError):
            self.describe()

    def test_redirected_answer(self):
        item = self.base/"answer.txt"
        item.unlink()
        try:
            item.symlink_to(self.base/"README.md")
        except OSError:
            self.skipTest("File symlinks unavailable on this host")
        with self.assertRaises(ConfigError):
            self.describe()

    def test_bind_both_independent_comparisons(self):
        package = self.describe()
        comparison = dict(files=package["files"], direction="above", record=10, measured=11)
        assignment = dict(subject="cs", target="cs-01", route="cs", revision="r1",
                          verifier="file", released=True, stop=False, path=package["path"],
                          artifactSha256=package["artifactSha256"], scopeChecked=True,
                          formatChecked=True, fileCheck=comparison)
        plan = procedures.packet("cs", assignment)
        receipt = dict(assignment, reviewer="reviewer", solver="solver", official=True,
                       approved=True, verdict="accepted", reference="official-1")
        self.assertFalse(procedures.review(plan, receipt)["publicationAuthorized"])
        (self.base/"README.md").write_bytes(self.data["README.md"] + b"update")
        changed = dict(comparison, files=self.describe()["files"])
        with self.assertRaises(ConfigError):
            procedures.packet("cs", dict(assignment, fileCheck=changed))
        for change in (dict(fileCheck=changed), dict(fileCheck=None), dict(verdict="held"),
                       dict(official=False), dict(fileCheck=dict(comparison, record=9)),
                       dict(path=package["path"]+"2"), dict(artifactSha256=None)):
            with self.subTest(change=change), self.assertRaises(ConfigError):
                procedures.review(plan, dict(receipt, **change))
        del assignment["fileCheck"]
        legacy = procedures.packet("cs", assignment)
        with self.assertRaises(ConfigError):
            procedures.review(legacy, receipt)
