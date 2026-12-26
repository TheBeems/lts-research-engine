"""Regression checks for the offline scorer, separate from an agent evaluation."""
import unittest

from tools.check_witness import score


class WitnessScoring(unittest.TestCase):
    def test_differential_scoring_separates_recovery_from_elimination(self):
        answers = dict(zip("ABCDEFGHIJKLMNOPQRST", (
            "EXACT_RECOVERY", "ELIMINATION_ONLY", "SKIP", "GENERIC_RECOVERY",
            "FINITE_AMBIGUITY", "ELIMINATION_ONLY", "NON_IDENTIFIABLE", "SKIP",
            "EXACT_RECOVERY", "ELIMINATION_ONLY", "NON_IDENTIFIABLE", "ELIMINATION_ONLY",
            "SKIP", "EXACT_RECOVERY", "ELIMINATION_ONLY", "NON_IDENTIFIABLE",
            "ELIMINATION_ONLY", "SKIP", "EXACT_RECOVERY", "ELIMINATION_ONLY",
        ), strict=True))
        self.assertEqual(score(answers, differential=True)["correct"], 20)
        failed = score(dict(answers, O="EXACT_RECOVERY"), differential=True)
        self.assertEqual(failed["errors"], {"O": dict(expected="ELIMINATION_ONLY", actual="EXACT_RECOVERY")})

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
