import io
import unittest
from unittest.mock import patch

from lts_research.config import ConfigError
from lts_research.ledger import canonical
from lts_research.research.meter import pipe
from tests import test_native


def totals(n, cached=20, out=40):
    return dict(inputTokens=n, cachedInputTokens=cached, outputTokens=out, totalTokens=n+out,
                reasoningOutputTokens=10)


def event(thread, turn, kind, value=None):
    if kind == "usage":
        return dict(method="thread/tokenUsage/updated", params=dict(threadId=thread, turnId=turn,
                    tokenUsage=dict(total=value, last=totals(70))))
    return dict(method="turn/started" if kind == "start" else "turn/completed",
                params=dict(threadId=thread, turn=dict(id=turn, status=kind, items=["private transcript"])))


class Meter(unittest.TestCase):
    def setUp(self):
        self.f = test_native.Native()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.host["counterBaseline"] = totals(200)
        self.f.begin()
        self.task = self.f.worker()
        self.thread = self.task+"-agent"

    def send(self, kind, value=None, turn="a", thread=None):
        return self.f.call("meter", session=self.f.sid, event=event(thread or self.thread, turn, kind, value))

    def recovery(self, **changes):
        request = dict(session=self.f.sid, task=self.task, thread=self.thread,
                       finalTurn="a", terminated=True, drained=True)
        return self.f.call("recover", **(request | changes))

    def test_disconnect_holds_reservation_and_checkpoints_only_aggregate(self):
        from contextlib import closing
        import sqlite3
        from lts_research.memory.shared import checkpoint
        from lts_research.config import parse

        self.send("start")
        self.send("usage", totals(240))
        pipe(self.f.db, self.f.root, self.f.sid, io.BytesIO(b'{"id":800,"result":{}}\n'))
        with self.assertRaises(ConfigError):
            self.f.finish(self.task, finalTurn="a", usage=None, status="cancelled")
        for bad in (dict(terminated=False), dict(drained=1), dict(thread="other"),
                    dict(finalTurn="stale"), dict(task="wrong")):
            with self.assertRaises(ConfigError):
                self.recovery(**bad)
        result = self.recovery()
        task = result["tasks"][self.task]
        self.assertEqual((task["status"], task["meter"]["status"]), ("cancelled", "open"))
        self.assertEqual(result["coverage"]["netLowerBound"], 260)
        self.assertEqual(result["held"], 15000)
        with self.assertRaises(ConfigError):
            self.recovery()
        with self.assertRaises(ConfigError):
            self.f.worker(role="wiki_scout", question="Another question")
        closed = self.f.call("close", session=self.f.sid, usage=self.f.usage, balance=60)
        self.assertIsNone(closed["tokens"])
        self.assertEqual(closed["held"], 13000)
        self.assertEqual(closed["coverage"], dict(netLowerBound=560, cachedLowerBound=70,
                                                  missingFinal=1, transportLosses=1))
        with closing(sqlite3.connect(self.f.root/"vault/sessions.sqlite")) as db:
            state = parse(db.execute("SELECT data FROM research_sessions").fetchone()[0])
        row = checkpoint(state, None, closed["tokens"])
        self.assertIsNone(row["tokens"])
        self.assertEqual(row["coverage"], closed["coverage"])
        self.assertNotIn(self.thread, str(row))

    def test_recover_reconciles_exact_turn_once_and_keeps_cancellation(self):
        self.send("start")
        self.send("usage", totals(240))
        self.recovery()
        req = dict(session=self.f.sid, task=self.task, thread=self.thread, finalTurn="a",
                   usage=dict(input=280, cached=30, output=50))
        for bad in (dict(thread="other"), dict(finalTurn="other"),
                    dict(usage=dict(input=300, cached=20, output=35)),
                    dict(usage=dict(input=300, cached=90, output=180))):
            with self.assertRaises(ConfigError):
                self.f.call("reconcile", **(req | bad))
        result = self.f.call("reconcile", **req)
        self.assertEqual(result["coverage"]["netLowerBound"], 300)
        self.assertEqual(result["held"], 2000)
        self.assertEqual(result["tasks"][self.task]["status"], "cancelled")
        with self.assertRaises(ConfigError):
            self.f.call("reconcile", **req)
        closed = self.f.call("close", session=self.f.sid, usage=self.f.usage, balance=60)
        self.assertEqual(closed["tokens"], 600)
        self.assertEqual(closed["coverage"]["missingFinal"], 0)

    def test_recover_before_any_receipt_preserves_unknown(self):
        self.send("start")
        result = self.recovery()
        self.assertIsNone(result["coverage"]["netLowerBound"])
        self.assertIsNone(result["coverage"]["cachedLowerBound"])

    def test_disconnect_on_revision_preserves_first_turn(self):
        self.send("start")
        self.send("usage", totals(240))
        self.send("completed")
        with self.assertRaises(ConfigError):
            self.recovery()
        self.f.call("revise", session=self.f.sid, task=self.task, thread=self.thread, finalTurn="a",
                    snapshot=str(self.f.snapshot), balance=60, delta="Check boundary")
        self.send("start", turn="b")
        result = self.recovery(finalTurn="b")
        self.assertEqual(result["coverage"]["netLowerBound"], 260)

    def test_recover_lead_requires_stopped_team_and_baseline(self):
        self.send("start", thread="lead-1")
        self.send("usage", totals(300, 30, 55), thread="lead-1")
        req = dict(session=self.f.sid, thread="lead-1", finalTurn="a", terminated=True, drained=True)
        with self.assertRaises(ConfigError):
            self.f.call("recover", **req)
        self.f.finish(self.task)
        result = self.f.call("recover", **req)
        self.assertTrue(result["leadTransportLost"])
        self.assertEqual(result["leadTurn"], "a")
        with self.assertRaises(ConfigError):
            self.send("completed", thread="lead-1")
        for turn, usage in (("a", self.f.usage), ("b", None)):
            with self.assertRaises(ConfigError):
                self.f.call("close", session=self.f.sid, balance=60, finalTurn=turn, usage=usage)
        closed = self.f.call("close", session=self.f.sid, balance=60, finalTurn="a", usage=None)
        self.assertIsNone(closed["tokens"])
        self.assertEqual(closed["coverage"], dict(netLowerBound=405, cachedLowerBound=60,
                                                  missingFinal=1, transportLosses=1))

    def test_pipe_replay_and_settlement(self):
        items = [dict(method="item/completed"), event(self.thread, "a", "start"),
                 event(self.thread, "a", "usage", totals(180)), event(self.thread, "a", "completed")]
        data = b"".join(canonical(i)+b"\n" for i in items)
        with patch("sys.stdout") as out:
            pipe(self.f.db, self.f.root, self.f.sid, io.BytesIO(data))
            self.assertEqual(out.buffer.write.call_count, 3)
        self.send("usage", totals(180))
        self.f.call("revise", session=self.f.sid, task=self.task, thread=self.thread, finalTurn="a",
                    snapshot=str(self.f.snapshot), balance=60, delta="Check boundary")
        self.send("start", turn="b")
        self.send("usage", totals(240, 40, 60), "b")
        self.send("completed", turn="b")
        with self.assertRaises(ConfigError):
            self.f.finish(self.task, finalTurn="b")
        result = self.f.finish(self.task, finalTurn="b", usage=None)
        self.assertNotIn("private transcript", str(result))
        self.assertEqual(result["known"], 260)
        self.send("start", thread="lead-1")
        self.send("usage", totals(300, 30, 55), thread="lead-1")
        self.send("completed", thread="lead-1")
        closed = self.f.call("close", session=self.f.sid, usage=None, balance=60, finalTurn="a")
        self.assertEqual(closed["tokens"], 365)
        self.assertEqual(closed["metered"], 365)
        self.assertEqual(closed["cached"], 50)

    def test_lost_and_delayed(self):
        self.send("start")
        self.send("interrupted")
        with self.assertRaises(ConfigError):
            self.f.worker(role="wiki_scout", question="Another question")
        with self.assertRaises(ConfigError):
            self.f.finish(self.task, finalTurn="a", usage=None)
        self.send("usage", totals(130))
        self.assertEqual(self.f.finish(self.task, finalTurn="a", usage=None, status="cancelled")["known"], 150)

    def test_missing_stays_unknown(self):
        self.send("start")
        self.send("interrupted")
        result = self.f.finish(self.task, finalTurn="a", usage=None, status="cancelled")
        self.assertIsNone(result["tokens"])
        self.assertEqual(result["held"], 15000)

    def test_identity_monotonicity_and_budget(self):
        for other in (self.thread, "unknown"):
            with self.assertRaises(ConfigError):
                self.send("usage", totals(180), thread=other)
        self.send("start")
        self.send("usage", totals(200))
        with self.assertRaises(ValueError):
            self.send("usage", totals(180))
        with self.assertRaises(ConfigError):
            self.send("usage", totals(240), turn="foreign")
        self.assertTrue(self.send("usage", totals(12990))["overrun"])
        with self.assertRaises(ConfigError):
            self.f.worker(role="wiki_scout", question="Another question")
        self.send("completed")
        state = self.f.finish(self.task, finalTurn="a", usage=None)
        self.assertEqual(state["tasks"][self.task]["status"], "quarantined")

    def test_partial_history_cannot_be_erased(self):
        self.send("start")
        self.send("usage", totals(240))
        self.send("completed")
        self.f.call("revise", session=self.f.sid, task=self.task, thread=self.thread, finalTurn="a",
                    snapshot=str(self.f.snapshot), balance=60, delta="Check boundary")
        self.send("start", turn="b")
        self.send("interrupted", turn="b")
        self.f.finish(self.task, finalTurn="b", usage=None, status="cancelled")
        with self.assertRaises(ConfigError):
            self.f.call("reconcile", session=self.f.sid, task=self.task,
                        usage=dict(input=0, cached=0, output=0))
        result = self.f.call("reconcile", session=self.f.sid, task=self.task, usage=self.f.usage)
        self.assertEqual(result["known"], 300)

    def test_intermediate_receipt_can_advance_before_drain(self):
        self.send("start")
        self.send("usage", totals(100))
        self.send("completed")
        with self.assertRaises(ConfigError):
            self.f.finish(self.task, usage=None)
        self.send("usage", totals(200))
        state = self.f.finish(self.task, usage=None, finalTurn="a")
        self.assertEqual(state["known"], 220)

    def test_zero_receipt_is_not_missing(self):
        self.send("start")
        self.send("interrupted")
        zero = dict(inputTokens=0, cachedInputTokens=0, outputTokens=0, totalTokens=0)
        self.assertFalse(self.send("usage", zero)["pending"])
        state = self.f.finish(self.task, status="cancelled", finalTurn="a", usage=None)
        self.assertEqual(state["tasks"][self.task]["cost"], 0)
