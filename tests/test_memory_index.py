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

    def test_scope(self):
        path = "extra/alpha/R1/H2"
        self.assertFalse(shared.within("extra/beta/R1/H2", path))
        self.assertTrue(shared.within("proofs/alpha.R1.H2.lean", path))
        self.assertFalse(shared.within(path+"/R2", path))
        self.assertTrue(shared.within(path+"/R2", path, "branch"))
