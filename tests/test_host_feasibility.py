import unittest

from lts_research.config import ConfigError
from lts_research.research.host_feasibility import assess_host, require_host
from lts_research.research.meter import ingest, settle
from tests.test_meter import event, totals


NOW = 1_800_000_000
CATALOGUE = dict(source="signed-in", catalogueMatch=True, unsupported=[])
LIMITS = dict(rateLimits=dict(credits=dict(hasCredits=False, unlimited=False),
                             primary=dict(usedPercent=40, windowDurationMins=10080, resetsAt=NOW + 400)),
              ordinaryUsageAllowed=True)
OBSERVATIONS = dict(catalogue=CATALOGUE, limits=LIMITS, now=NOW, measured_at=NOW, reserve=30)


class Feasibility(unittest.TestCase):
    def test_signed_in_observations_cannot_lift_controller_blocks(self):
        for runtime in ("desktop", "codex-stdio"):
            result = assess_host(runtime, **OBSERVATIONS)
            self.assertEqual(result["catalogue"], "advertised-match")
            self.assertEqual(result["weeklyAllowance"], "above-reserve")
            self.assertFalse(result["ready"])
            self.assertNotIn("weekly-allowance", result["blockers"])
            self.assertIn("included-only", result["blockers"])
            self.assertIn("terminal-usage", result["blockers"])
            self.assertNotIn("resetsAt", str(result))
            self.assertNotIn("usedPercent", str(result))
            with self.assertRaisesRegex(ConfigError, "Automatic research host blocked"):
                require_host(runtime, **OBSERVATIONS)

    def test_current_quota_and_matching_catalogue_are_required(self):
        rate = LIMITS["rateLimits"]
        bad_percentage = rate | dict(primary=rate["primary"] | dict(usedPercent=True))
        cases = [
            (dict(measured_at=NOW - 301), "missing-or-stale"),
            (dict(measured_at=NOW + 1), "missing-or-stale"),
            (dict(reserve=60), "reserve-reached"),
            (dict(limits=LIMITS | dict(ordinaryUsageAllowed=False)), "included-usage-unconfirmed"),
            (dict(limits=LIMITS | dict(rateLimitsByLimitId={"codex": rate | dict(spendControlReached=True)})),
             "included-usage-unconfirmed"),
            (dict(limits=LIMITS | dict(rateLimits=rate | dict(credits=dict(hasCredits=False, unlimited=True)))),
             "included-usage-unconfirmed"),
            (dict(limits={"rateLimits": 1}), "missing-or-unusable"),
            (dict(limits=LIMITS | dict(rateLimits=bad_percentage)), "missing-or-unusable"),
            (dict(now=NOW + 400, measured_at=NOW + 400), "missing-or-unusable"),
            (dict(limits=LIMITS | dict(ordinaryUsageAllowed=None)), "included-usage-unconfirmed"),
        ]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                result = assess_host("codex-stdio", **(OBSERVATIONS | changes))
                self.assertEqual(result["weeklyAllowance"], expected)
                self.assertIn("weekly-allowance", result["blockers"])
        self.assertIn("model-catalogue", assess_host("desktop", catalogue={"catalogueMatch": True})["blockers"])
        with self.assertRaisesRegex(ConfigError, "Unknown research host"):
            assess_host("unregistered-host")

    def test_interleaved_synthetic_stream_uses_the_existing_session_meter(self):
        worker = dict(thread="worker", status="running", reserved=150)
        state = dict(lead="lead", leadTokens=500, tasks={"reserved-role": worker})
        ingest(state, event("lead", "a", "start"))
        with self.assertRaisesRegex(ConfigError, "Unassigned"):
            ingest(state, event("unbound", "b", "start"))
        ingest(state, event("worker", "b", "start"))
        ingest(state, event("lead", "a", "completed"))
        self.assertIsNone(settle(state, None, "a"))
        receipt = ingest(state, event("lead", "a", "usage", totals(240)))
        self.assertEqual(receipt["charged"], 260)
        self.assertEqual(settle(state, None, "a"), dict(input=240, cached=20, output=40))
        receipt = ingest(state, event("worker", "b", "usage", totals(140)))
        self.assertTrue(receipt["stop"])
        with self.assertRaisesRegex(ConfigError, "Wait for turn completion"):
            settle(worker, None, "b")
        # A dropped feed can establish neither completion nor final usage.
        with self.assertRaisesRegex(ConfigError, "Missing or stale turn"):
            ingest(state, event("worker", "other-turn", "interrupted"))
        self.assertIn("interruption", assess_host("codex-stdio")["blockers"])
