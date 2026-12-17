from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lts_research.config import ConfigError
from lts_research.project import doctor, initialize, local, settings
from lts_research.store import Store


class Project(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"my research"

    def test_isolated_settings(self):
        first = initialize(self.root)
        self.assertEqual(first["profile"], "quick-research")
        self.assertEqual(first["history"], "absent")
        self.assertFalse(first["localLean"] or first["dispatch"] or first["paidCredits"])
        self.assertFalse((self.root/".codex").exists())
        self.assertTrue((self.root/"proofs").is_dir())
        with Store(settings(self.root)) as db:
            db.bind(dict(teamId="solo"), action="select")
        self.assertEqual(doctor(self.root)["team"], "solo")
        with self.assertRaises(ConfigError):
            initialize(self.root, True)
        self.assertEqual(doctor(self.root)["team"], "solo")

    def test_pilot(self):
        data = initialize(self.root, True)
        self.assertEqual((data["profile"], data["team"], data["learning"], data["history"]),
                         ("deep-research", "balanced", "observe", "ready"))
        self.assertEqual((data["mode"], data["strategy"]), ("focused", "one-proof-away"))
        (self.root/"AGENTS.md").write_bytes(b"edited")
        with self.assertRaises(ConfigError):
            settings(self.root)

    def test_missing_database_does_not_reinitialize(self):
        initialize(self.root)
        path = self.root/".lts/settings/settings.sqlite3"
        path.rename(self.root/"backup")
        with self.assertRaises(ConfigError):
            doctor(self.root)
        self.assertFalse(path.exists())
        with self.assertRaises(ConfigError):
            local(self.root.resolve(), "../elsewhere")

    def test_redirected_project_root_cannot_switch_profile(self):
        other = self.root.with_name("pilot")
        initialize(other, True)
        try:
            self.root.symlink_to(other, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks are unavailable on this host")
        with self.assertRaisesRegex(ConfigError, "root redirected"):
            doctor(self.root)
        with self.assertRaisesRegex(ConfigError, "root redirected"):
            initialize(self.root/"nested")
        self.assertFalse((other/"nested").exists())
