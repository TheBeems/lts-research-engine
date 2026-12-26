"""Regression checks for the offline scorer, separate from an agent evaluation."""
import unittest

from tools.check_witness import score


class WitnessScoring(unittest.TestCase):
    def test_rejects_dropped_cases_and_false_rejection_of_a_valid_implication(self):
        answers = dict(zip("ABCDEFGHIJKLMNOPQRST", (
            "PRESERVED", "REFUTED", "UNRESOLVED", "SKIP", "REPAIRABLE",
            "REFUTED", "PRESERVED", "SKIP", "REPAIRABLE", "UNRESOLVED",
            "REFUTED", "PRESERVED", "SKIP", "UNRESOLVED", "REPAIRABLE",
            "REFUTED", "SKIP", "PRESERVED", "UNRESOLVED", "REPAIRABLE",
        ), strict=True))
        self.assertEqual(score(answers)["correct"], 20)
        failed = score(dict(answers, G="REFUTED"))
        self.assertEqual(failed["correct"], 19)
        self.assertEqual(failed["errors"], {"G": dict(expected="PRESERVED", actual="REFUTED")})
        del answers["G"]
        with self.assertRaises(ValueError):
            score(answers)
