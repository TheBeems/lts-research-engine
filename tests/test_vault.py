import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from lts_research.config import ConfigError, fingerprint
from lts_research.store import Store
from lts_research.memory.vault import archive, handoff, transfer
from tools.studies.vault_bench import fixture


class Continuity(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "vault"
        self.copy = self.root / "copy"
        self.item = fixture(12)
        with archive(self.path, "vault", create=True) as db:
            self.ref = db.append(self.item, b"proof trace")

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.path.iterdir()}

    def test_interrupted_transaction_and_reopen(self):
        prelude = """from pathlib import Path
import sys, os
from lts_research.memory.vault import archive
from tools.studies.vault_bench import fixture, fingerprint
path = Path(sys.argv[1])
"""
        def process(script):
            return subprocess.run([sys.executable, "-B", "-c", prelude + script, str(self.path)])
        crash = process("""
with archive(path, 'vault', write=True) as db:
    blob = b'Z' * 4000000
    db.append(fixture(13, blob), blob)
    os._exit(23)
""")
        self.assertEqual(crash.returncode, 23)
        with archive(self.path, "vault", write=True) as db:
            self.assertEqual(db.rebuild(), 1)
        (self.path/"search.sqlite").unlink()
        result = process("""
with archive(path, 'vault', write=True) as db:
    assert db.rebuild() == 1
with archive(path, 'vault-read') as db:
    ref = db.search("interior")[0]['attempt']
    assert ref == fingerprint(fixture(12))
    result = db.resume(ref, fixture(12)['target'])
    assert result['first'] == 'boundary 196'
    assert db.blob(result['artifact']) == b'proof trace'
""")
        self.assertEqual(result.returncode, 0)

    def test_private_import_and_profile_lifetime(self):
        before = self.snapshot()
        with Store(self.root/"settings") as store:
            settings = store.get("profile", "quick-research")["settings"]
            saved = store.save("profile", dict(settings, name="Test"))
            for mode in ("none", "vault-read"):
                with self.assertRaises(ConfigError), archive(self.path, mode, write=True):
                    self.fail()
                with self.assertRaises(ConfigError):
                    transfer(self.path, self.copy, mode, False)
            with self.assertRaises(ConfigError), archive(self.path, "none"):
                self.fail()
            preview = transfer(self.path, self.copy, "vault-read", True)
            self.assertFalse(self.copy.exists())
            store.delete("profile", saved["id"], 1, True)
        report = transfer(self.path, self.copy, "vault", False)
        self.assertEqual(preview["manifest"], report["manifest"])
        with archive(self.copy, "vault-read") as db:
            self.assertEqual(db.read(self.ref), self.item)
            self.assertEqual(db.blob(self.item["artifact"]), b"proof trace")
        self.assertEqual(before, self.snapshot())
        with self.assertRaises(ConfigError):
            transfer(self.path, self.copy, "vault", False)

    def test_changed_evidence(self):
        pin = self.item["target"]
        with archive(self.path, "vault", write=True) as db:
            for field in pin:
                expected = "analogy" if field == "id" else "revalidate"
                self.assertEqual(db.resume(self.ref, pin | {field:"new"})["status"], expected)
            db.db.execute("UPDATE blobs SET data=?", (b"tamper",))
            with self.assertRaises(ConfigError):
                db.resume(self.ref, pin)
        with self.assertRaises(ConfigError):
            transfer(self.path, self.copy, "vault", False)
        self.assertFalse(self.copy.exists())

    def test_worker_recovery_and_stale_index(self):
        task = self.item["actor"]["task"]
        with archive(self.path, "vault", write=True) as db:
            db.rebuild()
            lost = db.assign(task)
        with archive(self.path, "vault", write=True) as db:
            current = db.assign(task)
            for stale in (None, lost):
                with self.assertRaises(ConfigError):
                    db.append(fixture(12, step=1), b"proof trace", generation=stale)
            db.append(fixture(12, step=1), b"proof trace", generation=current)
            self.assertEqual(db.db.execute("SELECT count(*) FROM blobs").fetchone()[0], 1)
            with self.assertRaises(ConfigError):
                db.search("interior")
            with self.assertRaises(ConfigError):
                db.append(fixture(12, step=2), b"proof trace", generation=current)

    def test_context_isolation(self):
        actor = self.item["actor"]
        previous = fixture(12, step=1)
        self.assertEqual(handoff(self.item, actor, previous)["kind"], "delta")
        for key in actor:
            self.assertEqual(handoff(self.item, actor | {key:"changed"}, previous)["kind"], "full")
        reviewer = dict(actor, role="proof_reviewer")
        with self.assertRaises(ConfigError):
            handoff(self.item, reviewer)
        first = handoff(self.item, dict(reviewer, worker="new"))
        self.assertEqual(first, dict(kind="requirements", original=self.item["target"]))

    def test_cli(self):
        def call(*args):
            return subprocess.check_output([sys.executable, "-B", "-m", "lts_research",
                       "--config-dir", self.root/"settings", *args])
        pin = self.root/"pinned"
        src = Path("examples/targets.json")
        call("snapshot", "import", src, "--output", pin)
        args = (pin, "catalogue/alpha", "--assumptions", "positive n")
        # Keep the optional arguments after the positionals.
        result = json.loads(call("vault", "record", self.path, *args[:2], "examples/attempt.json",
                                 src, *args[2:], "--profile", "deep-research"))
        before = self.snapshot()
        ref = result["attempt"]
        self.assertEqual(call("vault", "artifact", self.path, ref), src.read_bytes())
        self.assertEqual(json.loads(call("vault", "resume", self.path, ref, *args))["status"], "matched")
        self.assertEqual(before, self.snapshot())
