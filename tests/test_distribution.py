import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.cli import main, mcp
from tools.studies.soak import exercise
from lts_research.lts.target_cli import read_snapshot


class Distribution(unittest.TestCase):
    def test_sample_is_exclusive_and_reproducible(self):
        with TemporaryDirectory() as tmp, patch("sys.stdout", new_callable=io.StringIO), \
                patch("sys.stderr", new_callable=io.StringIO):
            path = Path(tmp)/"sample"
            args = ["--config-dir", tmp, "snapshot", "sample", "--output", str(path)]
            self.assertEqual(main(args), 0)
            self.assertEqual(len(read_snapshot(path)[0].all()), 5)
            path.write_bytes(b"existing")
            self.assertEqual(main(args), 1)
            self.assertEqual(path.read_bytes(), b"existing")

    def test_entry_only_serves(self):
        with patch("lts_research.cli.main") as dispatch:
            mcp(["index", "--config-dir", "folder", "--profile", "quick-research"])
            dispatch.assert_called_once_with(["--config-dir", "folder", "catalogue", "serve",
                                              "index", "--profile", "quick-research"])

    def test_shutdown(self):
        sample = exercise(.3, .005)
        self.assertEqual(sample["orphanThreads"], 0)
        self.assertLessEqual(sample["peakCache"], 64)
