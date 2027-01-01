from unittest import TestCase

from lts_research.config import ConfigError
from lts_research.research.proof_graph import report


class Legacy(TestCase):
    def test_reserved_node_cannot_replace_theorem(self):
        legacy = dict(root=dict(statement="all cells"), nodes={"root": dict(claim="one cell")})
        with self.assertRaisesRegex(ConfigError, "Legacy node"):
            report(legacy)
