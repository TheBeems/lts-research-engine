import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from lts_research.config import ConfigError
from tools.studies.effort_probe import allowance, main, run, schedule
from lts_research.evaluation.probe_host import ProbeHost
from tests.test_meter import totals


class Fake:
    def __init__(self):
        self.starts = self.calls = 0
        self.balance = 41
        self.reset = 123456

    def limits(self):
        return dict(rateLimits=dict(credits=dict(hasCredits=False), secondary=dict(
            usedPercent=100-self.balance, windowDurationMins=10080, resetsAt=self.reset)))

    def start(self, model, effort, instructions):
        self.starts += 1
        self.marker = "NONE"
        self.i = 0
        self.effort = effort
        return str(self.starts)

    def turn(self, thread, model, effort, prompt, limit):
        if prompt.startswith("Marker "):
            self.marker = prompt.split()[1].rstrip(".")
        self.i += 1
        self.calls += 1
        self.effort = effort or self.effort
        answer = {"42": "13", "43": "13", "44": "15"}[prompt.split("residue of ")[1][:2]]
        return dict(id=str(self.calls), model=model, effort=self.effort,
                    answer=self.marker + " " + answer, totals=dict(
                        input=200*self.i, cached=100*(self.i-1), output=20*self.i, reasoning=10*self.i))


