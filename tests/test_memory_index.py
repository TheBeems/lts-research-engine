from unittest import TestCase
from lts_research import shared


class Memory(TestCase):
    def test_scope(self):
        path = "extra/alpha/R1/H2"
        self.assertFalse(shared.within("extra/beta/R1/H2", path))
        self.assertTrue(shared.within("proofs/alpha.R1.H2.lean", path))
        self.assertFalse(shared.within(path+"/R2", path))
        self.assertTrue(shared.within(path+"/R2", path, "branch"))
