import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lts_research.config import ConfigError
from lts_research.lts.public import listing


class Public(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.first = self.page("one")
        self.last = self.page("two")
        self.write(0, self.first)
        self.write(1, self.last)

    def page(self, key):
        return dict(total=2, upstream=dict(repo="example", commit="pinned"),
                    items=[dict(id=key, title="Example", kind="open", excerpt="preview\ud835",
                                claimed=False, pending=False, solved=False)])

    def write(self, offset, data):
        (self.root/f"{offset}.json").write_text(json.dumps(data), encoding="utf-8")

    def test_digest_and_preview(self):
        src = listing(self.root)
        self.assertEqual(len(src.rows), 2)
        self.assertTrue(src.detail("two")["previewAdjusted"])
        self.assertFalse(src.detail("two")["eligible"])
        self.last["items"][0]["pending"] = True
        self.write(1, self.last)
        changed = listing(self.root)
        self.assertNotEqual(src.pin, changed.pin)
        self.assertEqual(changed.detail("two")["status"], "pending")

    def test_missing_duplicate_and_drift(self):
        for invalid in [self.first, dict(self.last, total=3), dict(self.last, items=[]),
                        dict(self.last, upstream={"commit":"next"}), dict(self.last,offset=2)]:
            self.write(1, invalid)
            with self.assertRaises(ConfigError):
                listing(self.root)
        (self.root/"1.json").unlink()
        with self.assertRaises(ConfigError):
            listing(self.root)

    def test_scoped_cli(self):
        from lts_research.cli import parser
        from lts_research.lts.search_cli import execute
        from lts_research.lts.catalogue import SQLite
        dest = self.root / "public.sqlite"
        args = parser().parse_args(["--config-dir", str(self.root/"settings"), "catalogue", "index-public",
                                    str(self.root), "--output", str(dest), "--profile", "deep-research"])
        with self.assertRaises(ConfigError):
            execute(args)
        self.assertFalse(dest.exists())
        args.role = "scout"
        info = execute(args)
        self.assertEqual(info["scope"], "discovery-only")
        self.assertEqual(info["adjusted"], 2)
        self.assertEqual(SQLite(dest).search("Example", 0, 3)["total"], 2)
        with self.assertRaises(ConfigError):
            execute(args)
