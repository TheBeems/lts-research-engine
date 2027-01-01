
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

    def test_assessment_invalidated_by_new_evidence(self):
        """LTS risk: a new note can invalidate a previously complete reading."""
        from lts_research.memory import assessments
        from lts_research.research import synthesis
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            (root/"vault").mkdir()
            src = Source()

            def advance(n, updates):
                tree = src.tree(src.head("main")).copy()
                src.heads["main"] = str(n)*40
                src.trees[src.head("main")] = tree
                for path, data in updates.items():
                    src.add("main",path,data)
                shared.sync(root,CFG,src)
                return tree

            tree = advance(2, problems.files(dict(ROW,id="a",target="alpha")))
            with closing(shared.cache(root,CFG)) as db:
                claims = assessments.drafts(db,"alpha",tree)["drafts"]
                update = assessments.prepare(db,tree,"alpha",claims)
            advance(3, update)
            with closing(shared.cache(root,CFG)) as db:
                reading = synthesis.describe(db,"alpha",[])
                self.assertEqual(reading["state"], "current")
                from lts_research.research import context
                brief = context.describe(root,db,"alpha",summary=True)
                self.assertEqual(brief["synthesis"], synthesis.page(reading))
                self.assertIn("partial", "\n".join(vault_catalog.current_reading("README.md",reading)))
                self.assertFalse(synthesis.describe(db,"alpha.R1",[])["claims"])
            advance(4, problems.files(dict(ROW,id="b",target="alpha")))
            with closing(shared.cache(root,CFG)) as db:
                self.assertEqual(synthesis.describe(db,"alpha",[])["state"], "pending")

    def test_retirement_has_direction_and_requires_live_review(self):
        """LTS risk: a proposed refutation or one on prior bytes must not close another target."""
        from lts_research.memory.reviews import disputes
        event = dict(kind="refutes", pair=["new","old"], pins=["a","b"], reason="Narrower domain")
        for state in ("proposed", "stale", "confirmed"):
            item, = disputes([dict(event, state=state)], {"old"})
            self.assertEqual((item["affected"],item["retires"]), ("old",state=="confirmed"))
        self.assertEqual(disputes([dict(event,state="confirmed")], {"sibling"}), [])

    def test_reported_details_are_unverified(self):
        """LTS risk: a quoted proof status or a keyword in an identifier may change a reading."""
        from lts_research.memory import assessments
        from lts_research.research import research_notes as notes
        summary = notes.synopsis("Finding: conditional\nAssumptions: finite\nProof status: local only", "count")
        self.assertEqual(summary["assumptions"], "finite")
        self.assertEqual(summary["proofStatus"], "local only")
        report = notes.build(dict(target="sample"), dict(lead="Partial"), summary, "unverified", "count")
        self.assertEqual(report["stage"], "unverified")
        family = "mask-covering-relation"
        row = dict(target=family, refs=[dict(path=family+"/notes")])
        self.assertFalse(assessments.sensitive_claim(row, family))
        self.assertTrue(assessments.sensitive_claim(dict(row, claim="sk-"+"x"*20), family))
        self.assertTrue(assessments.sensitive_claim(row, "sk-"+"x"*20))

    def test_review_is_not_an_official_decision(self):
        """LTS risk: a written review may not promote a different candidate."""
        from lts_research.memory import assessments
        claim = dict(target="p", review="written", scope="helper")
        event = dict(path="p", sha256="a"*64, tracker="accepted", observed=dict(verdict="accepted"))
        card = dict(kind="attempt", latest=event, sameBytes=True, candidateSha256="b"*64)
        self.assertEqual(assessments.status(card, claim)["official"], "unknown")
        self.assertEqual(assessments.status(card, claim)["separateFile"]["sha256"], "a"*64)
        separate = assessments.status(card, claim)
        self.assertIsNone(separate["tracker"])
        self.assertEqual(separate["separateFile"]["tracker"], "accepted")
        self.assertIn("tracker accepted", vault_catalog.outcome(dict(github="merged", **separate["separateFile"])))
        card.update(candidateSha256="a"*64)
        self.assertEqual(assessments.status(card, claim)["tracker"], "accepted")
        self.assertIsNone(assessments.status(card, claim)["separateFile"])
        self.assertEqual(assessments.status(card, claim)["official"], "accepted")
        event.update(path="p.R2")
        event.pop("tracker")
        self.assertNotIn("tracker", assessments.status(card, claim)["separateFile"])
        self.assertEqual(assessments.status(card, claim)["official"], "unknown")
