from lts_research.config import ConfigError
from lts_research.evaluation.proof_rubric import validate
from tests.test_proof_map import MapCase, ROOT, NODE

RATING = dict(method="lts-witness-preservation", actor="alice", reviewer="bob", applicable=True,
              recognized=True, selected=True, performed=True, correct=True, useful=True, mode="explicit",
              evidence="a"*64, reason="retains label", effect="closes gap")


class Ratings(MapCase):
    def test_anchored_stages_and_implicit_work(self):
        absent = dict(performed=False, correct=None, useful=None, mode="absent")
        for i, changes in enumerate([dict(**absent, recognized=False, selected=False),
                                     dict(**absent, selected=False), absent,
                                     dict(correct=False, useful=None), dict(useful=False), {}]):
            self.assertEqual(validate(RATING | changes)["score"], i)
        implicit = RATING | dict(recognized=None, selected=False, mode="implicit")
        self.assertEqual(validate(implicit)["score"], 5)
        for bad in (dict(reviewer="alice"), dict(applicable=False), dict(mode="absent"),
                    dict(performed=1), dict(correct=False), dict(method="unsupported")):
            with self.assertRaises(ConfigError):
                validate(RATING | bad)

    def test_denominators_and_stale_assessments(self):
        self.save("create", ROOT)
        self.save("node", NODE)
        scope = dict(id="edge", binding=self.get("graph")["bindings"]["edge"])
        self.assertIn("reference-gln", self.get("rubric")["methods"])
        for i, applicable in enumerate((None, False, True)):
            assessment = dict(RATING, applicable=applicable, mode="unknown", actor="a"+str(i),
                              recognized=None, selected=None, performed=None, correct=None, useful=None)
            self.save("rate", dict(**scope, assessment=assessment))
        with self.assertRaises(ConfigError):
            self.save("rate", dict(**scope, assessment=assessment))
        total = self.get("ratings")["total"]
        self.assertEqual((total["unknown"], total["inapplicable"], total["unscored"]), (1, 1, 1))
        self.assertEqual(total["scores"], {})
        self.save("node", NODE | dict(assumptions="new"))
        self.assertEqual(self.get("ratings")["stale"], 3)
