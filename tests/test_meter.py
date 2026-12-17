import io
import unittest
from unittest.mock import patch

from lts_research.config import ConfigError
from lts_research.ledger import canonical
from lts_research.meter import pipe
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
