import unittest

from lts_research.config import ConfigError
from lts_research.native import install
from tests import test_native
from tests.test_meter import event, totals


class RoundBudget(unittest.TestCase):
    def setUp(self):
        f = self.f = test_native.Native()
        f.setUp()
        self.addCleanup(f.doCleanups)
        install(f.root, f.team)
        req = dict(f.start)
        self.selection = {key: req.pop(key) for key in ("snapshot", "target", "inventory")}
        state = f.call("discover", **req)
        f.sid = state["session"]
        self.selection.update(session=f.sid, balance=60, finalTurn="first")
        f.task = dict(session=f.sid, snapshot=str(f.snapshot), role="reducer", question="gap",
                      balance=60, seconds=100, tokens=500)

    def send(self, thread, turn, n):
        for kind in ("start", "usage", "completed"):
            self.f.call("meter", session=self.f.sid, event=event(thread, turn, kind, totals(n)))

    def test_screened_out_and_unmeasured(self):
        f = self.f
        with self.assertRaises(ConfigError):
            f.worker()
        self.send("lead-1", "first", 100)
        closed = f.call("close", session=f.sid, balance=50, finalTurn="first", usage=None)
        self.assertEqual(closed["tokens"], 120)
        self.assertEqual(closed["discoveryTokens"], 120)
        self.assertIsNone(closed["target"])
        self.assertEqual(f.call("status"), closed)

    def test_cumulative_discovery_coordination_and_retry(self):
        f = self.f
        with self.assertRaises(ConfigError):
            f.call("select", **self.selection)
        self.send("lead-1", "first", 100)
        with self.assertRaises(ConfigError):
            f.call("select", **(self.selection | dict(balance=35)))
        f.call("select", **self.selection)
        with self.assertRaises(ConfigError):
            f.call("select", **self.selection)
        f.call("meter", session=f.sid, event=event("lead-1", "first", "usage", totals(110)))
        self.send("lead-1", "second", 500)
        closed = f.call("close", session=f.sid, balance=50, finalTurn="second", usage=None)
        self.assertEqual((closed["discoveryTokens"], closed["coordinationTokens"], closed["tokens"]),
                         (130, 390, 520))

    def test_startup_is_scoped_and_survives_close(self):
        f = self.f
        self.send("lead-1", "first", 100)
        f.call("select", **self.selection)
        key = f.worker(tokens=2000)
        self.send(key+"-agent", "a", 13500)
        f.finish(key, finalTurn="a", usage=None)
        f.call("close", session=f.sid, balance=50, finalTurn="first", usage=None)
        f.begin()
        self.assertEqual(f.call("reserve", **f.task)["startupTokens"], 13520)
        self.assertIsNone(f.call("status")["discoveryTokens"])

    def test_unknown_stays_unknown(self):
        f = self.f
        state = f.call("close", session=f.sid, balance=50, usage=None)
        self.assertIsNone(state["discoveryTokens"])
        self.assertIsNone(state["tokens"])
