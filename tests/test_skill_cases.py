"""Executable checks for the small mathematical examples in the installed guides."""
from itertools import product
from math import prod
from unittest import TestCase

from lts_research.skills import skill_files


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

    def test_handoffs(self):
        from itertools import permutations
        data = skill_files.installed()
        root = ".agents/skills/lts-"
        for name in ("normal-series", "sylow-hall-analysis", "coset-witness-lifting", "countercheck", "dead-end-handoff", "skill-selection"):
            self.assertIn(b"references/handoffs.md", data[root + name + "/SKILL.md"])
        self.assertTrue(data[root + "skill-selection/references/handoffs.md"])
        lifts = [p for p in permutations(range(4)) if p[0] == 2 and
                 all(i % 2 == x % 2 for i, x in enumerate(p))]
        self.assertIn((2, 1, 0, 3), lifts)
        self.assertFalse(any(p[2] == 2 for p in lifts))
        swap, other = [1, 0, 2], [0, 2, 1]
        self.assertNotEqual(swap[other[0]], other[swap[0]])

    def test_model_check(self):
        data = skill_files.installed()
        for name in ("certified-computation", "physics", "biology", "interdisciplinary-review"):
            root = f".agents/skills/lts-{name}/"
            self.assertIn(b"references/model-check.md", data[root + "SKILL.md"])
            self.assertTrue(data[root + "references/model-check.md"])
        self.assertLess(1414**2, 2*1000**2)
        self.assertGreater(1415**2, 2*1000**2)
        self.assertGreater(14143**2, 2*10000**2)
        from fractions import Fraction
        for a, x in product([0, Fraction(1, 2), 1], repeat=2):
            self.assertTrue(0 <= a*x <= 1)
        self.assertEqual((1-2)**2, 1)
        self.assertLess(1-Fraction(3, 2), 0)
        self.assertLess(abs(1-Fraction(3, 2)), 1)
        self.assertNotEqual(2, -2)
        self.assertEqual(2**2, (-2)**2)

    def test_target_check(self):
        data = skill_files.installed()
        for name in ("computer-science", "file-witness", "chemistry", "neurology"):
            root = f".agents/skills/lts-{name}/"
            self.assertIn(b"references/target-check.md", data[root + "SKILL.md"])
            self.assertTrue(data[root + "references/target-check.md"])
        def order(values):
            return (all(type(x) is int for x in values) and sorted(values) == [0, 1, 2]
                    and all(values.index(i) < values.index(2) for i in (0, 1)))
        self.assertTrue(order([1, 0, 2]))
        for bad in ([1, 1, 2], [2, 1, 3], [1, 0, 2, 2], [True, 0, 2], [0, 2, 1]):
            self.assertFalse(order(bad))
        self.assertFalse(0 < 1 < 1 and 1 < 1 < 2)
        self.assertTrue(0 <= 1 <= 1 and 1 <= 1 <= 2)
        edges = [(0, 1), (0, 1), (1, 2)]
        reverse = [(2-y, 2-x) for x, y in edges]
        self.assertEqual(set(edges), set(reverse))
        self.assertNotEqual(sorted(edges), sorted(reverse))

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
