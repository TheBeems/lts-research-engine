from unittest import TestCase
from unittest.mock import patch

from lts_research.skills import cfsg_sources, theorem_cards as cards, wst_sources
from lts_research.config import ConfigError


class CardViews(TestCase):
    def test_sources_remain_distinct_and_local(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError):
            row = next(r for r in cfsg_sources.search("case", ["complete-mapping"])["entries"]
                       if r["id"] == "hall-paige")
            results = [cards.cfsg(row, ref) for ref in row["sources"]]
            self.assertEqual({r["evidenceStatus"] for r in results}, {"conditional", "unconditional"})
            lab = wst_sources.search("CollatzConjecture.collatz_conjecture", query="external refuted")
            result = cards.collatz(lab["entries"][0], lab["revision"])
            self.assertEqual(result["evidenceStatus"], lab["entries"][0]["status"])
            paper = cards.paper("preprints/example/paper.pdf", "a"*40)
            self.assertIsNone(paper["signature"])
            for r in [*results, result, paper]:
                self.assertFalse(r["verified"] or r["compatibility"]["importApproved"])
                self.assertTrue(r["reviewRequired"])

    def test_every_header_and_pin(self):
        data = cfsg_sources.catalogue()
        count = 0
        for row in data["entries"]:
            for raw in row["sources"]:
                repo = data["repositories"][raw["repo"]]
                ref = dict(raw, repository=repo["name"], revision=repo["revision"], lean=repo["lean"])
                view = cards.cfsg(dict(row, sources=[ref]), ref)
                self.assertTrue(all(view[k] for k in cards.DETAILS))
                self.assertIn(ref["symbol"].split(".")[-1], view["signature"])
                if ".Corpus.Schreier." in ref["symbol"]:
                    self.assertIn("Class field", view["hypotheses"])
                if ref["symbol"].endswith("herzog_orders"):
                    self.assertNotIn("isomorphic", view["conclusion"])
                count += 1
                ref["blob"] = "0"*40
                with self.assertRaises(ConfigError):
                    cards.cfsg(dict(row, sources=[ref]), ref)
        self.assertEqual(count, 32)

    def test_bad_source_identity(self):
        for path in ("../a", "a//b", "/etc", "c:/x", "https://example.org"):
            with self.assertRaises(ConfigError):
                cards.card("openai/math", "a"*40, path, status="manuscript")
        with self.assertRaises(ConfigError):
            cards.paper("preprints/example/paper.pdf", "main")
        with self.assertRaises(ConfigError):
            cards.card("openai/math", "a"*40, "paper.pdf", status="unconditional")
