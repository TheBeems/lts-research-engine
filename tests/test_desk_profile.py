import json
from datetime import datetime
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

    def test_stale_activity_keeps_the_1102_streak_across_rounds(self, curl):
        curl.side_effect = [page(1), page(2)]
        snapshot = dict(profile("Example"), localLeases=0)
        stamp = datetime.fromisoformat(snapshot["asOf"]).timestamp()
        save = Mock()
        with TemporaryDirectory() as folder:
            marker = Path(folder) / "new-round"
            ids = ["first", "second"]
            with self.assertRaises(ValueError):
                reset_once(snapshot, marker, ids, stamp, 0, save)
            for change, count, wait in [
                ({"complete": False}, 2, 0), ({"visibleLease": True}, 2, 0),
                ({"localLeases": 1}, 2, 0), ({"visibleLease": None}, 2, 0),
                ({}, 2, 1), ({}, 10, 0),
                ({"asOf": "2099-01-01T00:00:00+00:00"}, 2, 0),
            ]:
                with self.assertRaises(ValueError):
                    reset_once(snapshot | change, marker, [str(n) for n in range(count)], stamp, wait,
                               save, carry_1102=True)
                self.assertFalse(marker.exists())
            with patch("lts_research.desk_backoff.time.time", return_value=stamp + 29):
                with self.assertRaises(ValueError):
                    reset_once(snapshot, marker, ids, stamp, 0, save, carry_1102=True)
                self.assertFalse(marker.exists())
            reset_once(snapshot, marker, ids, stamp + 3600, 0, save, carry_1102=True)
            self.assertEqual(snapshot["consecutive"], 2)
            self.assertTrue(snapshot["carried1102"])
            record = json.loads(marker.read_text())
            self.assertTrue(record["carried1102"])
            self.assertEqual(record["previous"], ids)
            # A later fresh page for the same round must not clear the next incident.
            reset_once(snapshot, marker, ids + ["third"], stamp - 1, 0, save)
            save.assert_not_called()
            reset_once(snapshot, marker.with_name("later"), ids, stamp - 1, 0,
                       save, carry_1102=True)
            save.assert_called_once_with([])
            self.assertEqual(snapshot["consecutive"], 0)
            self.assertFalse(snapshot["carried1102"])