class Experiment(unittest.TestCase):
    def setUp(self):
        self.host = Fake()
        self.plan = schedule(19)
        self.attempts = []

    def probe(self, cap=60000):
        return run(self.host, self.plan, 20, lambda r:self.attempts.append(dict(r)), cap)

    def test_schedule_and_cost(self):
        self.assertEqual(self.plan, schedule(19))
        self.assertNotEqual(self.plan, schedule(21))
        r = self.probe()
        self.assertEqual((r["stop"], self.host.starts, self.host.calls), ("complete", 22, 42))
        self.assertEqual(r["used"], 22*220+20*120)
        self.assertEqual(r["observed"]["cached"], 2000)
        self.assertEqual(r["observed"]["reasoning"], 420)
        self.assertEqual(len(r["comparisons"]), 8)
        self.assertEqual(r["comparisons"][0]["netDelta"], 0)
        self.assertEqual(r["comparisons"][1]["netDelta"], 200)
        self.assertTrue(all(t["answerMatch"] and t["settingsMatch"] for t in r["turns"]))
        implicit = [t for t in r["turns"] if not t["requestedEffort"]]
        self.assertEqual([t["effectiveEffort"] for t in implicit], ["medium", "medium"])
        self.assertNotIn("Marker ", str(r))

    def test_offline_default(self):
        with patch("lts_research.evaluation.probe_host.connect") as conn, redirect_stdout(io.StringIO()):
            self.assertEqual(main([]), 0)
            conn.assert_not_called()

    def test_guards(self):
        self.host.balance = 20
        self.assertEqual(self.probe()["stop"], "weekly-reserve")
        self.assertEqual(self.host.starts, 0)
        self.host.balance = 21
        self.assertEqual(self.probe(15000)["stop"], "token-headroom")
        self.assertEqual(self.host.calls, 1)
        limits = self.host.limits()
        limits["rateLimits"]["credits"]["hasCredits"] = True
        with self.assertRaises(ConfigError):
            allowance(limits)
        with self.assertRaises(ConfigError):
            allowance(dict(rateLimits={}))

    def test_exhaustion_is_never_permission_to_dispatch(self):
        from lts_research.readiness import account_observation
        from time import time
        weekly = dict(windowDurationMins=10080, resetsAt=int(time())+3600, usedPercent=35)
        short = dict(windowDurationMins=300, resetsAt=int(time())+60, usedPercent=100)
        limits = dict(ordinaryUsageAllowed=True, rateLimits=dict(
            credits=dict(hasCredits=False), primary=short, secondary=weekly))
        with self.assertRaisesRegex(ConfigError, "Exhausted quota"):
            allowance(limits)
        report = account_observation(limits)
        self.assertEqual((report["status"], report["remaining"]), ("blocked", 65))
        weekly["resetsAt"] = 10**30
        self.assertEqual(account_observation(limits)["status"], "unknown")

    def test_lost_reply_and_mismatched_host(self):
        with patch.object(self.host, "turn", side_effect=OSError):
            with self.assertRaises(OSError):
                self.probe()
        self.assertTrue(self.attempts[-1]["pending"])
        original = self.host.turn
        with patch.object(self.host, "turn", side_effect=lambda *a: dict(original(*a), effort="low")):
            with self.assertRaises(ConfigError):
                self.probe()
        self.assertEqual(self.attempts[-1]["used"], 220)
        self.assertEqual(self.attempts[-1]["stop"], "unconfirmed")

    def test_explicit_zero_reserve_still_rejects_exhaustion(self):
        self.host.balance = 1
        self.assertEqual(run(self.host, self.plan[:1], 0, lambda _: None)["stop"], "complete")
        self.host.balance = 0
        with self.assertRaises(ConfigError):
            run(self.host, self.plan, 0, lambda _: None)
        self.assertEqual(self.host.calls, 3)

    def test_limit_crossed_before_dispatch_or_changed_window(self):
        begin = self.host.start
        def drop(*args):
            self.host.balance = 20
            return begin(*args)
        with patch.object(self.host, "start", side_effect=drop):
            self.assertEqual(self.probe()["stop"], "weekly-reserve")
        self.assertEqual(self.host.calls, 0)
        self.host.balance = 55
        def reset(*args):
            self.host.reset += 604800
            return begin(*args)
        with patch.object(self.host, "start", side_effect=reset), self.assertRaises(ConfigError):
            self.probe()
        self.assertEqual(self.host.calls, 0)

    def test_stdio_protocol_omits_inherited_effort_and_drains_usage(self):
        proc = type("FakeProcess", (), dict(stdin=io.BytesIO()))()
        host = ProbeHost(proc, ".")
        for event in [
                dict(id=1, result=dict(turn=dict(id="t"))),
                dict(method="turn/started", params=dict(threadId="a", turn=dict(id="t"))),
                dict(method="item/completed", params=dict(threadId="a", turnId="t",
                     item=dict(type="agentMessage", text="NONE 15"))),
                dict(method="turn/completed", params=dict(threadId="a", turn=dict(id="t", status="completed"))),
                dict(method="thread/tokenUsage/updated", params=dict(threadId="a", turnId="t",
                     tokenUsage=dict(total=totals(125)))),
                dict(id=2, result=dict(thread=dict(id="a", model="m", reasoningEffort="medium")))]:
            host.messages.put(event)
        row = host.turn("a", "m", None, "plain", 500)
        self.assertEqual((row["effort"], row["totals"]["input"]), ("medium", 125))
        self.assertNotIn(b'"effort"', proc.stdin.getvalue())

    def test_interim_counters_are_not_a_final_receipt(self):
        from queue import Empty
        proc = type("FakeProcess", (), dict(stdin=io.BytesIO()))()
        def receipt(n):
            return dict(method="thread/tokenUsage/updated", params=dict(threadId="a", turnId="t",
                        tokenUsage=dict(total=totals(n))))
        events = [
            dict(id=1, result=dict(turn=dict(id="t"))),
            dict(method="turn/started", params=dict(threadId="a", turn=dict(id="t"))),
            receipt(100),
            dict(method="item/completed", params=dict(threadId="a", turnId="t",
                 item=dict(type="agentMessage", text="NONE 15"))),
            dict(method="turn/completed", params=dict(threadId="a", turn=dict(id="t", status="completed"))),
            dict(id=2, result=dict(thread=dict(id="a", model="m", reasoningEffort="high")))]
        host = ProbeHost(proc, ".")
        with patch.object(host.messages, "get", side_effect=events+[receipt(400), Empty()]):
            self.assertEqual(host.turn("a", "m", "high", "plain", 500)["totals"]["input"], 400)
        host = ProbeHost(proc, ".")
        with patch.object(host.messages, "get", side_effect=events+[Empty()]), self.assertRaises(ConfigError):
            host.turn("a", "m", "high", "plain", 500)
        self.assertIsNotNone(host.active)

    def test_stop_if_host_expands_access(self):
        host = ProbeHost(None, ".")
        result = dict(model="m", reasoningEffort="high", approvalPolicy="never", serviceTier="default",
                      sandbox=dict(type="readOnly", networkAccess=False),
                      thread=dict(id="t", ephemeral=True, model="m", reasoningEffort="high"))
        with patch.object(host, "call", return_value=result):
            self.assertEqual(host.start("m", "high", "synthetic"), "t")
            result["sandbox"]["networkAccess"] = True
            with self.assertRaises(ConfigError):
                host.start("m", "high", "synthetic")

    def test_event_binding_and_interruption(self):
        proc = type("FakeProcess", (), dict(stdin=io.BytesIO()))()
        host = ProbeHost(proc, ".")
        host.active = dict(thread="t", limit=300)
        host.observe("turn/started", dict(threadId="t", turn=dict(id="a")))
        data = dict(threadId="t", turnId="a", tokenUsage=dict(total=totals(100)))
        for key in ("threadId", "turnId"):
            with self.assertRaises(ConfigError):
                host.observe("thread/tokenUsage/updated", data | {key:"other"})
        with self.assertRaises(ConfigError):
            host.observe("item/started", dict(data, item=dict(type="commandExecution")))
        host.observe("thread/tokenUsage/updated", data)
        self.assertEqual(host.active["totals"]["reasoning"], 10)
        with self.assertRaises(ConfigError):
            host.observe("thread/tokenUsage/updated", dict(data, tokenUsage=dict(total=totals(400))))
        self.assertIn(b"turn/interrupt", proc.stdin.getvalue())
