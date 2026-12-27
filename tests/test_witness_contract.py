"""Synthetic private contract; validate shape, not the claimed mathematics."""
from copy import deepcopy
from unittest import TestCase

from lts_research import methods, witness_contract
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


class WitnessContract(TestCase):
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
