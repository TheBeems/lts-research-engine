from pathlib import Path
import tempfile
import unittest

from lts_research.ledger import canonical
from tools.studies.meter_replay import replay
from lts_research.research.telemetry import session
from tests import test_native
from tests.test_meter import event, totals


class Telemetry(unittest.TestCase):
    def test_native_lead_baseline_late_and_duplicate_receipts(self):
        f = test_native.Native()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.host["counterBaseline"] = totals(50)
        f.begin()

        def send(turn, kind, value=None):
            f.call("meter", session=f.sid, event=event("lead-1", turn, kind, value))

        send("a", "start")
        send("a", "usage", totals(90))
        send("a", "completed")
        for _ in range(2):
            send("a", "usage", dict(totals(105, 30, 55), reasoningOutputTokens=20))
        req = dict(session=f.sid, finalTurn="a", thread="lead-1", model=f.host["model"], effort=f.host["effort"])
        with self.assertRaises(ValueError):
            f.call("confirm", **dict(req, effort="max"))
        f.call("confirm", **req)
        send("b", "start")
        with self.assertRaises(ValueError):
            f.call("confirm", **req)
        send("b", "usage", dict(totals(125, 45, 80), reasoningOutputTokens=40))
        send("b", "completed")
        data = f.call("turns")
        self.assertEqual((data["total"]["net"], data["total"]["cached"], data["total"]["reasoning"]),
                         (90, 25, 30))
        a, b = data["rows"]
        self.assertEqual((a["net"], b["net"], b["reasoning"]), (60, 30, 20))
        self.assertEqual(a["effectiveEffort"], "high")
        self.assertIsNone(b["effectiveEffort"])
        self.assertNotIn("private transcript", str(data))
        self.assertEqual(data["total"]["net"], f.call("status")["metered"])

    def test_legacy_replay(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = directory/"events.json"
        a = dict(phase=1, net=100, cumulativeNet=100, input=100, cached=30, output=30,
                 reasoning=5, seconds=0.1)
        b = dict(phase=3, net=30, cumulativeNet=130, input=190, cached=100, output=40,
                 reasoning=15, seconds=0.2)
        def run(*rows):
            path.write_bytes(canonical(dict(perRole=dict(reducer=dict(
                model="example", effort="high", turns=rows)))))
            return replay([path])
        result = run(a, b)
        self.assertEqual(result["total"]["cacheRatio"], 100/190)
        self.assertEqual(result["roles"]["reducer"]["followUp"]["net"], 30)
        with self.assertRaises(ValueError):
            replay([path, path])
        for bad in (dict(phase=1), dict(net=31), dict(cached=60), dict(reasoning=16), dict(reasoning=4)):
            with self.assertRaises(ValueError):
                run(a, b | bad)
        self.assertIsNone(run(a, dict(b, reasoning=None))["total"]["reasoning"])
        self.assertIsNone(run()["total"]["net"])

    def test_manual_participant_does_not_disappear(self):
        f = test_native.Native()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.begin()
        f.finish(f.worker())
        for kind in ("start", "usage", "completed"):
            f.call("meter", session=f.sid, event=event("lead-1", "t", kind, totals(100)))
        self.assertEqual(f.call("status")["known"], 300)
        result = f.call("turns")
        self.assertEqual(result["observed"]["net"], 120)
        self.assertFalse(result["complete"])
        self.assertEqual(result["unmeteredRoles"], ["reducer"])
        self.assertIsNone(result["total"]["net"])

    def test_old_ledger_coverage(self):
        result = session(dict(id="s", tasks={}, meter=dict(seen=["a", "b"])))
        self.assertEqual(result["unavailableTurns"], 2)
        self.assertIsNone(result["total"]["net"])
