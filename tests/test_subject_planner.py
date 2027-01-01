import unittest
from collections import Counter

from lts_research.skills.subject_planner import FACTORS, allocate, plan


def fixture(keys=("math", "physics", "neurology")):
    return dict(registry={k: dict(status="limited", digest="ok") for k in keys},
                offers={k: dict(reviewedDigest="ok", eligible=True, available=True, maxCost=3) for k in keys},
                workers=5, unitSeconds=60, remaining=dict(agents=4, cost=4, wallSeconds=30, agentSeconds=100))


class Budgets(unittest.TestCase):
    def test_distribution_and_carry(self):
        for n in (2, 6, 7, 20):
            options = {str(k): dict(scores=dict.fromkeys(FACTORS, k)) for k in range(n)}
            history = []
            for _ in range(100):
                key, bucket = allocate(options, history, 60)
                history.append(dict(subject=key, bucket=bucket, agentSeconds=60))
                if bucket == "opportunity":
                    self.assertEqual(key, str(n-1))
            self.assertEqual(Counter(r["bucket"] for r in history),
                             dict(coverage=60, opportunity=30, exploration=10))
            counts = Counter(r["subject"] for r in history if r["bucket"] == "coverage")
            self.assertEqual(len(counts), n)
            self.assertLessEqual(max(counts.values()) - min(counts.values()), 1)

    def test_caps_exclusions_and_override(self):
        data = fixture()
        data["offers"]["physics"]["available"] = False
        result = plan(data)
        self.assertEqual((result["route"], result["wallSeconds"], result["workers"]), ("formalize", 25, 4))
        self.assertEqual(set(result["excluded"]), {"neurology", "physics"})
        self.assertEqual(plan(dict(data, subject="math", route="open"))["route"], "open")
        data["offers"]["neurology"]["authorizedTarget"] = "neuro-1"
        self.assertEqual(plan(dict(data, subject="neurology"))["deskArguments"], ["--problem", "neuro-1"])
        for name in data["remaining"]:
            with self.assertRaises(ValueError):
                plan(dict(data, remaining=dict(data["remaining"], **{name: 0})))
        with self.assertRaises(ValueError):
            plan(dict(data, subject="physics"))

    def test_unknown_scores_and_invalid_override(self):
        data = fixture()
        self.assertEqual(plan(data)["shares"], dict(coverage=90, exploration=10))
        with self.assertRaises(ValueError):
            plan(dict(data, subject="math", route=""))
        data["offers"]["math"]["scores"] = []
        with self.assertRaises(ValueError):
            plan(data)
