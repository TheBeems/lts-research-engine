from unittest import TestCase

from lts_research.methods import ROLES, select
from tools.skill_baseline import observe


def names(*tags, role="strategist", failed=()):
    return [p["name"] for p in select(list(tags), [role], failed=failed)[role]]


class MethodFit(TestCase):
    def test_panel_and_disambiguation(self):
        self.assertEqual(observe()["differences"], {})
        for tag in ("rank", "matrix-rank", "certificate"):
            self.assertFalse(any(select([tag], ROLES).values()))
        self.assertEqual(names("rank", "tensor-rank"), ["lts-arithmetic-tensor"])
        self.assertEqual(names("rank-drop"), ["lts-symmetry-analysis"])
        self.assertEqual(names("certificate", "certificate-review", role="lead"), ["lts-countercheck"])
        self.assertEqual(names("certificate-design"), ["lts-certificate-design"])
        self.assertFalse(names("certificate-design", "unbounded"))
        self.assertFalse(names("collatz-periodic", "syntax"))

    def test_method_predictions_are_distinct(self):
        from lts_research import methods, strategy_log, strategy_trials
        from lts_research.config import ConfigError
        for rule in methods.registry().values():
            self.assertLessEqual(set(methods.contributions(rule["outcomes"])), set(strategy_log.RESULTS))
        data = dict(methods=dict(lead=["lts-proof-progress"]), prediction="lemma")
        for outputs in (dict(lead={"lts-proof-progress": "lemma"}),
                        dict(lead={"lts-witness-preservation": "preservation"})):
            with self.assertRaises(ConfigError):
                strategy_log.selection(dict(data, methodPredictions=outputs), ["lead"], 0)
        data["methodPredictions"] = dict(lead={"lts-proof-progress": "next-test"})
        self.assertEqual(strategy_trials.output_accuracy([{}, dict(chosen=data)]),
                         dict(predicted=1, known=0, matches=0))

    def test_distinct_routes_respect_vetoes(self):
        primary, alternate = "lts-structural-obstruction", "lts-sylow-hall-analysis"
        self.assertEqual(names("odd-group-order"), [primary, alternate])
        self.assertEqual(names("odd-group-order", failed=[primary]), [alternate])
        self.assertEqual(names("odd-group-order", "arithmetic-only"), [primary])
        self.assertEqual(names("odd-group-order", role="proof_reviewer"), [alternate])
        self.assertEqual(names("odd-group-order", "sylow-kernel")[0], alternate)
        self.assertFalse(names("odd-group-order", role="ci_reader"))
