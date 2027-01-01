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
            path = next(p for p in projection["files"] if "/research/" in p)
            record = dot_vault.problems.decode(projection["files"][path].encode())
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
        path = next(p for p in projection["files"] if "/research/" in p)
        row = dot_vault.problems.decode(projection["files"][path].encode())
        self.assertEqual(row["witnessContract"], EXAMPLE)
        self.assertEqual(row["verification"], "unconfirmed")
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

    def projected_fixture(self, notes=NOTES):
        (self.root / "proofs/x.lean").write_text("example : True := trivial\n")
        packet = dot_vault.prepare(self.root, "catalogue/example/R1/H2", REV, REV,
                                   "proofs/x.lean", notes)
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
        record = next(v for k,v in p["files"].items() if "/research/" in k)
        row = dot_vault.problems.decode(record.encode())
        self.assertIsNone(row["tokens"])
        self.assertIsNone(row["ended"])
        self.assertEqual(p["files"][row["checkpoint"]["path"]].encode(), (self.root/"proofs/x.lean").read_bytes())
        from lts_research.memory.archive_remote import blob_id
        nested = "problems/unclassified/collection/members/example/"
        moved = {path.replace("problems/unclassified/example/",nested):text for path,text in p["files"].items()}
        tree = {path:blob_id(text.encode()) for path,text in moved.items()}
        self.assertEqual(dot_vault.project_round(self.root,key,inbox,tree=tree)["files"],moved)

    def test_malformed_unlinked_packet_does_not_hide_valid_history(self):
        key, inbox, _ = self.projected_fixture()
        packet = dot_vault.project_round(self.root,key,inbox)
        src = Source()
        for path, raw in packet["files"].items():
            src.add("main",path,raw.encode())
        src.add("main","untrusted.json",b"not-json")
        self.assertEqual(shared.sync(self.root,dict(id=123),src)["records"],1)

    def test_pending_becomes_one_projected_checkpoint(self):
        key, inbox, _ = self.projected_fixture()
        files = dot_vault.project_round(self.root,key,inbox)["files"]
        src = Source()
        for path, raw in files.items():
            src.add("main",path,raw.encode())
        self.assertEqual(dot_vault.problems.changes(src.tree(src.head("main")),
                         {p:v.encode() for p,v in files.items()}),{})

    def test_native_archive_sync_recall_and_corruption(self):
        key, inbox, raw = self.projected_fixture(dict(NOTES, method="count", failed="uniform estimate",
                                                      assumptions="finite", proofStatus="local only"))
        cfg = dict(repo="Example/lts-research-vault", id=123, autoPR=False)
        set_archive(self.root, cfg)
        src = Source()
        folder = "problems/physics/example/"
        p = dot_vault.project_round(self.root, key, inbox, REV, "2026-12-24T15:00:00Z",
                                    tree=[folder+"problem.json"])
        self.assertTrue(all(path.startswith(folder) for path in p["files"]))
        files = p["files"]
        artifact = next(path for path in files if "/artifacts/" in path)
        for path, text in files.items():
            src.add("main", path, text.encode())
        self.assertEqual(shared.sync(self.root, cfg, src)["records"], 1)
        card = dossier.find(self.root, P, "catalogue/example/R1/H2", expand=True)["matches"][0]
        self.assertEqual(card["origin"], dot_vault.ORIGIN)
        self.assertEqual(card["checkpoint"]["path"], artifact)
        self.assertEqual((card["method"], card["failed"], card["proofStatus"]),
                         ("count", "uniform estimate", "local only"))
        note = next(text.encode() for path, text in files.items() if "/research/" in path)
        self.assertEqual(dot_vault.recovery_packet(note, files[artifact].encode(), parse(raw)["vault"]), raw)
        self.assertEqual(card["verification"], "unconfirmed")
        src.heads["main"] = "d"*40
        src.trees["d"*40] = src.trees["1"*40].copy()
        src.add("main", artifact, b"changed")
        with self.assertRaises(ConfigError):
            shared.sync(self.root,cfg,src)
        self.assertEqual(dossier.find(self.root, P, "catalogue/example/R1/H2")["matches"][0]["checkpoint"],card["checkpoint"])
