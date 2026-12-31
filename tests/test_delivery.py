from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.config import ConfigError
from lts_research.lts.delivery_cli import journal, blob
from lts_research.ledger import digest
from lts_research.lts.verification import UPSTREAM


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "vault").mkdir()
        self.raw = b"theorem main : True := trivial\n"
        (self.root / "test.lean").write_bytes(self.raw)
        self.spec = dict(owner="example", branch="work/test", head="b"*40, origin="original",
                         file="test.lean", path="proofs/test.lean", sha256=digest(self.raw))
        self.job = journal(self.root, "track", self.spec)
        self.calls = []
        self.now = 100
        self.pr = dict(number=7, state="open", changed_files=1,
                       head=dict(repo=dict(full_name="example/open-math-agents"), sha="b"*40, ref="work/test"),
                       base=dict(repo=dict(full_name=UPSTREAM), ref="main", sha="a"*40))
        self.files = [dict(filename=self.spec["path"], status="added", sha=blob(self.root, self.spec))]
        self.hits = [dict(number=7)]
        self.remote = "b"*40

    def get(self, repo, path):
        self.calls.append(path)
        if path.startswith("git/ref/"):
            self.assertEqual(repo, "example/open-math-agents")
            return dict(ref="refs/heads/work/test", object=dict(sha=self.remote))
        self.assertEqual(repo, UPSTREAM)
        if path.startswith("pulls?"):
            return self.hits
        if path == "pulls/7":
            return self.pr
        self.assertEqual(path, "pulls/7/files?per_page=2")
        return self.files

    def resume(self, get=None):
        return journal(self.root, "resume", self.job["key"], get=get or self.get, clock=lambda:self.now)

    def test_resume_after_lost_reply_and_sync_lag(self):
        self.pr["head"]["sha"] = "c"*40
        result = self.resume()
        self.assertEqual((result["stage"], result["pr"]), ("await-sync", 7))
        self.assertEqual(journal(self.root, "track", self.spec), result)
        self.assertEqual(self.resume(lambda *_: self.fail("too early")), result)
        self.now += 16
        self.pr["head"]["sha"] = "b"*40
        self.assertEqual(self.resume()["stage"], "monitor")
        self.pr["state"] = "closed"
        self.calls.clear()
        self.assertEqual(self.resume()["stage"], "closed")
        self.assertFalse(any(path.startswith("git/ref/") for path in self.calls))
        self.assertEqual(self.resume(lambda *_: self.fail("closed"))["stage"], "closed")

    def test_missing_ref_after_pr_discovery_preserves_number(self):
        def outage(repo, path):
            if path.startswith("git/ref/"):
                raise ConfigError("offline")
            return self.get(repo, path)
        result = self.resume(outage)
        self.assertEqual((result["stage"], result["pr"]), ("unavailable", 7))
        self.hits = []
        self.now += 20
        self.assertEqual(self.resume()["stage"], "conflict")

    def test_unmatched_and_conflicting_jobs_never_grant_publication(self):
        self.hits = []
        self.assertEqual(self.resume()["stage"], "repeat-preflight")
        self.remote = "c"*40
        self.assertEqual(self.resume()["stage"], "check-fork")
        self.now += 20
        self.remote = "b"*40
        self.hits = [dict(number=7), dict(number=8)]
        self.assertEqual(self.resume()["stage"], "conflict")
        self.hits.pop()
        self.files[0]["sha"] = "a"*40
        self.assertEqual(self.resume()["stage"], "conflict")
        self.assertFalse(self.resume()["publicAuthorized"])
        (self.root / "test.lean").write_bytes(self.raw+b" ")
        with self.assertRaises(ConfigError):
            self.resume(lambda *_: self.fail("changed bytes"))

    def test_disabled_and_invalid_routes(self):
        for changed in (dict(origin="wiki-reuse"), dict(branch="main"), dict(owner="../x")):
            with self.assertRaises(ConfigError):
                journal(self.root, "track", self.spec | changed)
        from lts_research.lts.delivery_cli import execute
        from argparse import Namespace
        with patch("lts_research.lts.delivery_cli.github") as api, patch("lts_research.lts.delivery_cli.Store") as db:
            db.return_value.__enter__.return_value.bind.return_value = dict(
                permissions=dict(storage="vault", network=False, roles={}, providers={}))
            with self.assertRaises(ConfigError):
                execute(Namespace(project=self.root, action="resume", config_dir=self.root, key=self.job["key"]))
            api.assert_not_called()

    def test_manual_desk_only_requires_matching_marker_and_public_permission(self):
        from lts_research.lts.delivery_cli import handoff
        key="extra/sample/R1/H2"
        packet=dict(deskOnly=key,inventories={key:{}},desk={key:{}})
        evidence=dict(revision="a"*40,observedAt=100,leaseUntil=200,target=key,
                      review={},screen=packet,deskClear=True,workflowSafe=True,
                      protocolCurrent=True,authorized=True,stop=False)
        for mismatch in (evidence,evidence | {"deskOnly":"extra/other/R1/H2"},
                         evidence | {"deskOnly":key,"screen":dict(packet,researchOnly=True)},
                         evidence | {"deskOnly":key,"screen":{"inventories":{key:{}},"desk":{key:{}}}}):
            with patch("lts_research.onboarding.policy",return_value={"publicSubmission":True}), \
                 self.assertRaises(ConfigError):
                handoff(self.root,self.spec,mismatch,lambda *_:self.fail("Unexpected external read"),clock=lambda:100)
        with patch("lts_research.onboarding.policy",return_value={"publicSubmission":False}), \
             self.assertRaisesRegex(ConfigError,"Public submission disabled"):
            handoff(self.root,self.spec,evidence | {"deskOnly":key},lambda *_:self.fail("Unexpected external read"),clock=lambda:100)

    def test_change_during_read_is_not_a_confirmed_delivery(self):
        def changed(repo, path):
            result = self.get(repo, path)
            if path == "pulls/7" and self.calls.count(path) == 2:
                return result | dict(state="closed")
            return result
        self.assertEqual(self.resume(changed)["stage"], "await-sync")
