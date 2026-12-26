"""Synthetic inputs only. No live assignments or model calls."""
from copy import deepcopy
from unittest import TestCase

from lts_research import methods
from lts_research.config import ConfigError


class Registry(TestCase):
    def test_filtered_catalogue_and_protected_checks(self):
        rows = methods.catalogue("reducer", True)
        self.assertIn("lts-symmetry-analysis", {r["name"] for r in rows})
        self.assertTrue(all("reducer" in r["metadata"]["roles"] for r in rows))
        self.assertFalse(any("metadata" in r for r in methods.catalogue()))
        for field, value in (("category", "review"), ("roles", ["unknown"]),
                             ("complements", ["lts-none"]), ("avoid", ["symmetry"])):
            bad = deepcopy(methods.registry())
            bad["lts-symmetry-analysis"][field] = value
            with self.assertRaises(ConfigError):
                methods.validate(bad)
