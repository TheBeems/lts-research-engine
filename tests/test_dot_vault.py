from pathlib import Path
import tempfile
import unittest

from lts_research import dot_vault
from lts_research.config import ConfigError

NOTES = dict(claim="Example calculation complete", blocker="General case open", next="Check next case")
REV = "a" * 40


class DotVaultTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.root / ".lts").mkdir()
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

    def test_resume_json_artifact_does_not_collide_with_notes(self):
        filename = self.root / "experiments/resume.json"
        filename.write_bytes(b'{"data":1}\n')
        packet = dot_vault.prepare(self.root, "catalogue/example", REV, REV, "experiments/resume.json", NOTES)
        key = packet["sha256"]
        inbox = f"vault/dot-connector/inbox/{key}.json"
        (self.root / inbox).parent.mkdir()
        (self.root / inbox).write_bytes(Path(packet["packet"]).read_bytes())
        result = dot_vault.restore(self.root, key, "catalogue/example", REV, inbox)
        artifact = Path(result["path"])
        self.assertEqual(artifact.read_bytes(), filename.read_bytes())
        self.assertEqual(dot_vault.parse((artifact.parent.parent / "resume.json").read_bytes()), NOTES)

    def test_file_scope_credentials_and_changed_binding_are_rejected(self):
        f = self.root / "proofs/x.lean"
        f.write_text("-- bearer pretend\n")
        for path in ("proofs/x.lean", ".lts/settings", "proofs/../outside.lean"):
            with self.assertRaises(ConfigError):
                dot_vault.prepare(self.root, "catalogue/example", REV, REV, path, NOTES)
        with self.assertRaises(ConfigError):
            dot_vault.bind(self.root, "Other/lts-research-vault", 123)
        f.unlink()
        f.symlink_to(self.root / ".lts/dot-vault.json")
        with self.assertRaises(ConfigError):
            dot_vault.prepare(self.root, "catalogue/example", REV, REV, "proofs/x.lean", NOTES)

    def test_corrupt_readback_is_rejected(self):
        cfg = dot_vault.binding(self.root)
        with self.assertRaises(ConfigError):
            dot_vault.checked_packet(b"{}", cfg, "f" * 64)
