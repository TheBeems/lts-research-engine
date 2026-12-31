"""Exercise the Dot protocol through the CLI with a simulated coordinator."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from lts_research.research import dot_mode
from lts_research import onboarding, project
from lts_research.cli import main
from lts_research.ledger import canonical
from lts_research.evaluation.rehearsal import packet
from lts_research.config import ConfigError, parse


class DotMode(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve() / "trial"
        onboarding.install(self.root, {})
        with redirect_stdout(StringIO()):
            for action in ("preview", "select"):
                self.assertEqual(main(["--project", str(self.root), "run", action,
                                       "--strategy", "quick-wins"]), 0)
        self.packet = packet()
        self.write_packet()
        self.start_args = ("--screened-target", "catalogue/alpha", "--screened-target", "catalogue/beta")
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("Dot commands never launch a model")))

    def write_packet(self):
        (self.root / "workspace/current.json").write_bytes(canonical(self.packet))

    def cli(self, *args, expected=0):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(main(["--project", str(self.root), "dot", *args]), expected, err.getvalue())
        return parse(out.getvalue()) if expected == 0 else err.getvalue()

    def test_shared_handoff_never_restarts_work(self):
        """LTS risk: host transfer creates duplicate workers or resets a deadline."""
        from time import monotonic
        now, tick = time(), monotonic()
        base = dict(target="sample", closed=False, deadline=now+120)
        dot = dict(base, session="s", started=now, tick=tick, tickDeadline=tick+120, workers={})
        managed = dict(base, id="s", start=now, tasks={})
        for local, trial in ((managed, None), (None, dot)):
            with patch.object(onboarding, "last", return_value=local), patch.object(dot_mode, "last", return_value=trial):
                def decision():
                    row = onboarding.handoff(self.root)
                    self.assertEqual(row["ownership"], "unknown")
                    return row["nextAction"]
                self.assertEqual(decision(), "verify-existing-assignment")
                managed["tasks"]["t"] = dict(status="reserved")
                dot["workers"]["t"] = dict(outcome=None)
                self.assertEqual(decision(), "reconcile-workers")
                (local or trial)["deadline"] = now
                self.assertEqual(decision(), "stop-and-reconcile")
                managed["tasks"].clear()
                dot["workers"].clear()
        (self.root/".lts/STOP").touch()
        self.assertEqual(onboarding.handoff(self.root)["nextAction"], "stop-and-reconcile")

    def test_lifecycle_and_no_measurement_invented(self):
        plan = self.cli("plan", *self.start_args)
        self.assertEqual(plan["target"], "catalogue/alpha")
        self.assertFalse(plan["dispatch"])
        self.assertIsNone(self.cli("status")["session"])
        t = self.cli("open", *self.start_args, "--authorized")
        sid = t["session"]
        self.assertEqual(t["slots"], 4)
        self.assertLessEqual(t["deadline"] - t["started"], 900)
        res = self.cli("reserve", sid, "proof_reviewer")["reservation"]
        self.cli("bind", sid, res, "/root/dot_reviewer")
        opened, = onboarding.handoff(self.root)["openSessions"]
        self.assertEqual((opened["session"], opened["unresolved"]), (sid, [res]))
        self.cli("close", sid, "--outcome", "completed", expected=1)
        self.cli("finish", sid, res, "--worker", "/root/different", "--outcome", "completed",
                 "--observed-stopped", expected=1)
        self.cli("finish", sid, res, "--worker", "/root/dot_reviewer", "--outcome", "completed",
                 "--observed-stopped")
        result = self.cli("close", sid, "--outcome", "completed")
        self.assertTrue(result["closed"])
        self.assertIsNone(result["weeklyAllowance"])
        self.assertIsNone(result["tokenUsage"])
        self.assertFalse(result["publication"])
        onboarding.require_closed(self.root)

    def test_expired_work_remains_open_until_stopped(self):
        t = self.cli("open", *self.start_args, "--authorized")
        sid = t["session"]
        res = self.cli("reserve", sid, "wiki_scout")["reservation"]
        original = dot_mode.execute
        # Simulate coordinator reaching the deadline. The engine never claims it cancelled a worker.
        with patch.object(dot_mode, "execute", side_effect=lambda a: original(a, clock=lambda: t["deadline"])):
            self.assertTrue(self.cli("status")["stopRequired"])
            self.cli("reserve", sid, "reducer", expected=1)
            self.cli("close", sid, "--outcome", "stopped", expected=1)
            self.cli("bind", sid, res, "/root/late_worker")
            self.cli("finish", sid, res, "--worker", "/root/late_worker", "--outcome", "interrupted",
                     "--observed-stopped")
            self.assertTrue(self.cli("close", sid, "--outcome", "stopped")["closed"])

    def test_filters_out_active_desk_item(self):
        self.packet["desk"]["catalogue/alpha"]["matches"] = [123]
        self.write_packet()
        self.assertEqual(self.cli("plan", *self.start_args)["target"], "catalogue/beta")

    def test_can_neither_open_stale_evidence_nor_bypass_existing_cap(self):
        self.packet["observedAt"] = time() - 301
        self.write_packet()
        self.assertIn("stale", self.cli("open", *self.start_args, "--authorized", expected=1))
        self.packet["observedAt"] = time()
        self.write_packet()
        self.cli("open", *self.start_args, "--authorized", "--seconds", "901", expected=1)
        policy = onboarding.policy(self.root)
        onboarding.save(self.root, policy | dict(tokens=80000))
        self.assertIn("token cap", self.cli("open", *self.start_args, "--authorized", expected=1))

    def test_rejects_concurrent_round_and_stop_signal(self):
        t = self.cli("open", *self.start_args, "--authorized")
        self.cli("open", *self.start_args, "--authorized", expected=1)
        with self.assertRaisesRegex(ConfigError, "open Dot trial"):
            onboarding.require_closed(self.root)
        (self.root / ".lts/STOP").touch()
        self.assertTrue(self.cli("status")["stopRequired"])
        self.cli("reserve", t["session"], "wiki_scout", expected=1)
        self.cli("close", t["session"], "--outcome", "stopped")
