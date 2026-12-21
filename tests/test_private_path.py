from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from lts_research import onboarding, private_path
from lts_research.config import ConfigError


class PrivatePath(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.marker = self.root / ".git"
        self.target = self.root / "Research"

    def test_only_read_only_empty_markers_are_ignored(self):
        self.marker.mkdir()
        with patch.object(private_path, "_read_only", return_value=False):
            self.assertFalse(private_path.outside_git(self.target))
        with patch.object(private_path, "_read_only", return_value=True):
            self.assertTrue(private_path.outside_git(self.target))
            self.assertFalse(onboarding.install(self.target, {}, preview=True)["created"])
            self.assertFalse(self.target.exists())
            (self.marker / "HEAD").write_text("ref: refs/heads/main\n")
            self.assertFalse(private_path.outside_git(self.target))
            with self.assertRaises(ConfigError):
                onboarding.install(self.target, {}, preview=True)

    def test_gitfiles_symlinks_and_denied_reads_stay_blocked(self):
        with patch.object(private_path, "_read_only", return_value=True):
            self.marker.write_text("gitdir: /some/other/gitdir\n")
            self.assertFalse(private_path.outside_git(self.target))
            self.marker.unlink()
            self.marker.symlink_to(self.root / "absent")
            self.assertFalse(private_path.outside_git(self.target))
            self.marker.unlink()
            self.marker.mkdir()
            with patch.object(private_path.os, "scandir", side_effect=PermissionError):
                self.assertFalse(private_path.outside_git(self.target))

    def test_real_repositories_and_redirects_stay_blocked(self):
        with patch.object(private_path, "_read_only", return_value=True):
            for name, args in (("ordinary", []), ("bare", ["--bare"])):
                repo = self.root / name
                subprocess.run(["git", "init", "-q", *args, str(repo)], check=True)
                self.assertFalse(private_path.outside_git(repo / "Research"))
            alias = self.root / "alias"
            alias.symlink_to(self.root / "ordinary", target_is_directory=True)
            self.assertFalse(private_path.outside_git(alias / "Research"))

    def test_nested_research_policy_stays_blocked(self):
        (self.root / ".lts").mkdir()
        (self.root / ".lts/project.json").write_text("{}")
        with patch.object(private_path, "_read_only", return_value=True):
            with self.assertRaises(ConfigError):
                onboarding.install(self.target, {}, preview=True)
