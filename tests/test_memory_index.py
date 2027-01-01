from unittest import TestCase
from lts_research.memory import shared


class Memory(TestCase):
    def test_lemma_mentions(self):
        from lts_research.memory.knowledge import extract
        _, links = extract(dict(source="a", target="x", kind="attempt",
                                lemmas=["Nat.find_min", "Nat.find_min'", "R1.H1", "Lean4.33.1",
                                        "OMA.solution"]), {})
        self.assertEqual([name for kind, name, _ in links if kind == "mentions_lemma"],
                         ["Nat.find_min", "Nat.find_min'"])

    def test_symbols(self):
        from lts_research.memory.dossier import normal
        self.assertEqual(normal("∑ ℕ ≤"), "mathsum mathnat mathle")

    def test_lines(self):
        import sqlite3
        from contextlib import closing
        from lts_research.memory import knowledge
        from lts_research.research import lines
        with closing(sqlite3.connect(":memory:")) as db:
            knowledge.schema(db)
            for i in range(100):
                knowledge.write(db, dict(source=str(i), target="x", kind="attempt", assumptions="n>1",
                                gap="base", method="A" if i < 50 else "B"), {})
            self.assertEqual([g["count"] for g in lines.group(db, "x")], [50, 50])

    def test_facts(self):
        import sqlite3
        from contextlib import closing
        from lts_research.memory import knowledge
        with closing(sqlite3.connect(":memory:")) as db:
            knowledge.schema(db)
            card = dict(source="a", target="x", kind="attempt", lemmas="Nat.add_comm")
            self.assertTrue(knowledge.write(db, card, {"a": "1"}))
            self.assertFalse(knowledge.write(db, card, {"a": "1"}))
            self.assertTrue(knowledge.write(db, card, {"a": "2"}))
            self.assertEqual(db.execute("SELECT count(*) FROM facts").fetchone(), (1,))

    def test_migrate(self):
        from lts_research.memory.round_index import migrate, HEADER, update
        row = "| [a](rounds/a/) | unknown |"
        early = "| [Dot b](rounds/b/) | unknown |"
        pages = migrate(early+"\n"+HEADER+"\n"+row)
        self.assertNotIn(early, pages["README.md"])
        self.assertEqual(sum(doc.count(early) for doc in pages.values()), 1)
        patch = update(pages["README.md"], [("a", row)], pages.get)
        self.assertEqual(pages | patch, pages)

    def test_missing_record(self):
        from lts_research.memory.round_index import complete, HEADER, page
        from tests.test_shared import Source
        from lts_research.ledger import canonical
        source = Source()
        source.add("research-vault", "rounds/c/record.json", canonical(dict(id="c", target="test")))
        pages = complete(HEADER+"\n| [a](rounds/a/) | unknown |", source,
                         source.tree(source.head("research-vault")))
        self.assertIn("rounds/c/record.json", pages[page("c")])
        self.assertNotIn("rounds/c/report.md", pages[page("c")])
        from lts_research.memory.round_index import VERSION, LEGACY_SECTION
        directory = LEGACY_SECTION+"\n## Rounds\n"+VERSION+"\n"+LEGACY_SECTION+"\n"
        from lts_research.memory.round_index import update
        self.assertEqual(update(directory, [], lambda _: None), {})
        tree = source.tree(source.head("research-vault"))
        fixed = complete(directory, source, tree)
        index = fixed["README.md"]
        self.assertIn(page("c"), index.split(LEGACY_SECTION)[-1])
        source.add("research-vault", page("c"), fixed[page("c")].encode())
        self.assertEqual(complete(index, source, source.tree(source.head("research-vault"))), {})

    def test_pages(self):
        from lts_research.memory.vault_catalog import paginate, LIMIT
        pages = paginate("INDEX.md", ["# Test"]+["- [ä](a)"*50]*2000)
        self.assertTrue(all(len(v) <= LIMIT for v in pages.values()))
        self.assertEqual(sum(v.count(b"](a)") for v in pages.values()), 100000)

    def test_scope(self):
        path = "extra/alpha/R1/H2"
        self.assertFalse(shared.within("extra/beta/R1/H2", path))
        self.assertTrue(shared.within("proofs/alpha.R1.H2.lean", path))
        self.assertFalse(shared.within(path+"/R2", path))
        self.assertTrue(shared.within(path+"/R2", path, "branch"))
