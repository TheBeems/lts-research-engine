"""Synthetic Vault records only. Never contact GitHub."""
from tests.config_fixture import set_archive
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research.memory import archive_cli, problems, dossier, shared, vault_catalog, vault_events, vault_publish, vault_seal
from lts_research.memory.archive_remote import MAIN, blob_id
from lts_research.config import ConfigError, parse
from lts_research.ledger import canonical, digest
from tests.test_archive_merge import AUTO, Vault
from tests.test_shared import P, ROW, Source


class Continuity(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.root/"vault").mkdir()
        (self.root/".lts").mkdir()
        self.cfg = dict(AUTO, researchNotes=True)
        set_archive(self.root, self.cfg)
        self.src = Source()
        self.raw = b"theorem main : True := by trivial\n"
        self.path = "proofs/oeis-a123456.lean"
        self.meta = dict(path=self.path, sha256=digest(self.raw), revision="5"*40,
                         author="lead", reviewer="peer", review="approved", scope="one", verification="static")

    def fixture(self):
        from lts_research.research import research_notes
        target = "oeis-a123456"
        item = dict(target=target, stage="submitted", receipt="https://github.com/lefttosolve2/open-math-agents/pull/321",
                    record="b"*24)
        skip = dict(target="mo-651", stage="skip", reason="exact duplicate", route="step")
        row = dict(ROW, id="a"*24, target="discovery", selection=[item, skip], ended="2026-01-01")
        other = dict(ROW, id=item["record"], target=target)
        note = research_notes.build(other, dict(candidate="old file"),
                                    dict(approach="harmonic analysis", finding="partial", gap="case 3",
                                         next="check dimensions", lemmas="unknown"), "pending", "A78 model")
        note["work"]["lead"]="quaternion example"
        for r in (row,dict(other,research=note)):
            for name,raw in shared.round_files(r).items():
                self.src.add(MAIN,name,raw)
        source = next(name for name in shared.round_files(other) if shared.RECORD.fullmatch(name))
        for name,raw in archive_cli.contribution_files(self.src,self.src.tree(self.src.head(MAIN)),self.path,
                                                        self.raw,dict(self.meta,status="historical")).items():
            self.src.add(MAIN,name,raw)
        self.event = dict(pr=321, head="d"*40, merge="a"*40, path=self.path,
                          github="merged", sha256=digest(self.raw), source=source,
                          observed={"lean": "passed"}, target=target, blob=blob_id(self.raw))
        for path, raw in vault_events.record(None, self.event, None).items():
            self.src.add(MAIN, path, raw)
        shared.sync(self.root, self.cfg, self.src)

    def test_umbrella(self):
        """LTS risk: a moved member loses its receipts or leaks sibling evidence into an exact result."""
        from lts_research.research import context
        self.fixture()
        target = "oeis-a123456"
        parent = "problems/mathematics/example"
        old = problems.folder(target)
        nested = parent+"/members/"+target
        self.src.heads[MAIN] = "2"*40
        tree = self.src.trees["2"*40] = {p.replace(old+"/",nested+"/"):h
                                        for p,h in self.src.trees["1"*40].items()}
        self.src.add(MAIN,parent+"/dossier.json",canonical(dict(title="Sample dossier")))
        for name in ("dossier.json", "problem.json"):
            asset = problems.asset(target,name,digest(b"{}"),problems.layout(tree))
            self.src.add(MAIN,asset,b"{}")
        row = dict(ROW,id="other",target="example.variant")
        for p,raw in problems.files(row,{"example.variant":parent+"/members/example.variant"}).items():
            self.src.add(MAIN,p,raw)
        shared.sync(self.root,self.cfg,self.src)
        with closing(shared.cache(self.root,self.cfg)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM assets WHERE path LIKE '%/artifacts/%/%.json'").fetchone(),(2,))
            pages = vault_catalog.render(self.root,db,tree,{target})
            self.assertIn(parent+"/README.md",pages)
            self.assertNotIn(nested+"/README.md",pages)
            for query in ("Sample dossier","example",target,row["target"]):
                hits = dossier.lookup(db,query)
                self.assertEqual(set(hits["members"]),{target,row["target"]})
                self.assertEqual({shared.problem(c["target"]) for c in hits["matches"]},set(hits["members"]))
            result = context.describe(self.root,db,target)
            self.assertEqual(result["exact"][0]["latest"]["pr"],321)
            self.assertEqual(result["family"][0]["target"],row["target"])
            self.assertTrue(all(shared.within(c["target"],target) for c in result["exact"]))
        new = dict(ROW,id="fresh",target=target+".R2")
        self.assertEqual(list(shared.indexed_files(None,new,tree)),[nested+"/research/undated-fresh.md"])
        with self.assertRaises(ConfigError):
            shared.indexed_files(None,dict(new,target="example"),tree)
        with self.assertRaises(ConfigError):
            problems.layout([*tree,old+"/problem.json"])

    def test_backfill(self):
        from lts_research.memory.backfill import run
        self.fixture()
        preview = run(self.root, self.cfg)
        self.assertFalse(preview["applied"])
        self.assertEqual(len(preview["differences"]["archiveOnly"]), 1)
        self.assertFalse(preview["differences"]["authority"])
        self.assertEqual(run(self.root, self.cfg, True, 1)["changed"],0)
        with closing(shared.cache(self.root, self.cfg, True)) as db, db:
            db.execute("INSERT INTO search_order(rid,target) VALUES(?,?)", (999999, "missing"))
        self.assertEqual(run(self.root, self.cfg, True)["indexRepairs"], 1)
        repeat = run(self.root, self.cfg, True)
        self.assertEqual((repeat["changed"], repeat["indexRepairs"]), (0, 0))

    def test_context(self):
        from lts_research.research import context
        from lts_research.memory import backfill
        self.fixture()
        self.assertEqual(context.brief(self.root, {"storage": "none"}, "x"), {})
        backfill.run(self.root, self.cfg, True)
        result = context.brief(self.root, P, "oeis-a123456")
        view = context.briefing(self.root, P, "oeis-a123456")
        self.assertEqual(view["context"], result)
        short = context.compact(view)
        self.assertTrue(0 < len(short) <= 3)
        self.assertEqual(short[0]["scope"], "exact")
        self.assertEqual(len(short), len({(v["evidence"]["source"], v["evidence"]["target"]) for v in short}))
        self.assertEqual(view["dossier"], dossier.find(self.root, P, "oeis-a123456"))
        self.assertTrue(result["exact"])
        self.assertFalse(result["verified"])

    def test_change_after_import(self):
        from lts_research.memory import backfill
        self.fixture()
        backfill.run(self.root, self.cfg, True)
        with closing(shared.cache(self.root, self.cfg, True)) as db, db:
            before = list(db.execute("SELECT rowid,card FROM dossiers ORDER BY rowid"))
            db.execute("UPDATE dossier_schema SET version=4")
            db.execute("INSERT INTO search_order(rid) VALUES(-1)")
            dossier.build(db)
            self.assertIsNone(db.execute("SELECT 1 FROM search_order WHERE rid=-1").fetchone())
            self.assertEqual(before, list(db.execute("SELECT rowid,card FROM dossiers ORDER BY rowid")))
        self.assertEqual(backfill.run(self.root, self.cfg, True)["changed"], 0)

    def test_orphan_round_attachments_remain_separate(self):
        from lts_research.memory import backfill
        self.fixture()
        with closing(shared.cache(self.root, self.cfg, True)) as db, db:
            parent = next(path for path, raw in db.execute("SELECT path,data FROM records")
                          if parse(raw).get("selection"))
            raw = b"private pilot phrase"
            name = "sessions/files/"+Path(parent).stem+"/pilot-report.md"
            self.src.add(MAIN,name,raw)
        self.assertFalse(dossier.find(self.root, P, "private pilot phrase")["matches"])
        self.assertFalse(dossier.find(self.root, P, "pilot-report")["matches"])

    def test_review(self):
        from types import SimpleNamespace
        from lts_research.memory import reviews, backfill
        self.fixture()
        backfill.run(self.root, self.cfg, True)
        with closing(shared.cache(self.root, self.cfg)) as db:
            pair = [i for i, in db.execute("SELECT id FROM facts LIMIT 2")]
            args = SimpleNamespace(pair=pair, kind="related_to", reason="test", state="proposed")
            reviews.review(self.root, self.cfg, args)
            self.assertEqual(reviews.latest(self.root, db)[0]["pair"], pair)

    def test_recover_shared_decision(self):
        from types import SimpleNamespace
        from lts_research.memory import reviews, backfill
        self.fixture()
        backfill.run(self.root, self.cfg, True)
        with closing(shared.cache(self.root, self.cfg)) as db:
            pair = [i for i, in db.execute("SELECT id FROM facts LIMIT 2")]
            args = SimpleNamespace(pair=pair, kind="related_to", reason="test", state="confirmed", share=True)
            key = reviews.review(self.root, self.cfg, args)["eventId"]
            path = reviews.folder(self.root)/(key+".json")
            self.assertTrue((self.root/f"vault/share-{self.cfg['id']}"/key).exists())
            self.assertNotIn(key, dict(db.execute("SELECT * FROM annotations")))
            self.src.trees["9"*40] = self.src.trees[self.src.heads[MAIN]].copy()
            self.src.heads[MAIN] = "9"*40
            self.src.add(MAIN, "knowledge/connections/"+path.name, path.read_bytes())
            path.unlink()
            for _ in range(2):
                self.assertEqual(shared.sync(self.root, self.cfg, self.src)["annotationsFetched"], 1)
                self.assertIn(key, dict(db.execute("SELECT * FROM annotations")))
                path.unlink()
            path.write_bytes(b"conflict")
            with self.assertRaises(ConfigError):
                shared.sync(self.root, self.cfg, self.src)

    def test_offline_status(self):
        from lts_research.lts.coverage import status
        self.fixture()
        self.assertEqual(status(self.root, self.cfg)["freshness"], "unknown")
        self.assertEqual(status(self.root, self.cfg, self.src)["freshness"], "current")

    def test_aliases_full_text_and_versions(self):
        self.fixture()
        for term in ("A123456", "#321", "PR 321", "A78", "harmonic analysis",
                     "quaternion example", "https://github.com/lefttosolve2/open-math-agents/pull/321"):
            card = dossier.find(self.root, P, term)["matches"][0]
            self.assertEqual(card["latest"]["github"], "merged")
            self.assertFalse(card["sameBytes"])
            self.assertEqual(card["candidateSha256"], digest(b"old file"))
            self.assertEqual(card["review"]["decision"], "approved")
            self.assertEqual(card["file"], problems.contribution(self.path,digest(self.raw))[0])
        self.assertEqual(dossier.find(self.root, P, "MO 651")["matches"][0]["reason"], "exact duplicate")
        self.assertFalse(dossier.find(self.root, P, "322")["matches"])
        self.assertEqual(dossier.find(self.root, {"storage": "none"}, "321"), {})
        with closing(shared.cache(self.root, self.cfg)) as db:
            pages = vault_catalog.render(self.root,db,self.src.tree(self.src.head(MAIN)))
            self.assertIn("GitHub merged", str(pages))
            self.assertIn("unknown", str(pages))
            old = vault_events.events(db)[321]
        self.assertFalse(vault_events.record(None, self.event, old))
        self.assertTrue(vault_events.record(None, dict(self.event, observed={"points": 0}), old))

    def test_reject_wrong_event_and_invalid_supplements(self):
        self.src.add(MAIN, "problems/unclassified/other/submissions/1/events.jsonl", b"{}")
        with self.assertRaises(ConfigError):
            shared.sync(self.root, self.cfg, self.src)
        for name, data in (("../work.md", b"bad"), ("log.md", b"password: hidden"), ("run.exe", b"no")):
            with self.assertRaises(ConfigError):
                vault_events.attachment("a"*24, name, data)

    def test_review_and_revision_binding(self):
        from lts_research.lts.delivery_cli import reviewed_bytes
        rev = self.meta["revision"]
        corrected = self.raw + b" "
        with self.assertRaises(ConfigError):
            reviewed_bytes(self.path, self.raw, dict(self.meta, review="objection"), rev)
        with self.assertRaises(ConfigError):
            reviewed_bytes(self.path, corrected, self.meta, rev)
        reviewed_bytes(self.path, corrected, dict(self.meta, sha256=digest(corrected)), rev)
        meta = vault_seal.approved(self.path, self.raw, self.meta)
        self.assertNotEqual(meta["author"], self.meta["author"])
        for raw, fields in ((self.raw+b" ", {}), (self.raw, {"reviewer": "lead"})):
            with self.assertRaises(ConfigError):
                vault_seal.approved(self.path, raw, dict(self.meta, **fields))
        self.src.add(MAIN, problems.contribution(self.path,digest(self.raw))[0], self.raw)
        self.src.add(MAIN, problems.contribution(self.path,digest(self.raw))[1], canonical(meta))
        self.assertFalse(vault_seal.verify(self.src, self.path, self.raw, "5"*40)["publicAuthorized"])
        for raw, rev in ((self.raw+b" ", "5"*40), (self.raw, "6"*40)):
            with self.assertRaises(ConfigError):
                vault_seal.verify(self.src, self.path, raw, rev)

    def test_reapprove_same_bytes_on_new_revision_then_retry(self):
        from unittest.mock import patch
        prior = vault_seal.approved(self.path, self.raw, self.meta)
        prior["supersedes"] = "b"*64
        record = problems.contribution(self.path,digest(self.raw))[1]
        self.src.add(MAIN, problems.contribution(self.path,digest(self.raw))[0], self.raw)
        self.src.add(MAIN, record, canonical(prior))
        for index in ("contributions/README.md", "solutions/README.md"):
            self.src.add(MAIN, index, b"index")

        def publish(source, branch, base, files, title):
            for path, data in files.items():
                source.add(branch, path, data)
            return dict(pr=3, merge=base)

        fresh = dict(self.meta, revision="6"*40)
        with patch.object(shared, "remote", return_value=self.src), patch.object(
                vault_seal, "publish", side_effect=publish) as send:
            self.assertTrue(vault_seal.seal(self.root, P, self.path, self.raw, fresh)["archiveVerified"])
            self.assertTrue(vault_seal.seal(self.root, P, self.path, self.raw, fresh)["unchanged"])
            send.assert_called_once()
        saved = parse(self.src.blob(self.src.tree(self.src.head(MAIN))[record]))
        self.assertEqual(saved, dict(prior, revision="6"*40))
        with self.assertRaises(ConfigError):
            vault_seal.verify(self.src, self.path, self.raw, self.meta["revision"])

    def test_next_statement_receipt_checks_kind_or_observation(self):
        from unittest.mock import patch
        path = "statements/oeis-a123456.lean"
        raw = b"theorem main : Prop := by sorry\n"
        meta = vault_seal.approved(path, raw, dict(self.meta, path=path, sha256=digest(raw)))
        self.src.add(MAIN, problems.contribution(path,digest(raw))[0], raw)
        self.src.add(MAIN, problems.contribution(path,digest(raw))[1], canonical(meta))
        item = dict(receipt="https://github.com/lefttosolve2/open-math-agents/pull/87 head "+"8"*40,
                    target="oeis-a123456", route="next", revision="5"*40,
                    report=dict(work=dict(candidate=raw.decode(), review="Approved "+digest(raw))))
        live = dict(head="8"*40, blob=blob_id(raw), path=path)
        with patch.object(shared, "remote", return_value=self.src), patch.object(vault_events, "github", return_value=live):
            for extra in (dict(kind="formalize"), dict(kind="unformalized"),
                          dict(observation={"contribution": "statement"})):
                receipt = vault_seal.require_record(self.root, self.cfg, P, dict(item, **extra))
                self.assertTrue(receipt["archiveVerified"])
            with self.assertRaises(ConfigError):
                vault_seal.require_record(self.root, self.cfg, P, dict(item, kind="proof"))

    def test_only_one_first_statement_placeholder(self):
        path = "statements/a-new-statement.lean"
        for body in (b"theorem main : Prop := by sorry\n", b"theorem main : True := by sorry\nsorry"):
            meta = dict(self.meta, path=path, sha256=digest(body))
            if body.endswith(b"\n"):
                vault_seal.approved(path, body, meta)
            else:
                with self.assertRaises(ConfigError):
                    vault_seal.approved(path, body, meta)

    def test_rogue_tree_stops_before_merge(self):
        src = Vault()
        src.extra["other"] = ("100755", "a"*40)
        with self.assertRaises(ConfigError):
            vault_publish.publish(src, MAIN, src.parent, {"test.md": b"one"}, "test")
        self.assertEqual(src.puts, 0)

    def test_connected_receipt_requires_the_live_approved_bytes(self):
        from unittest.mock import patch
        meta = vault_seal.approved(self.path, self.raw, self.meta)
        self.src.add(MAIN, problems.contribution(self.path,digest(self.raw))[0], self.raw)
        self.src.add(MAIN, problems.contribution(self.path,digest(self.raw))[1], canonical(meta))
        item = dict(receipt="https://github.com/lefttosolve2/open-math-agents/pull/87 head "+"8"*40,
                    target="oeis-a123456", route="open", revision="5"*40,
                    report=dict(work=dict(candidate=self.raw.decode(), review="Approved "+digest(self.raw))))
        live = dict(head="8"*40, blob=blob_id(self.raw), path=self.path)
        with patch.object(shared, "remote", return_value=self.src), patch.object(vault_events, "github", return_value=live):
            self.assertTrue(vault_seal.require_record(self.root, self.cfg, P, item)["archiveVerified"])
            live["blob"] = "9"*40
            with self.assertRaises(ConfigError):
                vault_seal.require_record(self.root, self.cfg, P, item)

    def test_tracker_must_match_file_and_explicit_credit(self):
        self.fixture()
        listing = {321: dict(state="accepted", id="other", meaning="Accepted: merged and credited")}
        self.assertEqual(vault_events.combine(self.event, listing), self.event)
        listing[321]["id"] = "oeis-a123456"
        result = vault_events.combine(self.event, listing)
        self.assertEqual(result["observed"]["credit"], "awarded")
        self.assertNotIn("points", result["observed"])
        self.assertNotIn("credit", vault_events.combine(dict(self.event, github="open"), listing)["observed"])

    def test_append_outcome_after_close_and_protect_old_head(self):
        self.fixture()
        key = "20000101-old"
        parent = "sessions/2026/01/"+digest(("chat/"+key).encode())[:24]+".json"
        other = "sessions/2026/01/"+"a"*24+".json"
        original = parse(self.src.blob(self.src.tree(self.src.head(MAIN))[other]))
        original.update(id=Path(parent).stem)
        self.src.add(MAIN, parent, canonical(original))
        self.src.add(MAIN, problems.contribution(self.path,digest(self.raw))[0], self.raw)
        with closing(shared.cache(self.root, self.cfg, write=True)) as db, db:
            data = canonical(original)
            db.execute("INSERT INTO records VALUES (?,?,?,?)", (parent, blob_id(data), MAIN, data))
        folder = self.root/"vault/chat"
        folder.mkdir()
        diary = dict(binding=self.cfg, closed=True, items=original["selection"],
                     outcomes={"1": dict(verdict="merged", credit="awarded", evidence="d"*40)})
        (folder/(key+".json")).write_bytes(canonical(diary))
        read = lambda pr: {k: self.event[k] for k in ("pr", "path", "head", "merge", "github", "blob")}
        update = vault_events.capture(self.root, self.cfg, self.src, [321], read)
        self.assertEqual(parse(next(iter(update.values())))["observed"]["credit"], "awarded")
        newer = self.raw + b" -- correction"
        self.src.add(MAIN, problems.contribution(self.path,digest(newer))[0], newer)
        with closing(shared.cache(self.root, self.cfg, write=True)) as db, db:
            data = canonical(dict(self.meta, sha256=digest(newer), status="reviewed"))
            db.execute("UPDATE records SET data=?,sha=? WHERE path=?",
                       (data, blob_id(data), problems.contribution(self.path,digest(self.raw))[1]))
        historical = vault_events.capture(self.root, self.cfg, self.src, [321], read)
        restored = parse(next(iter(historical.values())))
        self.assertEqual(restored["sha256"], digest(self.raw))
        self.assertEqual(restored["observed"]["credit"], "awarded")
        for change in (dict(head="e"*40), dict(path="proofs/other.lean")):
            with self.assertRaises(ConfigError):
                vault_events.capture(self.root, self.cfg, self.src, [321], lambda pr: dict(read(pr), **change))
        with self.assertRaises(ConfigError):
            vault_events.capture(self.root, self.cfg, self.src, [321], lambda pr: dict(read(pr), blob="f"*40))
