"""The historical routing mistakes are observations, not required outputs."""
import json
from unittest import TestCase

from lts_research.skills import methods, skill_files
from tools import skill_baseline as baseline
from tools.check_witness import CASES, score


class Evaluation(TestCase):
    def test_selection_panel_and_abstention(self):
        cases = json.loads(baseline.CASES.read_bytes())
        report = baseline.observe()
        self.assertEqual(len(cases), 19)
        self.assertEqual(report["first"].keys(), cases.keys())
        self.assertEqual(report["first"]["unknown"], [None] * len(baseline.ROLES))
        for gap, (role, expected, reason) in cases.items():
            with self.subTest(gap=gap):
                self.assertTrue(reason.strip())
                if expected:
                    self.assertIn(role, methods.registry()[expected]["roles"])
                actual = report["first"][gap][baseline.ROLES.index(role)]
                self.assertEqual(gap in report["differences"], actual != expected)

    def test_development_prompts_and_keys_stay_out_of_install(self):
        files = skill_files.installed()
        self.assertFalse(any(p.endswith((".json", ".py")) for p in files))
        for name in ("witness", "differential", "structural"):
            cases = json.loads(CASES.with_name(name + "_cases.json").read_bytes())
            options = {} if name == "witness" else {name: True}
            self.assertEqual(score(dict.fromkeys(cases), **options)["total"], len(cases))
            for prompt in cases.values():
                self.assertFalse(any(prompt.encode() in data for data in files.values()), prompt)
