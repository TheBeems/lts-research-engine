"""Executable checks for the small mathematical examples in the installed guides."""
from itertools import product
from math import prod
from unittest import TestCase

from lts_research import skill_files


class Cases(TestCase):
    def test_generalization(self):
        data = skill_files.installed()
        path = ".agents/skills/lts-mathematical-research/references/generalization.md"
        self.assertTrue(data[path])
        for name in ("mathematical-research", "proof-architecture", "proof-progress", "lemma-transfer", "pattern-to-proof"):
            self.assertIn(b"references/generalization.md", data[f".agents/skills/lts-{name}/SKILL.md"])
        for n, a in product(range(10), repeat=2):
            self.assertEqual(a + sum(2*i+1 for i in range(n)), a + n*n)
        samples = range(6)
        perturb = lambda t: prod(t-x for x in samples)
        self.assertTrue(all(perturb(i) == 0 for i in samples))
        self.assertNotEqual(perturb(6), 0)
