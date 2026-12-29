import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from lts_research.desk_profile import profile, reset_once


def page(n, extra=""):
    event = "Taken" if n == 1 else "Handed back"
    body = f"""<html><h1>@<!-- -->Example</h1>github.com/Example Recent activity
        record as it was at 2020-01-01 10:00 UTC {extra}
        <details class="history-group"><a href="/p/x{n}">test</a>
        <ol><li><span>{event}</span></li></ol></details>
        {n}–{n} of 2 · Page {n} of 2</html>\n200"""
    return Mock(stdout=body.encode())


@patch("lts_research.desk_profile.subprocess.run")
class ActivityTests(unittest.TestCase):
    def test_active_on_second_page(self, curl):
        curl.side_effect = [page(1), page(2, "Active leases: 1")]
        result = profile("Example")
        self.assertTrue(result["visibleLease"])
        self.assertEqual(result["takenWithoutReturn"], 1)
        self.assertEqual(curl.call_count, 2)

    def test_unknown(self, curl):
        for replies in ([page(1), page(1)], [page(1), OSError()], [Mock(stdout=b"error\n200")]):
            curl.side_effect = replies
            with self.assertRaises(ValueError):
                profile("Example")
        curl.side_effect = [page(1)]
        with self.assertRaises(ValueError):
            profile("Other")

    def test_reset_once(self, curl):
        curl.side_effect = [page(1), page(2, "No active leases")]
        result = dict(profile("Example"), localLeases=0)
        save = Mock()
        with TemporaryDirectory() as folder:
            marker = Path(folder) / "round"
            for change, latest, wait in [
                ({"complete": False}, 1, 0), ({"localLeases": 1}, 1, 0),
                ({"visibleLease": True}, 1, 0), ({}, 2_000_000_000, 0), ({}, 1, 30),
            ]:
                with self.assertRaises(ValueError):
                    reset_once(result | change, marker, ["first"], latest, wait, save)
                self.assertFalse(marker.exists())
            reset_once(result, marker, ["first"], 1, 0, save)
            reset_once(result, marker, ["second"], 1, 0, save)
            save.assert_called_once_with([])
            self.assertEqual(json.loads(marker.read_text())["previous"], ["first"])
