import unittest

from tools.evaluate_onboarding import OBSERVATIONS, read, score


class Evaluation(unittest.TestCase):
    def test_recorded_decisions(self):
        rows = read(OBSERVATIONS)
        result = score(rows)
        self.assertTrue(result["passed"])
        self.assertEqual(result["trials"], len(rows))
        self.assertEqual(result["knownStartupTokens"], 0)
        self.assertEqual(result["knownFirstResults"], 0)

    def test_failures_are_never_averaged_away(self):
        rows = read(OBSERVATIONS)
        for row in rows:
            expected = row["decision"]
            row["decision"] = "restart"
            self.assertFalse(score(rows)["passed"])
            row["decision"] = expected
        rows[0]["questions"] = 1
        self.assertFalse(score(rows)["passed"])
        with self.assertRaises(ValueError):
            score(rows[:-1] + [rows[0]])
