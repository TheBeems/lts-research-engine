import unittest

from tools.studies.fixtures import call, lines, transcript_events
from lts_research.ledger import Ledger, Usage, canonical
from tools.studies.suite import Metrics, checked_cost, collect


class Accounting(unittest.TestCase):
    def test_two_agent_transcript(self):
        # Independent o200k_base segment lengths. The failed child call is billable.
        counts = [(4, 3 + 4, 4), (0, 4 + 3, 3), (4, 3, 4)]
        events = list(transcript_events())
        for data, (cached, fresh, output) in zip(
                (e["data"] for e in events if e["kind"] == "usage"), counts, strict=True):
            self.assertEqual((data["cached"], data["input"], data["output"]),
                             (cached, cached + fresh, output))
        before = canonical(events)
        result = checked_cost(events)
        self.assertEqual(result["tokens"], 28)
        self.assertEqual(result["breakdown"], {"uncached": 17, "cached": 8, "output": 11})
        self.assertEqual((result["expected"], result["measured"], result["failed"]), (3, 3, 1))
        self.assertEqual(canonical(events), before)

    def test_duplicate_keys_and_distinct_sessions(self):
        events = call(1, 0)
        duplicate = checked_cost(events + events)
        self.assertEqual((duplicate["tokens"], duplicate["duplicates"]), (11, 3))
        other = [dict(e, session="other") for e in events]
        self.assertEqual(checked_cost(events + other + call(1, 1))["tokens"], 33)
        bad = dict(events[2], data=dict(events[2]["data"], output=1))
        with self.assertRaisesRegex(ValueError, "conflicting duplicate"):
            checked_cost(events + [bad])

    def test_missing_child_keeps_reservation(self):
        for counters in ((None, 0, 3), (7, None, 3), (7, 0, None)):
            summary = checked_cost(call(0, 0) + call(1, 1, counters=counters))
            self.assertIsNone(summary["tokens"])
            self.assertIsNone(summary["breakdown"])
            self.assertEqual((summary["held"], summary["measured"], summary["known_spend"]),
                             (20, 1, 11))

    def test_cancel_quarantines_late_evidence_but_reconciles_usage(self):
        request, evidence, usage, cancel = call(1, 1, status="cancelled")
        ledger = Ledger(20, 1)
        for event in (request, cancel, evidence):
            ledger.accept(event)
        self.assertIsNone(ledger.summary()["tokens"])
        with self.assertRaisesRegex(ValueError, "reservation"):
            ledger.accept(call(2, 1)[0])
        ledger.accept(usage)
        ledger.accept(usage)
        self.assertEqual(ledger.summary()["quarantined"], 1)
        self.assertEqual((ledger.spent, ledger.held, len(ledger.active)), (11, 0, 0))

    def test_concurrent_reservations_are_bounded(self):
        ledger = Ledger(40, 2)
        for i in range(2):
            ledger.accept(call(i, i)[0])
        with self.assertRaisesRegex(ValueError, "slot"):
            ledger.accept(call(2, 2)[0])
        for i in (1, 0):
            for event in call(i, i)[1:]:
                ledger.accept(event)
        self.assertEqual((ledger.spent, ledger.peak_held, ledger.peak_slots), (22, 40, 2))
        with self.assertRaisesRegex(ValueError, "reservation"):
            ledger.accept(call(2, 2)[0])

    def test_usage_conventions_and_cumulative_deltas(self):
        self.assertEqual(Usage(3, 10, 4, False).totals(), (3, 10, 4))
        self.assertEqual(Usage(20, 6, 9).delta(Usage(11, 4, 4)).totals(), (7, 2, 5))
        self.assertIsNone(Usage(20, 6, 9).delta(Usage(None, 4, 4)).totals())
        for invalid in [(3, 4, 1), (-1, 0, 0), (False, 0, 1), (10, 2, 0.1)]:
            with self.assertRaises(ValueError):
                Usage(*invalid)
        with self.assertRaises(ValueError):
            Usage(4, 2, 1).delta(Usage(5, 2, 1))
        with self.assertRaises(ValueError):
            Usage(4, 2, 1).delta(Usage(3, 2, 1, False))

    def test_fail_closed(self):
        events = call(0, 0)
        for field in ("target", "revision", "content", "checksum"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                checked_cost([events[0], dict(events[1], data=dict(events[1]["data"], **{field: "bad"}))])
        for invalid in ([events[2]], [dict(events[0], v=2)], [events[0], events[-1]],
                        call(0, 0, counters=(200, 0, 2))):
            with self.assertRaises(ValueError):
                checked_cost(invalid)

    def test_metric_projection_and_replayed_handoff(self):
        events = call(1, 1, handoff=4)
        for e in events:
            e["session"] = "private-session"
        metrics = Metrics()
        ledger = collect(lines(events + events).splitlines(), 2, metrics)
        self.assertEqual(metrics.handoff_tokens, 4)
        self.assertEqual(metrics.latency_ms, 11)
        self.assertNotIn("private-session", str(vars(metrics)) + str(ledger.summary()))
