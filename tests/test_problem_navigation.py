
"""Offline lossless navigation example. No network access."""
from contextlib import closing
from tests.test_shared import Source, CFG, ROW
from lts_research.memory import shared, vault_catalog, problems
from pathlib import Path
import tempfile
import unittest


class Navigation(unittest.TestCase):
    def test_backfill_lossless_and_exact_status(self):
        """LTS risk: opening a historical short ID must not overwrite a sibling's evidence."""
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            (root/"vault").mkdir()
            src = Source()
            for k in ("01","02"):
                files = problems.files(dict(ROW,id=k,target="example.R1.H"+k))
                for p, data in files.items():
                    src.add("main",p,data)
            shared.sync(root,CFG,src)
            tree = src.tree(src.head("main"))
            with closing(shared.cache(root,CFG)) as db:
                from lts_research.memory import assessments
                batch = assessments.drafts(db, "example", tree, batch=1)
                self.assertEqual(batch["inspected"], 1)
                self.assertIsNone(assessments.drafts(db, "example", tree, after=batch["resume"])["resume"])
                pages = vault_catalog.render(root,db,tree)
                self.assertEqual(pages, vault_catalog.render(root,db,tree))
            overview = pages["problems/unclassified/example/README.md"]
            self.assertIn(b"1 dossiers with attempts", pages["indexes/coverage.md"])
            self.assertIn(b"undated-01.md",overview)
            self.assertIn(b"undated-02.md",overview)
            self.assertFalse(pages.keys() & tree.keys())

    def test_review_is_not_an_official_decision(self):
        """LTS risk: a written review may not promote a different candidate."""
        from lts_research.memory import assessments
        claim = dict(target="p", review="written", scope="helper")
        event = dict(path="p", sha256="a"*64, observed=dict(verdict="accepted"))
        card = dict(kind="attempt", latest=event, sameBytes=True, candidateSha256="b"*64)
        self.assertEqual(assessments.status(card, claim)["official"], "unknown")
        card.update(candidateSha256="a"*64)
        self.assertEqual(assessments.status(card, claim)["official"], "accepted")
        event.update(path="p.R2")
        self.assertEqual(assessments.status(card, claim)["official"], "unknown")
