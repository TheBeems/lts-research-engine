from unittest import TestCase

from lts_research.skills.procedures import PROCEDURES
from lts_research.skills.subject_cycle import decide
from lts_research.skills.subject_planner import FACTORS, allocate
from lts_research.memory.subject_vault import SOURCES


class Cycle(TestCase):
    def test_each_supported_route(self):
        for key, spec in PROCEDURES.items():
            for route in spec.routes:
                data = dict(subject=key, route=route, registry={key: dict(status="limited", digest="abc")},
                            offers={key: dict(reviewedDigest="abc", eligible=True, available=True,
                                              authorizedTarget="case1")},
                            pending=False, workers=3, unitSeconds=40,
                            remaining=dict(agents=3, wallSeconds=120, agentSeconds=180))
                decision = decide(data, [], [], evolve=False)["decision"]
                self.assertFalse(decision["claimAuthorized"])
                data["decisionId"] = decision["decisionId"]
                data["assignment"] = dict(subject=key, route=route, target="case1", verifier=spec.checks[0],
                                          path="Proof.lean", revision="rev", stop=False, released=True,
                                          **dict.fromkeys(spec.required, True))
                sources = {k: dict(subject=key, target="case1", reference=k, results=[], complete=True)
                           for k in SOURCES}
                data["screen"] = dict(subject=key, target="case1", sources=sources, result="new")
                result = decide(data, [], [], evolve=False)
                self.assertEqual(result["stage"], "independent-review")
                self.assertFalse(result["packet"]["publicationAuthorized"])
                sources["merged"]["results"] = ["new"]
                self.assertEqual(decide(data, [], [], evolve=False)["stage"], "hold")
                for override in (dict(pending=True), dict(decisionId="wrong"), dict(experiment={})):
                    with self.assertRaises(ValueError):
                        decide(dict(data, **override), [], [], evolve=False)

    def test_opportunity_cap_and_no_score_fallback(self):
        for scores in (True, False):
            options = {k: dict(scores=dict.fromkeys(FACTORS, v)) if scores else {}
                       for k, v in (("math", 80), ("physics", 70))}
            history = []
            for _ in range(200):
                key, bucket = allocate(options, history, 1, {"physics": 5})
                history.append(dict(subject=key, bucket=bucket, agentSeconds=1))
                opportunities = [r for r in history if r["bucket"] == "opportunity"]
                self.assertLessEqual(20 * sum(r["subject"] == "physics" for r in opportunities),
                                     len(opportunities))
            self.assertEqual(sum(r["bucket"] == "exploration" for r in history), 20)
            self.assertEqual(sum(r["bucket"] == "opportunity" and r["subject"] == "physics"
                                 for r in history), 3 if scores else 0)
