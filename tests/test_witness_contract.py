"""Synthetic private contract; validate shape, not the claimed mathematics."""
from copy import deepcopy
from unittest import TestCase

from lts_research.skills import methods
from lts_research.research import witness_contract
from lts_research.config import ConfigError


EXAMPLE = {
    "version": 1,
    "witnessSpace": {"type": "positive odd integer", "domain": "n > 0, n odd"},
    "observations": [{"name": "residue", "definition": "n modulo 8", "range": "finite",
                      "rangeEvidence": "four odd residues"}],
    "transformations": [{"name": "step", "kind": "reduction", "rule": "accelerated odd step",
                         "guard": "positive and odd", "loss": "next exponent not determined"}],
    "proofObligations": [{"claim": "modulo 8 preserves successors", "status": "refuted",
                          "evidence": "13 and 29 reach 5 and 11"}],
    "scope": "No claim about termination.", "sourceSha256": "a" * 64,
}


EXTENDED = dict(EXAMPLE, version=2, consumer="track the next odd state", sideInformation="none",
                equivalence="same residue", horizon="unbounded", bridgeClaim="all steps",
                transformations=[dict(EXAMPLE["transformations"][0], direction="forward",
                                      dependsOn="input", interface="odd state to odd state")],
                proofObligations=[*EXAMPLE["proofObligations"],
                                  dict(claim="all steps", status="open", evidence="no induction")])


class WitnessContract(TestCase):
    def test_composition(self):
        stage = EXTENDED["transformations"][0]
        next_step = dict(stage, name="again", dependsOn="step")
        complete = dict(EXTENDED, transformations=[stage, next_step])
        self.assertEqual(witness_contract.validate(complete), complete)
        for status in ("conditional", "imported", "bounded-verified"):
            obligation = dict(EXAMPLE["proofObligations"][0], status=status)
            bounded = dict(EXTENDED, horizon="single", proofObligations=[obligation])
            bounded.pop("bridgeClaim")
            witness_contract.validate(bounded)
            with self.assertRaises(ConfigError):
                witness_contract.validate(dict(EXAMPLE, proofObligations=[obligation], version=2))
        for change in (dict(consumer="Bearer private"), dict(transformations=[next_step]),
                       dict(transformations=[dict(stage, direction="both")]),
                       dict(transformations=[dict(stage, kind="equivalence")]),
                       dict(bridgeClaim="missing"), dict(version=1),
                       dict(proofObligations=[dict(obligation, claim="all steps")])):
            with self.assertRaises(ConfigError):
                witness_contract.validate(dict(complete, **change))
    def test_optional_record_is_bounded_and_safe(self):
        self.assertEqual(witness_contract.validate(deepcopy(EXAMPLE)), EXAMPLE)
        for change in (
            {"scope": "contact person@example.invalid"},
            {"scope": "Bearer private"},
            {"sourceSha256": "unknown"},
            {"observations": [dict(EXAMPLE["observations"][0], range="exact")]},
            {"transformations": [dict(EXAMPLE["transformations"][0], guard="")]},
            {"proofObligations": [dict(EXAMPLE["proofObligations"][0], status="merged")]},
            {"version": True},
        ):
            with self.assertRaises(ConfigError):
                witness_contract.validate(dict(EXAMPLE, **change))

    def test_methods_are_advice_for_the_specific_gap(self):
        cases = [("transition-stability", "strategist", "lts-witness-preservation"),
                 ("projection-loss", "lead", "lts-witness-preservation"),
                 ("interval-certificate", "lead", "lts-certificate-design"),
                 ("symbolic-decomposition", "reducer", "lts-symmetry-analysis")]
        for gap, role, expected in cases:
            picks = methods.select([gap], [role])[role]
            self.assertEqual([p["name"] for p in picks], [expected])
        self.assertNotIn("lts-witness-preservation",
                         [p["name"] for p in methods.select(["transition-stability", "syntax"], ["lead"])["lead"]])
