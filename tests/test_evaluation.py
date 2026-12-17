from unittest import TestCase

from lts_research.evaluation import trial
from lts_research.evaluation_bench import score
from lts_research.soak import exercise
from lts_research.holdout import COUNT, assess, question, snapshot, solve
from lts_research.targets import Graph
from lts_research.trials import Payloads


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
