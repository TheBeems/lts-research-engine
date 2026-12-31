from lts_research.config import ConfigError, fingerprint
from tests.test_proof_map import MapCase, ROOT


class Pilot(MapCase):
    def setUp(self):
        super().setUp()
        self.save("create", ROOT)
        info = self.get("brief")
        responses = []
        for i, role in enumerate(info["roles"]):
            common = dict(digest=info["digest"], role=role, actor="r"+str(i))
            response = dict(**common, gap="root", approach="try", impact="all", test="one",
                            obstruction="two", nonce=str(i)*64)
            responses.append(response)
            self.save("seal", dict(**common, commitment=fingerprint(response)))
        for response in responses:
            self.save("reveal", response)
        self.plan = dict(digest=info["digest"], lead="lead", reviewer="fresh", gap="root", why="all",
                         workers=[dict(actor=k, method=k, deliverable="lemma", limit=4) for k in ("a", "b")],
                         capacity=4, now=1, deadline=10, budget=12, reserve=2, stop=False)
        self.draft = dict(actor="lead", now=2, spent=4, stop=False, inputs={"a": "a"*64, "b": "b"*64},
                          structure="grid", witnesses="common", compatibility="same", argument="join", gaps=[])

    def stage(self):
        return self.get("pilot")["pilot"]["stage"]

    def test_two_syntheses_and_attack_on_final(self):
        for bad in (dict(capacity=3), dict(reviewer="r1"), dict(budget=10), dict(stop=True)):
            with self.assertRaises(ConfigError):
                self.save("plan", self.plan | bad)
        self.save("plan", self.plan)
        first = self.draft | dict(gaps=["interior"])
        self.save("synthesize", first)
        with self.assertRaises(ConfigError):
            self.save("synthesize", self.draft)
        self.draft.update(previous=fingerprint(first))
        attack = dict(now=4, spent=8, stop=False, actor="fresh", evidence="a"*64,
                      draft=fingerprint(self.draft), attack="inspect missing case", verdict="survived")
        with self.assertRaises(ConfigError):
            self.save("challenge", attack)
        self.save("synthesize", self.draft)
        for bad in (dict(actor="a"), dict(draft="b"*64)):
            with self.assertRaises(ConfigError):
                self.save("challenge", attack | bad)
        self.save("challenge", attack)
        self.assertEqual(self.stage(), "formalization-candidate")
        self.assertFalse(self.get("dashboard")["rootReviewed"])
        self.assertFalse(self.get("pilot")["launched"])

    def test_limits_and_stop(self):
        self.save("plan", self.plan)
        for bad in (dict(stop=True), dict(now=10), dict(spent=12), dict(spent=11)):
            from lts_research.evaluation.proof_pilot import advance
            snap = self.get()["state"]
            advance(snap, "synthesize", self.draft | bad)
            self.assertEqual(snap["pilot"]["stage"], "halted")
        self.save("halt", dict(reason="STOP"))
        with self.assertRaises(ConfigError):
            self.save("synthesize", self.draft)
