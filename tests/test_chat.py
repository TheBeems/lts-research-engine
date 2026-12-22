"""Synthetic native sessions only. No assignment, external services or agents."""
from argparse import Namespace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research import chat, native, onboarding, project, research_notes, shared
from lts_research.config import ConfigError
from lts_research.cli import main
from lts_research.ledger import canonical
from lts_research.store import Store
from tests.test_archive_merge import AUTO, Vault

ACCESS = dict(storage="vault", learning="observe")
SKIP = dict(route="level-warmup", kind="known", target="a", topic="parity", source="book", lemma=None,
            seconds=5, tokens=None, stage="skip", reason="missing source")
TRY = dict(SKIP, target="b", stage="submitted", reason="reviewed", lemma=True, tokens=21,
           revision="a"*40, receipt="official PR 12",
           report=dict(summary=dict(approach="parity", finding="even", gap="pending review",
                                    next="check verdict", lemmas="Nat.even"), work=dict(lead="Test both residues.")))


class Chat(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()/"test"
        self.root.mkdir()
        (self.root/"vault").mkdir()
        (self.root/".lts").mkdir()
        self.cfg = dict(AUTO, researchNotes=True)
        (self.root/".lts/shared.json").write_bytes(canonical(self.cfg))

    def call(self, action, number=1, item=None, access=ACCESS, **kwargs):
        cmd = Namespace(action=action, round="20000101-abc", number=number, **kwargs)
        with patch("sys.stdin", Namespace(buffer=BytesIO(canonical(item)))):
            return chat.update(self.root, cmd, access)

    def test_one_pr_searchable_reports_and_replay(self):
        source = Vault()
        with patch.object(shared, "remote", return_value=source):
            self.call("record", 1, SKIP)
            self.call("record", 2, TRY)
            self.call("record", 3, dict(TRY, target="c"))
            self.assertEqual(source.proposals, 0)
            for _ in range(2):
                self.assertTrue(self.call("close", archive=True)["archive"]["verified"])
            self.assertEqual((source.proposals, source.puts), (1, 1))
            notes = research_notes.recall(self.root, ACCESS, "b", full=True)
            self.assertEqual(notes[0]["work"], TRY["report"]["work"])
            self.call("outcome", 2, verdict="merged", evidence="upstream PR 12")
            self.call("close", archive=True)
            self.assertEqual(source.proposals, 1)
        summary = chat.statistics(self.root, ACCESS)
        stats = summary["route"]["level-warmup"]
        self.assertEqual(stats["outcomes"], {"merged": 1, "pending": 1})
        self.assertEqual((stats["unknownUsage"], stats["measuredTokens"]), (1, 42))
        self.assertEqual(summary["lemma"]["True"]["assignments"], 2)
        self.assertEqual((stats["attempts"], stats["skippedSeconds"], stats["skippedUnknownUsage"]), (2, 5, 1))
        self.assertEqual(stats["skipReasons"], {"missing source": 1})
        self.assertEqual(len(list((self.root/"vault/chat").glob("*.md"))), 1)

    def test_off_and_archive_permissions(self):
        off = dict(ACCESS, learning="off")
        self.call("record", 1, SKIP, off)
        self.call("close", access=off, archive=False)
        self.assertFalse(list((self.root/"vault/chat").glob("*.md")))
        self.assertFalse(chat.statistics(self.root, ACCESS))
        (self.root/".lts/shared.json").write_bytes(canonical(dict(self.cfg, id=22)))
        with self.assertRaises(ConfigError):
            self.call("close", archive=True)

    def test_validation_distinct_recurrence_and_no_implicit_writes(self):
        for item in (dict(SKIP, reason="token=secret"), dict(SKIP, route="quick-wins"),
                     dict(SKIP, tokens=-1), dict(SKIP, report=TRY["report"]), dict(TRY, receipt="lease=abc")):
            with self.assertRaises(ConfigError):
                self.call("record", item=item)
        for i, target in enumerate(("a", "a", "b"), 1):
            self.call("record", i, dict(SKIP, target=target))
        self.assertFalse(chat.statistics(self.root, ACCESS)["kind"]["known"]["recurring"])
        with self.assertRaises(ConfigError):
            self.call("record", 3, SKIP)
        self.call("record", 4, dict(SKIP, target="c"))
        self.assertEqual(chat.statistics(self.root, ACCESS)["topic"]["parity"]["recurring"],
                         {"missing source": 3})

    def test_exact_migration_only_and_native_status(self):
        root = self.root/"project"
        onboarding.install(root, {})
        with Store(project.settings(root)) as db:
            team = db.get("team", db.bind({})["teamId"])["settings"]
        config = root/native.CONFIG
        old = native.files_for(team, previous=True)[native.CONFIG] + native.server_config().replace(
            '"full"]', '"solver"]\nenabled_tools = ["lts_find_problems"]')
        config.write_bytes((old+"# user edit\n").encode())
        self.assertIn(native.CONFIG, onboarding.migration_plan(root, {})[1])
        config.write_bytes(old.encode())
        other = self.root/"updated"
        self.assertTrue(onboarding.upgrade(root, other, {}, True)["applied"])
        with patch("subprocess.Popen", side_effect=AssertionError):
            status = chat.execute(Namespace(project=other, action="status"))
            self.assertEqual(main(["--project", str(other), "start", "--auto"]), 1)
        skill = (other/".agents/skills/lts-research/SKILL.md").read_text("utf8")
        for command in status["desk"].values():
            self.assertIn("| " + " ".join(command) + " |", skill)
        for tool in ("lts_status", "lts_problem_state", "lts_prior_art_check", "lts_wiki_dossier"):
            self.assertIn(tool, skill)
        self.assertTrue(status["mcpRegistered"])
        self.assertEqual(status["workflow"], "codex-chat")
        self.assertEqual(len(status["team"]["specialists"]), 4)
        self.assertEqual(list(status["desk"].values()), [["tools/oma.sh", "next", *args] for args in
            ([], ["--level", "warmup"], ["--kind", "step"], ["--kind", "formalize"],
             ["--kind", "open"], ["--kind", "warmup"])])
