"""Synthetic archive migration, interrupted work and recall tests."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from time import time

from lts_research.memory import archive_cli, shared
from tools.studies import investigation as exploration
from lts_research.research import research_notes as notes
from lts_research.memory.archive_remote import HISTORY
from lts_research.config import ConfigError, parse
from lts_research.ledger import canonical, digest
from tests.test_archive_merge import AUTO, Vault
from tests.test_shared import P, ROW, Source

CFG = dict(AUTO, researchNotes=True)
TEXT = ("Approach: reduction to parity\nFinding: Residue one survives\nGap: Missing even case\n"
        "Next test: Substitute zero\nLemmas: Nat.even_mul, Nat.zero_mul")


class ResearchNotes(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        for name in (".lts", "vault", "reports"):
            (self.root/name).mkdir()
        self.policy = self.root/".lts/shared.json"
        self.policy.write_bytes(canonical(CFG))
        self.sid = "a"*32
        self.path = self.root/"reports"/(self.sid+"-exploration.json")
        self.state = dict(id=self.sid, target="alpha.one", revision="1"*40, start=1, end=8,
                          strategy="quick-wins", mode="focused", lesson="incomplete")
        self.exp = dict(selection=dict(key="alpha.one"), finding=TEXT, specialists=dict(reducer="Test n=0"),
                        evidence=dict(secret="local metadata"), choices=["private unrelated candidate"])
        self.path.write_bytes(canonical(self.exp))

    def queue(self, cfg=CFG):
        with closing(sqlite3.connect(self.root/"vault/sessions.sqlite")) as db, db:
            key = archive_cli.queue(db, cfg, self.state, ROW, 100, root=self.root)
            return parse(db.execute("SELECT record FROM archive_queue WHERE id=?", (key,)).fetchone()[0])

    def test_verified_merge_with_report_and_recall(self):
        row = self.queue()
        src = Vault()
        receipt = archive_cli.pending(self.root, CFG, src, row["id"], merge=True)
        self.assertTrue(receipt["verified"])
        files = shared.round_files(row)
        self.assertEqual(len(files), 4)
        self.assertNotIn(b"local metadata", b"".join(files.values()))
        self.assertNotIn(b"private unrelated", b"".join(files.values()))
        hit, = notes.recall(self.root, P, "alpha.one")
        self.assertEqual(hit["gap"], "Missing even case")
        self.assertEqual(hit["next"], "Substitute zero")
        self.assertNotIn("work", hit)
        full, = notes.recall(self.root, P, "alpha.one", full=True)
        self.assertEqual(full["work"]["reducer"], "Test n=0")
        self.assertEqual(notes.recall(self.root, P, "alpha.two")[0]["match"], "related")
        self.assertFalse(notes.recall(self.root, P, "unrelated"))
        self.assertFalse(notes.recall(self.root, dict(P, storage="none"), "alpha.one"))
        summary = exploration.summary(dict(skill=None, finding=TEXT), "incomplete")
        self.assertEqual(summary["lemmas"], ["Nat.even_mul", "Nat.zero_mul"])
        self.assertEqual(summary["failure"], "Missing even case")

    def test_binding_required_before_queue_and_flush(self):
        self.assertNotIn("research", self.queue(AUTO))
        with closing(sqlite3.connect(self.root/"vault/sessions.sqlite")) as db, db:
            db.execute("DELETE FROM archive_queue")
        row = self.queue()
        self.policy.write_bytes(canonical(AUTO))
        with self.assertRaises(ConfigError):
            archive_cli.pending(self.root, AUTO, Vault(), row["id"])

    def test_bad_inputs_keep_base_checkpoint(self):
        for change in [dict(selection=dict(key="beta")), dict(finding="Bearer private"),
                       dict(finding="C:\\local\\x"), dict(finding="x"*notes.LIMIT),
                       dict(specialists=dict(unknown="ignore")), dict(finding="person@example.invalid")]:
            self.path.write_bytes(canonical(self.exp | change))
            self.state["id"] = self.sid
            row = self.queue()
            self.assertTrue(row["researchOmitted"])
            self.assertNotIn("research", row)
            self.assertEqual(len(shared.round_files(row)), 2)
            with closing(sqlite3.connect(self.root/"vault/sessions.sqlite")) as db, db:
                db.execute("DELETE FROM archive_queue")

    def test_interrupted_synthesis_only_includes_finished_role_with_matching_digest(self):
        self.path.unlink()
        notes.save_specialist(self.root, self.sid, "reducer", "Case split")
        notes.save_specialist(self.root, self.sid, "wiki_scout", "Not finished")
        self.state["tasks"] = dict(a=dict(role="reducer", status="ok", resultDigest=digest(b"Case split")),
                                   b=dict(role="wiki_scout", status="running", resultDigest=digest(b"Not finished")))
        row = self.queue()
        self.assertEqual(row["research"]["stage"], "interrupted")
        self.assertEqual(row["research"]["work"], {"reducer": "Case split"})

    def test_recall_reaches_lead_and_assigned_role_only(self):
        from tests.test_exploration import Desk
        row = self.queue()
        archive_cli.pending(self.root, CFG, Vault(), row["id"], merge=True)
        run = dict(searchStrategy="quick-wins", permissions=dict(P, roles={}),
                   team=dict(workers={"reducer": {"status": "eligible"}}))
        answer = dict(key="alpha.one", roles=["reducer"], skill=None,
                      route="Test residue classes", test="Evaluate at zero")
        lead = Mock(side_effect=[("1", canonical(answer)), ("2", TEXT)])
        delegate = Mock(return_value=dict(result="check parity"))
        hints = dict(options=[dict(key="alpha.one", kind="known")], public=Desk(), unavailable=[])
        with patch.object(shared, "brief", return_value=None):
            exploration.investigate(self.root, run, hints, lead, delegate, Mock(), time()+700, "next")
        self.assertNotIn("privateResearch", lead.call_args_list[0].kwargs)
        card, = lead.call_args.kwargs["privateExploration"]["privateResearch"]
        self.assertEqual(card["gap"], "Missing even case")
        self.assertNotIn("work", card)
        self.assertEqual(delegate.call_args.args[2]["privateResearch"]["priorAnalysis"], "Test n=0")

    def test_changed_candidate_is_rejected(self):
        body = b"private proof"
        name = "reports/"+self.sid+".lean"
        (self.root/name).write_bytes(body)
        final = dict(target=self.state["target"], session=self.sid, summary=TEXT,
                     candidate=dict(file=name, sha256=digest(body)))
        (self.root/"reports"/(self.sid+".json")).write_bytes(canonical(final))
        row = shared.checkpoint(self.state, ROW, 70)
        self.assertEqual(notes.collect(self.root, self.sid, row, "pending")["work"]["candidate"], body.decode())
        (self.root/name).write_bytes(b"changed")
        with self.assertRaises(ConfigError):
            notes.collect(self.root, self.sid, row, "pending")

    def test_review_status_without_observer_requires_the_checked_digest(self):
        self.state.pop("lesson")
        body = b"example candidate"
        name = "reports/"+self.sid+".lean"
        (self.root/name).write_bytes(body)
        sha = digest(body)
        review = dict(status="response-recorded", candidateDigest=sha, response="APPROVE "+sha)
        final = dict(target=self.state["target"], session=self.sid, summary=TEXT,
                     candidate=dict(file=name, sha256=sha), review=review)
        path = self.root/"reports"/(self.sid+".json")
        path.write_bytes(canonical(final))
        self.assertEqual(self.queue()["research"]["stage"], "reviewed")
        review["candidateDigest"] = "b"*64
        path.write_bytes(canonical(final))
        note = notes.collect(self.root, self.sid, shared.checkpoint(self.state, ROW, 100), None)
        self.assertEqual(note["stage"], "pending")

    def test_rebuild_uses_latest_completion_even_if_older_record_was_inserted_last(self):
        src = Source()
        for i, target in enumerate(["alpha", "beta", "gamma", "alpha"]):
            row = shared.checkpoint(dict(self.state, id=str(i)*32, end=80-i, target=target), ROW, 50)
            note = notes.build(row, dict(lead=TEXT), notes.synopsis(TEXT, "test"),
                               "reviewed" if i == 0 else "incomplete", "fixture")
            for path, data in shared.round_files(dict(row, research=note)).items():
                src.add(HISTORY, path, data)
        shared.sync(self.root, CFG, src)
        hit, = notes.recall(self.root, P, "alpha")
        self.assertEqual(hit["stage"], "reviewed")
        method, = notes.methods(self.root, P)
        self.assertEqual(method["reviewed"], 1)

    def test_historical_supplements_sync_and_observer_minimum(self):
        src = Source()
        for i in range(3):
            state = dict(self.state, id=str(i)*32, target="sample"+str(i))
            row = shared.checkpoint(state, ROW, 70)
            note = notes.build(row, dict(lead=TEXT), notes.synopsis(TEXT, "test"),
                               "reviewed" if i == 0 else "incomplete", "frobenius polynomial")
            for path, data in (shared.round_files(row) | notes.files(row, note)).items():
                src.add(HISTORY, path, data)
        shared.sync(self.root, CFG, src)
        self.assertEqual(notes.recall(self.root, P, "other", "Polynomial Frobenius")[0]["match"], "related")
        method, = notes.methods(self.root, P)
        self.assertEqual(method["problems"], 3)
        self.assertEqual(method["reviewed"], 1)
        before = src.reads
        shared.sync(self.root, CFG, src)
        self.assertEqual(src.reads, before)
        prior = src.head(HISTORY)
        src.heads[HISTORY] = "5"*40
        src.trees[src.head(HISTORY)] = src.tree(prior).copy()
        src.add(HISTORY, "rounds/"+row["id"]+"/record.json", canonical(dict(row, tokens=77)))
        with self.assertRaises(ConfigError):
            shared.sync(self.root, CFG, src)
        src.trees[src.head(HISTORY)].pop("rounds/"+row["id"]+"/research.json")
        shared.sync(self.root, CFG, src)
        self.assertFalse(notes.methods(self.root, P))
