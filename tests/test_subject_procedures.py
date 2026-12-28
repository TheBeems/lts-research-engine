from unittest import TestCase

from lts_research.config import ConfigError
from lts_research.procedures import packet, review, route_for


def sample(key, verifier="lean", **values):
    return dict(subject=key, target=key+"-01", route=route_for(key), verifier=verifier,
                revision="r1", path="Proof.lean" if verifier == "lean" else "data.json",
                released=True, stop=False, **values)


class Procedures(TestCase):
    def exercise(self, key, verifier="lean", **values):
        a = sample(key, verifier, **values)
        a["artifactSha256"] = "a" * 64
        plan = packet(key, a)
        receipt = dict(a, solver="A", reviewer="B", official=True, approved=True,
                       verdict="accepted", reference="check-1")
        self.assertFalse(review(plan, receipt)["publicationAuthorized"])
        for change in (dict(reviewer="A"), dict(reviewer="a"), dict(revision="r2"), dict(official=False),
                       dict(artifactSha256=None), dict(artifactSha256="b" * 64)):
            with self.assertRaises(ConfigError):
                review(plan, dict(receipt, **change))
        for change in (dict(released=False), dict(stop=True), dict(path="../x"), dict(verifier="unknown")):
            with self.assertRaises(ConfigError):
                packet(key, dict(a, **change))
        for flag in values:
            with self.assertRaises(ConfigError):
                packet(key, dict(a, **{flag: False}))

    def test_math(self):
        self.exercise("math")
        self.assertEqual(route_for("math"), "formalize")

    def test_physics(self):
        self.exercise("physics", "lean", modelChecked=True, unitsChecked=True)
        self.exercise("physics", "certificate", modelChecked=True, unitsChecked=True)

    def test_biology(self):
        self.exercise("biology", "certificate", safeModelOnly=True, priorCompared=True, notesChecked=True)
        self.exercise("biology", "lean", safeModelOnly=True, priorCompared=True, notesChecked=True)

    def test_cs(self):
        self.exercise("cs", "file", scopeChecked=True, formatChecked=True)
        self.exercise("cs", "lean", scopeChecked=True, formatChecked=True)

    def test_chemistry(self):
        self.exercise("chemistry", "lean", structureChecked=True, statementChecked=True)

    def test_neurology(self):
        self.exercise("neurology", "lean", modelOnly=True, exactAssignment=True)

    def test_team_and_drift(self):
        from lts_research.procedures import handoff, PROCEDURES
        from lts_research.skill_files import markdown
        from lts_research.subjects import SUBJECTS
        self.assertEqual(set(SUBJECTS), set(PROCEDURES))
        for key, spec in PROCEDURES.items():
            a = sample(key, spec.checks[0], **dict.fromkeys(spec.required, True))
            data = dict(assignment=a, capacity=2, registry={key: dict(status="limited", digest="abc")},
                        reviewedDigest="abc", transfer=True)
            team = handoff(data)["team"]
            self.assertNotEqual(team["slots"]["solver"], team["slots"]["reviewer"])
            for skill in team["skills"]:
                self.assertTrue(markdown(skill))
            for change in (dict(capacity=1), dict(reviewedDigest="old")):
                with self.assertRaises(ConfigError):
                    handoff(dict(data, **change))
