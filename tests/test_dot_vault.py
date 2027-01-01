from tests.config_fixture import set_archive
from pathlib import Path
import tempfile
import unittest
import subprocess
import sys

from lts_research import document
from lts_research.memory import dot_vault, shared, dossier
from lts_research.research import research_notes
from lts_research.evaluation import desk_history
from collections import Counter
from lts_research.config import ConfigError, parse
from lts_research.ledger import canonical
from tests.test_shared import Source, P, ROW

NOTES = dict(claim="Example calculation complete", blocker="General case open", next="Check next case")
REV = "a" * 40


class DotVaultTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.root / ".lts").mkdir()
        (self.root / ".lts/config.toml").write_bytes(document.encode(document.defaults()))
        (self.root / "proofs").mkdir()
        (self.root / "experiments").mkdir()
        dot_vault.bind(self.root, "Example/lts-research-vault", 123)

    def test_create_exact_packet_then_restore_without_overwrite(self):
        body = b"example : True := trivial\n"
        (self.root / "proofs/x.lean").write_bytes(body)
        args = (self.root, "catalogue/example", REV, REV, "proofs/x.lean", NOTES)
        r = dot_vault.prepare(*args)
        self.assertEqual(dot_vault.prepare(*args), r)
        key = r["sha256"]
        inbox = f"vault/dot-connector/inbox/{key}.json"
        f = self.root / inbox
        f.parent.mkdir()
        f.write_bytes(Path(r["packet"]).read_bytes())
        with self.assertRaises(ConfigError):
            dot_vault.restore(self.root, key, "catalogue/other", REV, inbox)
        with self.assertRaises(ConfigError):
            dot_vault.restore(self.root, key, "catalogue/example", "b" * 40, inbox)
        result = dot_vault.restore(self.root, key, "catalogue/example", REV, inbox)
        self.assertEqual(Path(result["path"]).read_bytes(), body)
        self.assertFalse(result["verifiedProof"])
        with self.assertRaises(FileExistsError):
            dot_vault.restore(self.root, key, "catalogue/example", REV, inbox)

    def test_deep_exact_target_roundtrip(self):
        body = b"example : True := trivial\n"
        (self.root / "proofs/x.lean").write_bytes(body)
        (self.root / ".lts/project.json").write_bytes(b"{}")
        root = "extra/arxiv-2509.13432"
        dotted, slash = root + ".R1.H2" * 17, root + "/R1/H2" * 17
        for target in (dotted, slash):
            args = [sys.executable, "-B", "-m", "lts_research.memory.dot_vault", "--project", str(self.root),
                    "prepare", "--target", target, "--upstream", REV, "--engine", REV,
                    "--file", "proofs/x.lean", "--claim", NOTES["claim"], "--blocker", NOTES["blocker"],
                    "--next", NOTES["next"]]
            packet = parse(subprocess.check_output(args))
            raw = Path(packet["packet"]).read_bytes()
            key = packet["sha256"]
            inbox = f"vault/dot-connector/inbox/{key}.json"
            f = self.root / inbox
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(raw)
            projection = dot_vault.project_round(self.root, key, inbox)
            path = f"rounds/{projection['id']}/record.json"
            record = shared.extract(path, projection["files"][path])
            self.assertEqual(record["target"], target)
            with self.assertRaises(ConfigError):
                dot_vault.restore(self.root, key, root, REV, inbox)
            result = dot_vault.restore(self.root, key, target, REV, inbox)
            self.assertEqual(Path(result["path"]).read_bytes(), body)
            self.assertFalse(result["verifiedProof"])
        # Retain the existing shared archive bound, not a fixed path depth.
        bound = root + ".R1.H2" * ((dot_vault.TARGET_LIMIT - len(root)) // 6)
        bound += "1" * (dot_vault.TARGET_LIMIT - len(bound))
        packet = dot_vault.prepare(self.root, bound, REV, REV, "proofs/x.lean", NOTES)
        self.assertEqual(parse(Path(packet["packet"]).read_bytes())["target"], bound)
        for invalid in (bound + "1", root + "..R1", root + "/../R1", root + "//H2"):
            with self.assertRaises(ConfigError):
                dot_vault.prepare(self.root, invalid, REV, REV, "proofs/x.lean", NOTES)

    def test_v2_contract(self):
        from tests.test_witness_contract import EXTENDED
        self.check_contract(EXTENDED)

    def test_witness_contract_cli_roundtrip_and_projection(self):
        from tests.test_witness_contract import EXAMPLE
        self.check_contract(EXAMPLE)

    def check_contract(self, EXAMPLE):
        (self.root / ".lts/project.json").write_bytes(b"{}")
        (self.root / "proofs/x.lean").write_text("example : True := trivial\n")
        (self.root / "experiments/contract.json").write_bytes(canonical(EXAMPLE))
        args = [sys.executable, "-B", "-m", "lts_research.memory.dot_vault", "--project", str(self.root),
                "prepare", "--target", "catalogue/example", "--upstream", REV, "--engine", REV,
                "--file", "proofs/x.lean", "--claim", NOTES["claim"], "--blocker", NOTES["blocker"],
                "--next", NOTES["next"]]
        old = parse(subprocess.check_output(args))
        packet = parse(subprocess.check_output(args + ["--witness-contract", "experiments/contract.json"]))
        self.assertNotEqual(packet["sha256"], old["sha256"])
        self.assertNotIn("witnessContract", parse(Path(old["packet"]).read_bytes()))
        key = packet["sha256"]
        inbox = f"vault/dot-connector/inbox/{key}.json"
        f = self.root / inbox
        f.parent.mkdir()
        f.write_bytes(Path(packet["packet"]).read_bytes())
        projection = dot_vault.project_round(self.root, key, inbox)
        row = parse(projection["files"][f"rounds/{projection['id']}/research.json"])
        self.assertEqual(row["witnessContract"], EXAMPLE)
        self.assertEqual(row["stage"], "unverified")
        self.assertFalse(projection["verifiedProof"])
        restored = dot_vault.restore(self.root, key, "catalogue/example", REV, inbox)
        self.assertEqual(parse((Path(restored["path"]).parent.parent / "witness-contract.json").read_bytes()), EXAMPLE)
        with self.assertRaises(ConfigError):
            dot_vault.prepare(self.root, "catalogue/example", REV, REV, "proofs/x.lean", NOTES,
                              witness=dict(EXAMPLE, scope="Bearer private"))

    def test_resume_json_artifact_does_not_collide_with_notes(self):
        filename = self.root / "experiments/resume.json"
        # Both object keys and nested strings may contain real line breaks.
        # Their serialized JSON escape is not a drive-letter path.
        filename.write_bytes(canonical({"proof:\noutline": [{"text": "proof:\ncase A:\ttrue"}],
                                        "release": "v1", "tokens": 1}) + b"\n")
        (self.root / ".lts/project.json").write_bytes(b"{}")
        args = [sys.executable, "-B", "-m", "lts_research.memory.dot_vault", "--project", str(self.root),
                "prepare", "--target", "catalogue/example", "--upstream", REV, "--engine", REV,
                "--file", "experiments/resume.json", "--claim", NOTES["claim"],
                "--blocker", NOTES["blocker"], "--next", NOTES["next"]]
        packet = parse(subprocess.check_output(args))
        key = packet["sha256"]
        inbox = f"vault/dot-connector/inbox/{key}.json"
        (self.root / inbox).parent.mkdir()
        (self.root / inbox).write_bytes(Path(packet["packet"]).read_bytes())
        result = dot_vault.restore(self.root, key, "catalogue/example", REV, inbox)
        artifact = Path(result["path"])
        self.assertEqual(artifact.read_bytes(), filename.read_bytes())
        self.assertEqual(dot_vault.parse((artifact.parent.parent / "resume.json").read_bytes()), NOTES)

    def test_json_sensitive_content_is_rejected_after_decoding(self):
        samples = (
            r'{"items":[{"description":"C:\\new\\private.txt"}]}',
            r'{"D:\\records":"x"}',
            r'{"items":["C\u003a\\records"]}', # actual decoded slash remains a path
            r'{"items":["/home/example/notes"]}',
            r'{"\u002fUsers/example/notes":"x"}',
            r'{"items":[{"to\u006ben":"placeholder"}]}',
            r'{"refreshToken":"placeholder"}',
            r'{"lease":"placeholder"}',
            r'{"password":"placeholder"}',
            r'{"client_secret":"placeholder"}',
            r'{"items":["token=placeholder"]}',
            r'{"items":["bearer\u0020placeholder"]}',
            r'{"items":["\u0067hp_placeholder"]}',
            r'{"-----BEGIN PRIVATE KEY-----":"placeholder"}',
            r'{"items":["sk-proj-fictional00000000"]}',
            r'{"items":["example\u0040example.invalid"]}',
            r'{"nul":"\u0000"}',
            r'{"a":1,"a":2}',
            r'{"a":}',
        )
        for index, sample in enumerate(samples):
            with self.subTest(index=index), self.assertRaises(ConfigError):
                dot_vault.artifact_data(sample.encode("utf-8"), "test.json")
        with self.assertRaises(ValueError):
            dot_vault.artifact_data(b'{"bad":"\xff"}', "test.json")
        for body in (b'-- token=placeholder', b'-- C:\\records', b'-- /home/example/notes'):
            with self.assertRaises(ConfigError):
                dot_vault.artifact_data(body, "test.lean")
        # A refused selected JSON artifact must not become an outbox packet.
        (self.root / "experiments/test.json").write_text(samples[0])
        with self.assertRaises(ConfigError):
            dot_vault.prepare(self.root, "catalogue/example", REV, REV, "experiments/test.json", NOTES)
        self.assertFalse((self.root / "vault/dot-connector/outbox").exists())

    def test_file_scope_credentials_and_changed_binding_are_rejected(self):
        f = self.root / "proofs/x.lean"
        f.write_text("-- bearer pretend\n")
        for path in ("proofs/x.lean", ".lts/config.toml", "proofs/../outside.lean"):
            with self.assertRaises(ConfigError):
                dot_vault.prepare(self.root, "catalogue/example", REV, REV, path, NOTES)
        with self.assertRaises(ConfigError):
            dot_vault.bind(self.root, "Other/lts-research-vault", 123)
        f.unlink()
        f.symlink_to(self.root / ".lts/config.toml")
        with self.assertRaises(ConfigError):
            dot_vault.prepare(self.root, "catalogue/example", REV, REV, "proofs/x.lean", NOTES)

    def test_corrupt_readback_is_rejected(self):
        cfg = dot_vault.binding(self.root)
        with self.assertRaises(ConfigError):
            dot_vault.checked_packet(b"{}", cfg, "f" * 64)

    def projected_fixture(self):
        (self.root / "proofs/x.lean").write_text("example : True := trivial\n")
        packet = dot_vault.prepare(self.root, "catalogue/example/R1/H2", REV, REV,
                                   "proofs/x.lean", NOTES)
        key = packet["sha256"]
        raw = Path(packet["packet"]).read_bytes()
        inbox = "vault/dot-connector/inbox/"+key+".json"
        (self.root / inbox).parent.mkdir()
        (self.root / inbox).write_bytes(raw)
        return key, inbox, raw

    def test_projection_cli_idempotence_and_unknown_measurement(self):
        key, inbox, raw = self.projected_fixture()
        (self.root/".lts/project.json").write_bytes(b"{}")
        args = [sys.executable, "-B", "-m", "lts_research.memory.dot_vault", "--project", str(self.root),
                "project-round", "--key", key, "--file", inbox]
        p = parse(subprocess.check_output(args))
        self.assertEqual(p, dot_vault.project_round(self.root, key, inbox))
        self.assertEqual(p, parse(subprocess.check_output(args)))
        self.assertFalse(p["verifiedProof"])
        self.assertIn("unknown", p["indexLine"])
        self.assertIn("[Dot ", p["indexLine"])
        old = "Title\n|---|---|---|---|---|---|---:|\n| native | untouched |\n"
        new = dot_vault.merge_index(old, [p])
        from lts_research.memory.round_index import VERSION, page
        request = dict(index=VERSION, pages={}, packets=[dict(key=key, file=inbox)])
        import os
        patch = parse(subprocess.check_output(args[:6]+["plan-index"], input=canonical(request),
                                              env=dict(os.environ, PYTHONIOENCODING="ascii")))
        self.assertIn(p["indexLine"], patch[page(p["id"])])
        self.assertIn(page(p["id"]), patch["README.md"])
        self.assertIn(p["indexLine"], new)
        self.assertIn("| native | untouched |", new)
        self.assertEqual(dot_vault.merge_index(new, [p]), new)
        with self.assertRaises(ConfigError):
            dot_vault.merge_index(new.replace("unknown", "false-date", 1), [p])
        self.assertEqual(len(p["files"]), 4)
        row = parse(p["files"][f"rounds/{p['id']}/record.json"])
        self.assertIsNone(row["started"])
        self.assertIsNone(row["ended"])
        self.assertIsNone(row["tokens"])
        self.assertEqual(row["checkpoint"]["path"], dot_vault.PREFIX+key+".json")
        self.assertEqual(row["checkpoint"]["artifact"], "x.lean")
        self.assertEqual(row["verification"], "unconfirmed")
        self.assertIn("immutable checkpoint", p["files"][f"rounds/{p['id']}/report.md"])
        dated = dot_vault.project_round(self.root, key, inbox, REV, "2026-12-24T16:00:00+01:00")
        self.assertEqual(dated, dot_vault.project_round(self.root, key, inbox, REV,
                                                        "2026-12-24T15:00:00Z"))
        self.assertEqual(dated["id"], p["id"])
        row = parse(dated["files"][f"rounds/{p['id']}/record.json"])
        self.assertEqual(row["checkpoint"]["observedAt"], "2026-12-24T15:00:00+00:00")
        self.assertEqual(row["checkpoint"]["creationCommit"], REV)
        for commit, at in [(REV, None), (None, "2026-12-24T15:00:00Z"),
                           (REV, "2026-12-24T15:00:00"), ("bad", "2026-12-24T15:00:00Z")]:
            with self.assertRaises((ConfigError, ValueError)):
                dot_vault.project_round(self.root, key, inbox, commit, at)
        with self.assertRaises(ConfigError):
            dot_vault.project_round(self.root, "f"*64, inbox)
        (self.root / inbox).write_bytes(raw+b" ")
        with self.assertRaises(ConfigError):
            dot_vault.project_round(self.root, key, inbox)

    def test_malformed_unlinked_packet_does_not_hide_valid_history(self):
        """LTS risk: one unreadable unlinked checkpoint hides other evidence."""
        key, _, raw = self.projected_fixture()
        cfg = dict(repo="Example/lts-research-vault", id=123, autoPR=False)
        set_archive(self.root, cfg)
        src = Source()
        src.add("research-vault", dot_vault.PREFIX+key+".json", raw)
        src.add("research-vault", dot_vault.PREFIX+"f"*64+".json", b"not-json")
        for _ in range(2):
            self.assertEqual(shared.sync(self.root, cfg, src)["dot"], dict(projected=0, pending=1, invalid=1))

        # Historical projections can predate the current confidentiality policy.
        from base64 import b64encode
        from unittest.mock import patch
        from lts_research.ledger import digest
        body = b"-- /home/example/private\n"
        packet = canonical(dict(parse(raw), bytes=b64encode(body).decode(), sha256=digest(body))) + b"\n"
        old = digest(packet)
        with patch.object(dot_vault, "sensitive_text", return_value=False):
            row = dot_vault.round_projection(packet, parse(raw)["vault"], old)
        branch = dot_vault.BRANCH
        src.trees["d"*40] = src.trees[src.heads[branch]].copy()
        src.heads[branch] = "d"*40
        src.add(branch, dot_vault.PREFIX+old+".json", packet)
        for path, text in row["files"].items():
            src.add(branch, path, text.encode())
        for _ in range(2):
            result = shared.sync(self.root, cfg, src)
            self.assertEqual(result["dot"], dict(projected=0, pending=1, invalid=2))
            self.assertEqual(result["records"], 0)
        with self.assertRaises(dot_vault.ConfidentialArtifact):
            dot_vault.checked_packet(packet, parse(raw)["vault"], old)

    def test_pending_becomes_one_projected_checkpoint(self):
        """LTS risk: a late projection must not double-count or lose a checkpoint."""
        from lts_research.memory import dossier
        key, inbox, raw = self.projected_fixture()
        cfg = dict(repo="Example/lts-research-vault", id=123, autoPR=False)
        set_archive(self.root, cfg)
        src = Source()
        packet = dot_vault.PREFIX+key+".json"
        src.add("research-vault", packet, raw)
        self.assertEqual(shared.sync(self.root, cfg, src)["dot"], dict(projected=0, pending=1))
        target = parse(raw)["target"]
        lookup = lambda: dossier.find(self.root, {"storage":"vault"}, target)["matches"]
        self.assertEqual(lookup()[0]["source"], packet)
        p = dot_vault.project_round(self.root, key, inbox)
        tree = src.trees[src.heads["research-vault"]].copy()
        src.heads["research-vault"] = "c"*40
        src.trees["c"*40] = tree
        for path, text in p["files"].items():
            src.add("research-vault", path, text.encode())
        self.assertEqual(shared.sync(self.root, cfg, src)["dot"], dict(projected=1, pending=0))
        self.assertNotIn(packet, [c["source"] for c in lookup()])

    def test_native_archive_sync_recall_and_corruption(self):
        key, inbox, raw = self.projected_fixture()
        cfg = dict(repo="Example/lts-research-vault", id=123, autoPR=False)
        set_archive(self.root, cfg)
        src = Source()
        p = dot_vault.project_round(self.root, key, inbox, REV, "2026-12-24T15:00:00Z")
        source_path = dot_vault.PREFIX+key+".json"
        src.add("research-vault", source_path, raw)
        for path, text in p["files"].items():
            src.add("research-vault", path, text.encode())
        src.add("research-vault", "rounds/native/record.json",
                canonical(dict(ROW, id="native", target="alpha", tokens=11)))
        sync = lambda: shared.sync(self.root, cfg, src)
        tree = src.trees[src.heads["research-vault"]]
        results = f"rounds/{p['id']}/results.md"
        valid = tree.pop(results)
        with self.assertRaisesRegex(ConfigError, "Incomplete Dot projection"):
            sync()
        self.assertEqual(src.reads, 1)  # Stop at the incomplete record, before any packet.
        tree[results] = valid
        src.reads = 0
        self.assertEqual(sync()["records"], 2)
        self.assertEqual(src.reads, 3)  # Two records and one packet, no redundant research GET.
        card = dossier.find(self.root, P, "catalogue/example/R1/H2", expand=True)["matches"][0]
        self.assertEqual(card["origin"], dot_vault.ORIGIN)
        self.assertEqual(card["checkpoint"]["path"], source_path)
        self.assertEqual(card["verification"], "unconfirmed")
        history = shared.history(self.root, cfg, "catalogue/example")
        self.assertEqual(history["matches"][0]["checkpoint"], source_path)
        recall = research_notes.recall(self.root, P, "catalogue/example/R1/H2", full=True)[0]
        self.assertEqual(recall["stage"], "unverified")
        self.assertIn(source_path, recall["work"]["lead"])
        insights = shared.insights(self.root, cfg)
        self.assertEqual(len(insights["byMethod"]), 1)
        self.assertEqual(len(insights["checkpointObservations"]), 1)
        self.assertEqual(insights["observations"][0]["tokens"], 11)
        self.assertEqual(list(research_notes.entries(self.root, cfg, native_only=True)), [])
        coverage = Counter()
        observer = desk_history.archive(self.root, cfg, coverage, set(), [], [], Counter())
        self.assertEqual(coverage["dotCheckpoints"], 1)
        self.assertNotIn("Dot", observer["archivedProfiles"])
        self.assertEqual(coverage["reports"], 0)
        before = src.reads
        self.assertEqual(sync()["fetched"], 0)
        self.assertEqual(src.reads, before)
        # A new, unrelated tree does not reread verified immutable packets.
        old = src.heads["research-vault"]
        src.heads["research-vault"] = "9"*40
        src.trees["9"*40] = dict(src.trees[old])
        src.add("research-vault", "README.md", b"new index")
        sync()
        self.assertEqual(src.reads, before)
        # Any incomplete/wrong projection at a newer head rolls back the cache.
        src.heads["research-vault"] = "8"*40
        src.trees["8"*40] = dict(src.trees["9"*40])
        for broken_path in (source_path, f"rounds/{p['id']}/report.md",
                            f"rounds/{p['id']}/research.json", f"rounds/{p['id']}/results.md"):
            valid_sha = src.trees["8"*40].pop(broken_path)
            with self.assertRaises(ConfigError):
                sync()
            src.add("research-vault", broken_path, b"arbitrary altered data")
            with self.assertRaises(ConfigError):
                sync()
            src.trees["8"*40][broken_path] = valid_sha
        self.assertEqual(sync()["records"], 2)
