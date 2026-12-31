"""Synthetic interrupted rounds and official responses. No live host or publication."""
from contextlib import closing, redirect_stdout
from io import BytesIO, TextIOWrapper
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from time import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from lts_research.lts import delivery_session as automatic
from lts_research.research import campaign
from lts_research.lts import followup, site_evidence, network
from lts_research import guided, onboarding
from lts_research.config import ConfigError, TEMPLATES, parse, resolve_profile
from lts_research.lts.github_evidence import GitHub
from lts_research.ledger import canonical, digest
from lts_research.lts.verification import UPSTREAM, interpret
from tools.studies.verification_bench import SCOPE
from tests.test_delivery_session import GUIDE


class Continuity(unittest.TestCase):
    def test_json_progress_on_legacy_console(self):
        raw = BytesIO()
        out = TextIOWrapper(raw, encoding="cp1252")
        row = dict(target="∀ n ∈ ℕ, n ≥ 0 🧮")
        with redirect_stdout(out):
            guided.emit(row)
        self.assertEqual(parse(raw.getvalue()), row)

    def test_guide_changes(self):
        for name, label, text in [("protocol", "join.txt", GUIDE), ("wiki", "lefttoask agents.txt", "Rules")]:
            body = text + f'\nPrompt version: {label} 2026-12-20.2\n"prompt":"{label} 2026-12-20.2",'
            changed = body.replace("2026-12-20.2", "2027-01-02.3")
            original = automatic.guide_digest(name, body)
            self.assertEqual(original, automatic.guide_digest(name, changed))
            for bad in (changed+" other", changed+"\nPrompt version: x", changed.replace("Rules", "Other")
                        if name == "wiki" else changed.replace("Rule 1", "Rule 2")):
                self.assertNotEqual(original, automatic.guide_digest(name, bad))
            for bad in (changed.replace("01-02", "13-02"), changed.replace("01-02", "01-03", 1)):
                with self.assertRaises(ConfigError):
                    automatic.guide_digest(name, bad)

    def test_exact_expired_selection_only(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        vault = root/"vault"
        vault.mkdir()
        state = dict(id="s", discovery=True, periodic=True, deadline=3, target="catalogue/example",
                     start=1, discoveryTurn="t", discoveryCost=5, closed=False, tasks={},
                     revision="a"*40, strategy="quick-wins", mode="focused", archiveBinding=dict(id=2),
                     meter=dict(turn="t", seen=["t"], charged=5, cached=2, measured=True, overrun=False,
                                status="completed", total=dict(input=6, cached=2, output=1),
                                base=dict(input=0, cached=0, output=0)))
        record = dict(request="r", status="running", inFlight=True, deadline=4, session="s")
        def put(file, table, key, value):
            with closing(sqlite3.connect(vault/file)) as db, db:
                db.execute(f"CREATE TABLE IF NOT EXISTS {table}(id TEXT PRIMARY KEY,data BLOB)")
                db.execute(f"INSERT OR REPLACE INTO {table} VALUES (?,?)", (key, canonical(value)))
        put("campaigns.sqlite", "campaigns", "r", record)
        for bad in (dict(deadline=time()+100), dict(tasks=dict(worker={})), dict(discoveryTurn="other"),
                    dict(discoveryCost=1), dict(meter=dict(state["meter"], status="open"))):
            put("sessions.sqlite", "research_sessions", "s", dict(state, **bad))
            with self.assertRaises(ConfigError):
                campaign.recover_discovery(root, "r", "s", apply=True)
        put("sessions.sqlite", "research_sessions", "s", state)
        with self.assertRaises(ConfigError):
            campaign.recover_discovery(root, "wrong", "s", apply=True)
        self.assertFalse(campaign.recover_discovery(root, "r", "s")["applied"])
        self.assertEqual(onboarding.last(root), state)
        with patch("lts_research.memory.shared.remote", side_effect=AssertionError):
            campaign.recover_discovery(root, "r", "s", apply=True)
        self.assertIsNone(campaign.status(root)["remaining"])
        self.assertEqual(campaign.status(root)["interrupted"]["gross"], 7)
        self.assertIsNone(onboarding.last(root)["closing"])
        self.assertIn("archiveKey", onboarding.last(root))
        self.assertEqual(campaign.recent_targets(root, time()), {"catalogue/example"})
        with self.assertRaises(ConfigError):
            campaign.recover_discovery(root, "r", "s", apply=True)


class Verification(unittest.TestCase):
    def setUp(self):
        self.access = resolve_profile(TEMPLATES["profile"]["deep-research"])
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.root/"workspace").mkdir()
        (self.root/"vault").mkdir()
        self.blob = "c"*40
        self.item = dict(session="s", pr=SCOPE.pr, head=SCOPE.head, path=SCOPE.path, blob=self.blob,
                         submitted=True, wiki="closed", desk="released", stage="monitor")
        sender = automatic.DeliverySession(self.root, {})
        sender.sid = "s"
        sender.save(**self.item)
        self.pr = dict(number=SCOPE.pr, base=dict(sha="b"*40, repo=dict(full_name=UPSTREAM), ref="main"),
                       head=dict(sha=SCOPE.head), changed_files=1, state="open", merged=False)
        self.calls = []
        self.runs = []

    def get(self, path):
        self.calls.append(path)
        if path.startswith("actions/workflows/"):
            return canonical(dict(total_count=len(self.runs), workflow_runs=self.runs))
        if path.startswith("contents/"):
            return canonical(dict(type="file", sha=self.blob, path=SCOPE.path))
        if path == "actions/artifacts/2/zip":
            return self.raw
        if path == "actions/runs/1/artifacts?name=verdict":
            return canonical(dict(total_count=1, artifacts=[self.info]))
        if path == "actions/runs/1":
            return canonical(self.runs[0])
        return canonical({"pulls/123": self.pr, "pulls/123/files": [
            dict(status="added", filename=SCOPE.path, sha=self.blob)]}[path])

    def artifact(self, row, pr=123, conclusion="failure"):
        self.runs = [dict(id=1, run_attempt=1, display_title="check-proof #123", event="pull_request",
                          repository=dict(full_name=UPSTREAM), head_sha=SCOPE.head, workflow_id=430825582,
                          path=".github/workflows/check-proof.yml", status="completed", conclusion=conclusion,
                          run_started_at="2026-01-01", updated_at="2026-01-03")]
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("pr.txt", str(pr))
            z.writestr("verdict.json", canonical(row))
        self.raw = buf.getvalue()
        self.info = dict(name="verdict", id=2, expired=False, workflow_run=dict(id=1, head_sha=SCOPE.head),
                         created_at="2026-01-02", size_in_bytes=len(self.raw), digest="sha256:"+digest(self.raw))

    def test_precise_negative_only(self):
        for row, expected in [(dict(verdict="rejected", reason="already proved: "+SCOPE.path), "rejected"),
                              (dict(verdict="rejected", reason="proofs/other.lean"), "unconfirmed"),
                              (dict(verdict="rejected", reason="time limit"), "timed_out"),
                              (dict(verdict="accepted", reason="passed"), "unconfirmed"),
                              (dict(verdict="rejected", reason="bad", batch=True), "unconfirmed")]:
            self.artifact(row)
            event, _ = GitHub(self.access, SCOPE, 1, 1, self.get).poll()
            self.assertEqual(interpret(event, SCOPE.path)[0], expected)
        self.artifact(dict(verdict="rejected", reason="bad"), pr=9)
        with self.assertRaises(ConfigError):
            GitHub(self.access, SCOPE, 1, 1, self.get).poll()

    def refresh(self, now):
        followup.refresh(self.root, self.access, get=self.get, clock=lambda: now)
        return followup.saved(self.root)[0]["result"]

    def test_deferred_check_and_repair(self):
        # A continuous campaign is a research command. Actual verdict reads
        # must be background without replacing the command's scope identity.
        original=network.Scope("a"*32,"observe","research",network.Coordinator(None),"b"*24)
        token=network.ACTIVE.set(original)
        observed=[]
        get=self.get
        def tagged(path):
            observed.append(network.ACTIVE.get())
            return get(path)
        try:
            with patch.object(self,"get",tagged):
                self.assertEqual(self.refresh(1)["proof"], "unconfirmed")
            self.assertIs(network.ACTIVE.get(),original)
        finally:
            network.ACTIVE.reset(token)
        self.assertTrue(observed)
        self.assertTrue(all(s.purpose=="background" and s.id==original.id and s.project==original.project
                            and s.coordinator is original.coordinator and s.authorize is original.authorize for s in observed))
        before = len(self.calls)
        self.refresh(5)
        self.assertEqual(len(self.calls), before)
        self.artifact(dict(verdict="rejected", reason="type mismatch"))
        result = self.refresh(16)
        self.assertEqual(result["proof"], "rejected")
        self.assertIn("same PR", result["nextAction"])
        self.assertIsNone(result["points"])
        self.pr["head"]["sha"] = "a"*39+"b"
        self.assertEqual(self.refresh(31)["proof"], "unconfirmed")
        self.assertEqual(followup.saved(self.root)[0]["lastVerdict"]["result"]["proof"], "rejected")
        self.assertEqual(automatic.status(self.root), [self.item])

    def test_no_run_startup_failure_and_pathless_fault(self):
        self.assertIn("No matching run", self.refresh(1)["nextAction"])
        self.artifact(dict(verdict="fault", reason="checker produced no verdict"))
        self.runs[0]["conclusion"] = "startup_failure"
        self.assertEqual(self.refresh(16)["proof"], "infrastructure")
        self.runs[0]["conclusion"] = "failure"
        result = self.refresh(31)
        self.assertEqual(result["proof"], "checker_fault")
        self.assertIn("Do not push", result["nextAction"])
        self.assertNotIn("lastVerdict", followup.saved(self.root)[0])
        self.artifact(dict(verdict="fault", reason="proofs/other.lean"))
        self.assertEqual(self.refresh(46)["proof"], "unconfirmed")

    def test_merge_without_checker(self):
        self.pr.update(merged=True, state="closed", merge_commit_sha="d"*40)
        result = self.refresh(1)
        self.assertEqual((result["landing"], result["proof"], result["credit"]), ("exact", "unconfirmed", None))
        self.artifact(dict(verdict="accepted", path=SCOPE.path), conclusion="success")
        self.assertEqual(self.refresh(16)["proof"], "accepted")
        self.assertIsNone(followup.saved(self.root)[0]["nextRead"])

    def test_disabled_and_async(self):
        with self.assertRaises(ConfigError):
            followup.refresh(self.root, dict(self.access, network=False), get=self.get)
        self.assertFalse(self.calls)
        started, release = Event(), Event()
        def wait(*args, **kwargs):
            started.set()
            release.wait(2)
        with patch.object(followup, "refresh", wait):
            with followup.background(self.root, time()+30, False) as notify:
                notify()
            self.assertFalse(started.is_set())
            with followup.background(self.root, time()+30, True) as notify:
                notify()
                self.assertTrue(started.wait(1))
                self.assertFalse(release.is_set())
                release.set()

    def test_explicit_site_receipt(self):
        row = dict(seq=1, path=SCOPE.path, status="completed", sha256="a"*64, verdict="accepted")
        data = dict(ok=True, mode="live", submission="demo", receipts=[row])
        def read(payload):
            return site_evidence.inspect(self.access, "demo", 1, SCOPE.path, "a"*64, get=lambda p: canonical(payload))
        self.assertEqual(read(data)["verdict"], "accepted")
        for patch_data in (dict(mode="shadow"), dict(submission="other"), dict(receipts=[row, row]),
                           dict(receipts=[dict(row, sha256="b"*64)]), dict(receipts=[dict(row, status="landed")])):
            self.assertEqual(read(dict(data, **patch_data))["verdict"], "unconfirmed")
