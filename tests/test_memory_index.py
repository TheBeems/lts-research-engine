from unittest import TestCase
from lts_research import shared


class Memory(TestCase):
    def test_migrate(self):
        from lts_research.round_index import migrate, HEADER, update
        row = "| [a](rounds/a/) | unknown |"
        pages = migrate(HEADER+"\n"+row)
        patch = update(pages["README.md"], [("a", row)], pages.get)
        self.assertEqual(pages | patch, pages)

    def test_pages(self):
        from lts_research.vault_catalog import paginate, LIMIT
        pages = paginate("INDEX.md", ["# Test"]+["- [ä](a)"*50]*2000)
        self.assertTrue(all(len(v) <= LIMIT for v in pages.values()))
        self.assertEqual(sum(v.count(b"](a)") for v in pages.values()), 100000)

    def test_scope(self):
        path = "extra/alpha/R1/H2"
        self.assertFalse(shared.within("extra/beta/R1/H2", path))
        self.assertTrue(shared.within("proofs/alpha.R1.H2.lean", path))
        self.assertFalse(shared.within(path+"/R2", path))
        self.assertTrue(shared.within(path+"/R2", path, "branch"))
