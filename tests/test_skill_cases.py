"""Executable checks for the small mathematical examples in the installed guides."""
from itertools import product
from math import prod
from unittest import TestCase

from lts_research import skill_files


class Cases(TestCase):
    def test_boundary(self):
        data = skill_files.installed()
        for name in ("differential-reconstruction", "earlier-together-inside", "symmetry-analysis", "structural-obstruction", "arithmetic-tensor", "certificate-design"):
            root = f".agents/skills/lts-{name}/"
            self.assertIn(b"references/boundary.md", data[root + "SKILL.md"])
            self.assertTrue(data[root + "references/boundary.md"])
        from fractions import Fraction
        self.assertEqual(len({tuple(sorted(p)) for p in product(range(2), repeat=2)}), 3)
        for t in range(-3, 4):
            self.assertEqual(t*t, (-t)**2)
        self.assertEqual((-2) % 2, 0)
        feasible = [(x, y) for x, y in product(range(5), repeat=2) if x+y <= 4 and x <= 2]
        self.assertEqual(max(3*x+2*y for x, y in feasible), 10)
        self.assertLess(Fraction(1999, 1000)*4 + 2, 10)
        self.assertEqual(max(t + 1 - t for t in range(2)), 1)
        path = [{1, 2}, {2, 3}, {3, 4}]
        self.assertTrue(path[0].isdisjoint(path[2]))
        self.assertFalse(any(path[1].isdisjoint(e) for e in path))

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
