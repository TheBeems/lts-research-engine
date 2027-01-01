from copy import deepcopy
from unittest.mock import patch
from unittest import TestCase

from tools.studies.evaluation import trial
from tools.studies.evaluation_bench import AUDIT, BUDGET, compare, score, validate_budget, verify
from tools.studies.soak import exercise
from tools.studies.holdout import COUNT, assess, question, snapshot, solve
from lts_research.lts.targets import Graph
from tools.studies.trials import Payloads


class Holdout(TestCase):
    def test_short_soak_tears_down_real_pool(self):
        data = exercise(seconds=1, interval=.01)
        self.assertGreater(data["cycles"], 0)
        self.assertEqual(data["orphanThreads"], 0)
        self.assertLessEqual(data["peakCache"], 64)

    def test_literal_scorer_rejects_misbound_and_incomplete_answers(self):
        roots = set()
        for i in range(COUNT):
            graph = Graph(snapshot(i))
            key = f"catalogue/holdout_{i}"
            self.assertFalse(roots.intersection(graph.rows))
            roots.update(graph.rows)
            row = graph.open(key)
            answer = solve(row)
            self.assertEqual(answer["question"], question(i))
            self.assertTrue(assess(row, answer))
            for bad in (dict(answer, target=key+"/r"), dict(answer, pin="0"*64),
                        dict(answer, question=question(i+1)), dict(answer, values=answer["values"][:-1]),
                        dict(answer, values=answer["values"]+[0])):
                self.assertFalse(assess(row, bad))

    def test_drop_a_role_or_fail_a_case(self):
        out = Payloads(lambda text: text)
        result = trial(0, "balanced", "adaptive", out)
        self.assertEqual(result["retry"], 1)
        self.assertEqual(result["duplicates"], 2)
        self.assertEqual(result["review"], 1)
        whole = [result]*COUNT
        score(whole, out.costs, "balanced.adaptive")
        with self.assertRaises(ValueError):
            score([dict(result, correct=False), *whole[1:]], out.costs, "balanced.adaptive")
        without_review = {k: v for k, v in out.costs.items() if "proof_reviewer" not in k}
        with self.assertRaises(ValueError):
            score(whole, without_review, "balanced.adaptive")

    def test_trial_budget_applies_without_tokenizer(self):
        validate_budget(AUDIT)
        costs = list(AUDIT["perTrial"].values())
        cap = max(map(max, costs)) - 1
        self.assertTrue(all(sum(row) <= cap * COUNT for row in costs))
        for limit in (5000, cap):
            with patch.dict(BUDGET, tokens=limit):
                for command in (verify, compare):
                    with self.assertRaisesRegex(ValueError, "exceeds token cap"):
                        command()

    def test_partial_or_inconsistent_trial_audit_fails(self):
        for change in (lambda a: a.pop(), lambda a: a.__setitem__(0, a[0]-1)):
            data = deepcopy(AUDIT)
            change(data["perTrial"]["solo.full"])
            with self.assertRaises(ValueError):
                validate_budget(data)
