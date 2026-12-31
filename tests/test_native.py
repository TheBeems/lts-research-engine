from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lts_research.config import ConfigError, MODELS, fingerprint
from lts_research.ledger import canonical
from lts_research.native import install
from lts_research.project import initialize, settings
from lts_research.research.sessions import transition
from lts_research.store import Store
from lts_research.evaluation.target_fixture import demo


class Native(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"project"
        initialize(self.root, True)
        self.db = Store(settings(self.root))
        self.addCleanup(self.db.__exit__)
        self.team = self.db.get("team", "balanced")["settings"]
        self.snapshot = self.root/"workspace/pinned.json"
        self.snapshot.write_bytes(canonical(dict(snapshot=demo(), sha256=fingerprint(demo()))))
        from lts_research.lts.verification import UPSTREAM
        self.inventory = dict(repository=UPSTREAM, revision=demo()["revision"], snapshot=fingerprint(demo()),
                              target="catalogue/alpha", path="proofs/alpha.lean", mainPresent=False,
                              coverage=dict(open=True, closed=True, merged=True, batches=True), total=0, pulls=[])
        self.screen = self.root/"workspace/inventory.json"
        self.screen.write_bytes(canonical(self.inventory))
        self.now = 100
        self.host = dict(models={k: list(v) for k, v in MODELS.items()}, limit=3, thread="lead-1",
                         model=self.team["lead"]["model"], effort=self.team["lead"]["reasoningEffort"], isolated=True, cancellation=True,
                         extraCreditsDisabled=True)
        self.start = dict(host=self.host, inventory=str(self.screen), snapshot=str(self.snapshot), target="catalogue/alpha", seconds=600,
                          tokens=65000, leadTokens=2000, balance=75, reserve=35, limit=4, authorized=True)
        self.usage = dict(input=250, cached=50, output=100)

    def call(self, action, **request):
        return transition(self.db, self.root, action, request, lambda: self.now)

    def test_private_archive_survives_offline_close(self):
        from unittest.mock import patch
        from lts_research.memory.archive_cli import pending
        cfg = dict(repo="example/lts-research-vault", id=7, autoPR=True)
        (self.root/".lts/shared.json").write_bytes(canonical(cfg))
        install(self.root, self.team)
        with patch("lts_research.memory.shared.Remote", side_effect=ConfigError("offline")):
            started = self.call("start", **self.start)
            self.assertEqual(started["shared"]["status"], "unavailable")
            closed = self.call("close", session=started["session"], usage=self.usage, balance=55)
        self.assertEqual(closed, self.call("status"))
        self.assertTrue(closed["closed"])
        self.assertEqual(pending(self.root, cfg), [dict(key=closed["archiveKey"], receipt=None)])
        self.assertEqual(pending(self.root, dict(cfg, id=8)), [])

    def test_automatic_round_merge_at_close_and_persisted_verification(self):
        from unittest.mock import patch
        from tests.test_archive_merge import AUTO, Vault
        (self.root/".lts/shared.json").write_bytes(canonical(AUTO))
        install(self.root, self.team)
        source = Vault()
        with patch("lts_research.memory.shared.Remote", return_value=source):
            started = self.call("start", **self.start)
            closed = self.call("close", session=started["session"], usage=self.usage, balance=55)
        self.assertEqual(closed, self.call("status"))
        self.assertTrue(closed["archiveReceipt"]["verified"])
        self.assertEqual(source.puts, 1)

    def test_private_merge_conflict_preserves_closed_session_and_proposal(self):
        from unittest.mock import patch
        from tests.test_archive_merge import AUTO, Vault
        (self.root/".lts/shared.json").write_bytes(canonical(AUTO))
        install(self.root, self.team)
        source = Vault()
        source.conflict = True
        with patch("lts_research.memory.shared.Remote", return_value=source):
            started = self.call("start", **self.start)
            closed = self.call("close", session=started["session"], usage=self.usage, balance=55)
        self.assertTrue(closed["closed"])
        self.assertIn("archiveAttention", closed)
        self.assertEqual(self.call("status")["archiveReceipt"]["status"], "proposed")

    def begin(self):
        install(self.root, self.team)
        state = self.call("start", **self.start)
        self.assertEqual(state["limit"], 3)
        self.sid = state["session"]
        self.task = dict(session=self.sid, role="reducer", question="Find first gap", tokens=500, seconds=50,
                         balance=64, snapshot=str(self.snapshot))

    def worker(self, **changes):
        envelope = self.call("reserve", **(self.task | changes))
        task = envelope["task"]
        self.call("started", session=self.sid, task=task, model=envelope["expectedModel"],
                  effort=envelope["expectedEffort"], thread=task+"-agent", isolated=True, balance=60)
        return task

    def finish(self, task, **changes):
        req = dict(session=self.sid, task=task, terminated=True,
                   status="ok", result="first gap", usage=self.usage)
        return self.call("finish", **(req | changes))

    def test_attested_unused_releases_only_that_hold(self):
        self.begin()
        key = self.worker()
        ticket = self.call("reserve", **(self.task | dict(role="wiki_scout", question="Find sources")))
        req = dict(session=self.sid, task=key, thread=key+"-agent", terminated=True,
                   drained=True, neverDispatched=True)
        for change in (dict(terminated=False), dict(drained=1), dict(neverDispatched=False),
                       dict(thread=None), dict(thread="other")):
            with self.assertRaises(ConfigError):
                self.call("unused", **(req | change))
        released = self.call("unused", **req)
        self.assertEqual(released["heldByReason"]["reserved"], ticket["reserved"])
        self.assertTrue(released["tasks"][key]["neverDispatched"])
        with self.assertRaises(ConfigError):
            self.call("unused", **req)
        self.call("unused", **(req | dict(task=ticket["task"], thread=None)))
        closed = self.call("close", session=self.sid, usage=self.usage, balance=35)
        self.assertEqual((closed["held"], closed["tokens"]), (0, 300))
        self.assertEqual(closed["coverage"]["missingFinal"], 0)

    def test_no_inference_from_missing_or_incomplete_events(self):
        from tests.test_meter import event, totals
        self.begin()
        key = self.worker()
        self.finish(key, status="cancelled", usage=None)
        status = self.call("status")
        self.assertEqual(status["heldByReason"]["missingUsage"], 13000)
        self.assertIsNone(status["tokens"])
        self.call("reconcile", session=self.sid, task=key, usage=self.usage)
        second = self.worker()
        self.call("meter", session=self.sid, event=event(second+"-agent", "t", "start", totals(0, 0)))
        with self.assertRaises(ConfigError):
            self.call("unused", session=self.sid, task=second, thread=second+"-agent",
                      terminated=True, drained=True, neverDispatched=True)

    def test_setup_idempotent_and_non_destructive(self):
        self.assertFalse(install(self.root, self.team, preview=True)["applied"])
        self.assertFalse((self.root/".codex").exists())
        self.assertTrue(install(self.root, self.team)["applied"])
        self.assertFalse(install(self.root, self.team)["applied"])
        file = self.root/".codex/config.toml"
        file.write_text("custom")
        with self.assertRaises(ConfigError):
            install(self.root, self.team)
        self.assertEqual(file.read_text(), "custom")

    def test_real_host_evidence_required(self):
        install(self.root, self.team)
        other = next(e for e in ("max", "high", "medium", "low") if e != self.host["effort"])
        for host in [dict(models={}), dict(isolated=False), dict(effort=other),
                     dict(cancellation=False), dict(extraCreditsDisabled=False)]:
            with self.assertRaises(ConfigError):
                self.call("start", **(self.start | dict(host=self.host | host)))
        self.host["models"].pop(self.team["specialists"]["wiki_scout"]["model"])
        self.begin()
        with self.assertRaises(ConfigError):
            self.worker(role="wiki_scout")

    def test_capacity_review_and_settlement(self):
        self.begin()
        one = self.worker()
        two = self.worker(role="wiki_scout", question="Find prior result")
        with self.assertRaises(ConfigError):
            self.worker(role="search_engineer", question="Bound search")
        self.finish(one)
        self.finish(two)
        with self.assertRaises(ConfigError):
            self.finish(two)
        review = self.call("reserve", **(self.task | dict(role="proof_reviewer",
                           question="PRIVATE DRAFT", after=[one])))
        self.assertNotIn("PRIVATE", review["message"])
        self.assertEqual(review["fork_turns"], "none")
        with self.assertRaises(ConfigError):
            self.worker(question="Another assignment")
        self.finish(review["task"], status="cancelled")
        state = self.call("close", session=self.sid, usage=self.usage, balance=55)
        self.assertEqual(state["tokens"], 1200)
        self.assertEqual(state["held"], 0)
        self.assertEqual(state["cached"], 200)
        self.assertIsNone(state["official"])
        self.assertEqual(state["independentReview"], "pending")

    def test_missing_cost_and_late_work(self):
        self.begin()
        for bad in (dict(tokens=31001), dict(seconds=421), dict(balance=35), dict(after=["missing"])):
            with self.assertRaises(ConfigError):
                self.worker(**bad)
        key = self.worker()
        self.now += 60
        state = self.finish(key, usage=None)
        self.assertEqual(state["tasks"][key]["status"], "quarantined")
        self.assertIsNone(state["tokens"])
        with self.assertRaises(ConfigError):
            self.worker(question="New route")

    def test_changed_selection_and_termination(self):
        self.begin()
        key = self.worker()
        with self.assertRaises(ConfigError):
            self.finish(key, terminated=False)
        self.db.bind({"researchMode": "quick"}, action="select")
        with self.assertRaises(ConfigError):
            self.worker(question="Another question")
        state = self.finish(key)
        self.assertEqual(state["tasks"][key]["status"], "quarantined")

    def test_reservation_survives_restart_and_pins_input(self):
        self.begin()
        self.snapshot.write_bytes(b"{}")
        with self.assertRaises(ConfigError):
            self.worker()
        self.snapshot.write_bytes(canonical(dict(snapshot=demo(), sha256=fingerprint(demo()))))
        ticket = self.call("reserve", **self.task)
        with Store(settings(self.root)) as other:
            self.assertIn(ticket["task"], transition(other, self.root, "status", {})["tasks"])
            with self.assertRaises(ConfigError):
                transition(other, self.root, "reserve", self.task, lambda: 101)
        with self.assertRaises(ConfigError):
            self.call("started", session=self.sid, task=ticket["task"], model="wrong", effort="low",
                      thread="new", isolated=True, balance=65)
        self.finish(ticket["task"], status="cancelled", usage=None)
        with self.assertRaises(ConfigError):
            self.worker()

    def test_overrun_blocks_work_and_never_approves_a_result(self):
        self.begin()
        key = self.worker()
        state = self.finish(key, usage=dict(input=12900, cached=0, output=101))
        self.assertTrue(state["overrun"])
        self.assertEqual(state["tasks"][key]["status"], "quarantined")
        with self.assertRaises(ConfigError):
            self.worker(question="Alternative")

    def test_storage_policy_precedes_persistence(self):
        install(self.root, self.team)
        settings = self.db.get("profile", "deep-research")["settings"]
        disabled = self.db.save("profile", dict(settings, name="No history", storage="none", learning="off"))
        for profile in (disabled["id"], "quick-research"):
            self.db.bind({"profileId": profile}, action="select")
            with self.assertRaisesRegex(ConfigError, "writable"):
                self.call("start", **self.start)
            self.assertFalse((self.root/"vault/sessions.sqlite").exists())

    def test_delayed_usage_reconciles_once(self):
        self.begin()
        key = self.worker()
        self.finish(key, usage=None)
        request = dict(session=self.sid, task=key, usage=self.usage)
        state = self.call("reconcile", **request)
        self.assertEqual(state["known"], 300)
        with self.assertRaises(ConfigError):
            self.call("reconcile", **request)
        other = self.worker(question="Another route")
        self.finish(other, usage=None)
        state = self.call("reconcile", session=self.sid, task=other, usage=dict(input=13101, cached=0, output=0))
        self.assertEqual(state["tasks"][other]["status"], "quarantined")
