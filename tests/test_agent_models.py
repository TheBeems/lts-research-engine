"""Synthetic Codex metadata only. No actual sessions, agents or network."""
from argparse import Namespace
from datetime import datetime
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research import agent_models as models, chat, native, observer_store, onboarding, shared
from lts_research.config import ConfigError
from lts_research.ledger import canonical
from tests.test_archive_merge import AUTO, Vault
from tests.test_chat import ACCESS, TRY

PARENT = "018f1000-0000-7000-8000-000000000001"
CHILD = "018f1000-0000-7000-8000-000000000002"
STAMP = "2025-01-01T00:00:00.000Z"
SINCE = 1735689600000


class Models(TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.home/"project"
        self.enterContext(patch.dict(os.environ, CODEX_HOME=str(self.home), CODEX_THREAD_ID=PARENT))
        onboarding.install(self.root, {})
        self.team = chat.execute(Namespace(project=self.root, action="status"))["team"]
        self.selected = models.roster(self.root, self.team)
        self.write(PARENT, "lead")
        self.path = self.write(CHILD, "wiki_scout")
        self.ref = dict(id=CHILD, since=SINCE)
        self.cfg = dict(AUTO, researchNotes=True)
        (self.root/".lts/shared.json").write_bytes(canonical(self.cfg))

    def write(self, thread, role, parent=PARENT):
        day = datetime.fromtimestamp(int(thread.replace("-", "")[:12], 16)/1000)
        path = self.home/f"sessions/{day:%Y/%m/%d}/rollout-example-{thread}.jsonl"
        path.parent.mkdir(exist_ok=True, parents=True)
        origin = dict(parent_thread_id=parent, agent_path="/root/"+role)
        source = dict(subagent=dict(thread_spawn=origin))
        meta = dict(type="session_meta", payload=dict(id=thread, source=source))
        path.write_bytes(canonical(meta)+b"\n")
        self.turn(path, self.selected[role])
        return path

    def turn(self, path, pair):
        event = dict(timestamp=STAMP, type="turn_context",
                     payload=dict(model=pair["model"], effort=pair["reasoningEffort"]))
        with path.open("ab") as f:
            f.write(canonical(event)+b'\n{"type":"response_item","payload":"private fixture"}\n')

    def record(self, action, obj, **options):
        args = Namespace(round="20000101-test", number=1, action=action, **options)
        with patch("sys.stdin", Namespace(buffer=BytesIO(canonical(obj)))):
            return chat.update(self.root, args, ACCESS, self.team)

    def test_explicit_handoff_from_live_team_and_exact_files(self):
        plan = chat.execute(Namespace(project=self.root, action="models", check=None))
        self.assertEqual(plan["lead"]["status"], "matched")
        self.assertEqual(len(plan["agents"]), 5)
        for role, spec in self.team["specialists"].items():
            self.assertEqual(plan["agents"][role]["spawn"],
                             dict(task_name=role, fork_turns="none", model=spec["model"],
                                  reasoning_effort=spec["reasoningEffort"]))
        self.assertEqual(plan["agents"]["observer"]["spawn"]["reasoning_effort"], "medium")
        self.team["specialists"]["wiki_scout"]["reasoningEffort"] = "high"
        with self.assertRaises(ConfigError):
            models.command(self.root, self.team, None)
        file = plan["agents"]["wiki_scout"]["roleFile"]
        (self.root/file).write_bytes(native.files_for(self.team)[file].encode())
        changed = models.command(self.root, self.team, None)
        self.assertEqual(changed["agents"]["wiki_scout"]["spawn"]["reasoning_effort"], "high")

    def test_turn_verification_never_uses_wrong_role_parent_stale_or_incomplete_log(self):
        def check(role="wiki_scout", ref=None):
            return models.verify(self.selected, role, ref or self.ref)["status"]
        self.assertEqual(check(), "matched")
        self.assertEqual(check("reducer"), "unverified")
        self.assertEqual(check(ref=dict(self.ref, since=SINCE+1)), "unverified")
        self.assertEqual(check(ref=dict(self.ref, id="../outside")), "unverified")
        self.turn(self.path, dict(self.selected["wiki_scout"], reasoningEffort="high"))
        self.assertEqual(check(), "mismatch")
        with self.path.open("ab") as stream:
            stream.write(b'{"type":"turn_context"')
        self.assertEqual(check(), "unverified")
        self.write(CHILD, "wiki_scout", parent=CHILD)
        self.assertEqual(check(), "unverified")
        self.path.unlink()
        self.assertEqual(check(), "unverified")

    def test_visible_mismatch_and_sanitized_archive_replay(self):
        self.turn(self.path, self.selected["lead"])
        result = models.command(self.root, self.team, [["wiki_scout", CHILD, str(SINCE)]])
        self.assertEqual(result["attention"], ["wiki_scout"])
        roles = dict(lead=dict(effect="pivot"), wiki_scout=dict(effect="relevant", seconds=8))
        obj = dict(TRY, observation=dict(roles=roles), threads=dict(wiki_scout=self.ref))
        report = self.record("record", obj)
        self.assertEqual(report["models"]["wiki_scout"]["status"], "mismatch")
        self.assertFalse(report["measurement"]["usable"])
        self.assertFalse(observer_store.status(self.root, "evolve")["recent"])
        self.write(CHILD, "observer")
        note = dict(worked="A", loss="B", next="C", open="D")
        reflect = self.record("reflect", note, observer=[CHILD, str(SINCE)])
        self.assertFalse(reflect["attention"])
        source = Vault()
        with patch.object(shared, "remote", return_value=source):
            self.record("close", None, archive=True)
        summary = chat.execute(Namespace(project=self.root, action="summary", round="20000101-test"))
        scout, = [row for row in summary["models"] if row["role"] == "wiki_scout"]
        self.assertEqual((scout["model"], scout["reasoningEffort"], scout["seconds"]),
                         ("gpt-6.3-astra", "high", 8))
        self.assertEqual(scout["expectedEffort"], "medium")
        self.assertEqual(summary["observerModel"]["status"], "matched")
        directory = self.root/"vault/chat"
        content = b"".join(p.read_bytes() for p in directory.iterdir()) + b"".join(source.blobs.values())
        for marker in (PARENT, CHILD, "private fixture"):
            self.assertNotIn(marker.encode(), content)
        self.assertIn(b"mismatch", content)
        file, = directory.glob("*.json")
        file.rename(file.with_suffix(".backup"))
        restored = chat.statistics(self.root, ACCESS)
        self.assertEqual(restored["models"], summary["models"])
        self.assertEqual(sum(restored["observerModels"].values()), 1)

    def test_missing_reference_and_forged_runtime(self):
        roles = dict(wiki_scout=dict(effect="duplicate"))
        obj = dict(TRY, observation=dict(roles=roles))
        roles["wiki_scout"]["runtime"] = models.verify(self.selected, "wiki_scout", self.ref)
        with self.assertRaises(ConfigError):
            self.record("record", obj)
        del roles["wiki_scout"]["runtime"]
        result = self.record("record", obj)
        self.assertEqual(result["attention"], ["wiki_scout"])
        self.assertFalse(result["measurement"]["usable"])
        self.assertIsNone(result["models"]["wiki_scout"]["actual"]["model"])

    def test_off_does_not_read_logs_or_persist_references(self):
        args = Namespace(action="record", round="20000101-test", number=1)
        obj = dict(TRY, observation=dict(roles=dict(wiki_scout=dict(effect="unknown"))),
                   threads=dict(wiki_scout=self.ref))
        with patch("sys.stdin", Namespace(buffer=BytesIO(canonical(obj)))), patch.object(
                models, "session", side_effect=AssertionError):
            chat.update(self.root, args, dict(ACCESS, learning="off"), self.team)
        item = json.loads((self.root/"vault/chat/20000101-test.json").read_bytes())["items"][0]
        self.assertNotIn("threads", item)
        self.assertNotIn("observation", item)
