from pathlib import Path
import unittest

from lts_research.config import fingerprint, parse
from lts_research.evaluation_bench import AUDIT, LIMITS
from lts_research.trials import decision

DOCS = Path(__file__).resolve().parents[1] / "docs"


class Evidence(unittest.TestCase):
    def test_paired_scorecards_have_identical_answers(self):
        reports = []
        for suffix, system in (("results", "win32"), ("ubuntu", "linux")):
            envelope = parse((DOCS / f"sprint-10d-{suffix}.json").read_bytes())
            result = envelope["result"]
            self.assertEqual(envelope["sha256"], fingerprint(result))
            self.assertEqual(result["environment"]["os"], system)
            self.assertTrue(result["passed"] and decision(result["cases"], LIMITS))
            self.assertEqual(result["suite"], "S10")
            self.assertEqual(result["checks"]["auditedPayload"], AUDIT["sha256"])
            self.assertIsNone(result["checks"]["officialOutcomes"])
            for name, arm in result["checks"]["arms"].items():
                cost = sum(sum(worker.values()) for worker in arm["roles"].values())
                self.assertEqual(cost, arm["tokens"])
                self.assertEqual(cost, sum(n for k, n in AUDIT["tokens"].items() if k.startswith(name+".")))
            reports.append(result)
        for key in ("revision", "checks"):
            self.assertEqual(reports[0][key], reports[1][key])

    def test_hour_of_measured_engine_activity(self):
        report = parse((DOCS / "sprint-10d-soak.json").read_bytes())
        self.assertGreaterEqual(report["elapsed"], 3600)
        self.assertEqual(report["errors"], 0)
        self.assertEqual(report["orphanThreads"], 0)
        self.assertLessEqual(report["peakCache"], 64)
        self.assertGreaterEqual(len(report["series"]), 60)
        previous = -1
        for i, sample in enumerate(report["series"]):
            self.assertGreaterEqual(sample["elapsed"], i * 60)
            self.assertLessEqual(sample["elapsed"], report["elapsed"])
            self.assertGreater(sample["cycles"], previous)
            self.assertLessEqual(sample["cache"], report["peakCache"])
            self.assertLessEqual(sample["peakBytes"], report["peakBytes"])
            previous = sample["cycles"]
        self.assertGreaterEqual(report["cycles"], previous)
