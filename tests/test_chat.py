"""Synthetic native sessions only. No assignment, external services or agents."""
from argparse import Namespace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research import desk_observer, observer_store, chat, native, onboarding, project, research_notes, shared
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

    def test_empty_route_and_optional_reflection(self):
        self.call("empty", route="warmup", seconds=4)
        summary = chat.statistics(self.root, ACCESS)["route"]["warmup"]
        self.assertEqual((summary["requests"], summary["empty"], summary["assignments"]), (1, 1, 0))
        self.assertIsNone(summary["passedPerHour"])
        note = dict(worked="Check", loss="Empty queue", next="Test later", open="None")
        with self.assertRaises(ConfigError):
            self.call("reflect", item=dict(note, loss="token=secret"))
        self.call("reflect", item=note)
        source = Vault()
        with patch.object(shared, "remote", return_value=source):
            self.call("close", archive=True)
        diary, = (self.root/"vault/chat").glob("*.md")
        self.assertIn("Empty queue", diary.read_text("utf8"))
        self.assertIn(diary.read_bytes(), source.blobs.values())
        with self.assertRaises(ConfigError):
            self.call("empty", route="warmup", seconds=5)

    def test_diary_only_retry_requires_current_detail_permission(self):
        src = Vault()
        self.call("empty", route="step", seconds=3)
        with patch.object(shared, "remote", return_value=src), patch.object(
                shared, "submit_round", side_effect=OSError):
            with self.assertRaises(OSError):
                self.call("close", archive=True)
        entry, = chat.archive_cli.pending(self.root, self.cfg)
        (self.root/".lts/shared.json").write_bytes(canonical(AUTO))
        for cfg in (AUTO, self.cfg):
            with self.assertRaisesRegex(ConfigError, "Research notes disabled"):
                chat.archive_cli.pending(self.root, cfg, src, entry["key"])
        self.assertEqual(src.proposals, 0)

    def test_archive_roundtrip_dedup_off_and_delayed_official_evidence(self):
        source = Vault()
        obs = dict(roles=dict(lead=dict(effect="pivot", skill="lts-proof-progress", value="prevented-error"),
                              proof_reviewer=dict(effect="clean", seconds=10)), contribution="reduction")
        with patch.object(shared, "remote", return_value=source), patch.object(desk_observer, "context", return_value="scope"):
            self.call("record", 1, dict(SKIP, reason="Exact statement already in PR 1"))
            self.call("record", 2, dict(TRY, observation=obs))
            self.call("record", 3, dict(SKIP, observation=obs), dict(ACCESS, learning="off"))
            self.call("outcome", 2, verdict="pending", evidence="official check", lean="passed")
            self.call("close", archive=True)
            before = chat.statistics(self.root, ACCESS)
            self.assertEqual(before["coverage"]["overlap"], 1)
            self.assertEqual(before["total"]["assignments"], 2)
            self.assertEqual(before["total"]["duplicateSeconds"], 5)
            self.assertIsNone(before["total"]["points"])
            self.assertEqual(before["total"]["passedPerHour"], 360)
            self.assertEqual(before["skills"][0]["outcomes"], {"prevented-error": 1})
            self.assertIsNone(before["roles"][0]["tokens"])
            self.call("outcome", 2, verdict="merged", evidence="official credit", points=2, credit="awarded")
            self.call("close", archive=True)
            self.assertEqual(source.proposals, 1)
            self.assertEqual(chat.statistics(self.root, ACCESS)["total"]["points"], 2)
        file, = (self.root/"vault/chat").glob("*.json")
        file.rename(file.with_suffix(".backup"))
        after = chat.statistics(self.root, ACCESS)
        self.assertEqual(after["total"], before["total"])
        self.assertEqual(after["coverage"]["reports"], 1)
        self.assertEqual(after["coverage"]["importedRounds"], 1)
        self.assertFalse(chat.statistics(self.root, dict(ACCESS, learning="off")))
        with shared.cache(self.root, self.cfg, write=True) as db:
            db.execute("UPDATE records SET sha='wrong'")
        db.close()
        bad = chat.statistics(self.root, ACCESS)
        self.assertGreater(bad["coverage"]["invalid"], 0)
        self.assertEqual(bad["total"]["assignments"], 0)

    def test_trial_requires_distinct_roots_rounds_and_explicit_arms(self):
        root = self.root/"example"
        onboarding.install(root, {})
        access = dict(ACCESS, learning="evolve")
        skill = "lts-proof-progress"
        pair = dict(model="gpt-6.2-sol", reasoningEffort="high")
        runtime = dict(expected=pair, actual=pair, status="matched")
        roles = dict(lead=dict(effect="continue", skill=skill, value="neutral", runtime=runtime),
                     proof_reviewer=dict(effect="clean", runtime=runtime))
        obs = dict(roles=roles, signal="source-gap")
        def add(i, key, **extra):
            item = dict(TRY, target=f"sample{i}", observation=dict(obs, **extra))
            return desk_observer.record(root, access, key, i, item)
        def plan(i):
            return desk_observer.plan(root, access, "level-warmup", "known", f"sample{i}", skill)
        for i in range(5):
            add(i, "first")
        self.assertFalse(plan(5))
        self.assertEqual(len(observer_store.recommendations(root)["suggestions"]), 1)
        self.assertEqual(add(5, "second")["status"], "proposed")
        self.assertFalse(plan("1.R1"))
        self.assertFalse(desk_observer.plan(root, ACCESS, "level-warmup", "known", "sample6", skill))
        self.assertFalse(desk_observer.plan(root, access, "next", "known", "sample6", skill))
        with self.assertRaises(ConfigError):
            add(6, "second")
        self.assertIsNone(plan(6)["adjustment"])
        add(6, "second", trial=plan(6)["trial"])
        self.assertEqual(plan(7)["adjustment"]["role"], "lead")
        for i in range(7, 14):
            result = add(i, "second", trial=plan(i)["trial"])
        self.assertEqual(result["status"], "rejected")

    def test_exclude_unavailable_metrics_and_recover_from_observer_failure(self):
        with self.assertRaises(ConfigError):
            chat.validate(dict(TRY, observation=dict(roles={"lead": dict(effect="clean")})))
        with patch.object(desk_observer, "record", side_effect=OSError):
            item = dict(TRY, observation=dict(roles={}))
            self.assertIn("warning", self.call("record", item=item))
        self.assertEqual(chat.statistics(self.root, ACCESS)["total"]["assignments"], 1)

    def test_native_mcp_evidence_is_bounded_grouped_and_roundtrips(self):
        roles = dict(lead=dict(effect="pivot", skill="lefttosolve", value="helped"))
        signals = dict(index="stale", reviews="last_known", history="warning", team="split",
                       reuse="avoided-repeat", stall="watch", logged="automatic")
        obs = dict(roles=roles, mcp=signals)
        for bad in (dict(signals, raw="secret"), dict(signals, stall="verbatim notes")):
            with self.assertRaises(ConfigError):
                self.call("record", item=dict(TRY, observation=dict(obs, mcp=bad)))
        with self.assertRaises(ConfigError):
            chat.validate(dict(TRY, observation=dict(roles=dict(lead=dict(
                effect="stop", skill="external-text", value="helped")))))
        src = Vault()
        with patch.object(shared, "remote", return_value=src):
            self.call("record", 1, dict(TRY, observation=obs, tokens=None))
            self.call("record", 2, dict(TRY, target="b.R1", observation=obs, tokens=None))
            self.call("record", 3, dict(SKIP, observation=obs), dict(ACCESS, learning="off"))
            self.call("close", archive=True)
        data = chat.statistics(self.root, ACCESS)
        self.assertEqual(len(data["mcp"]), len(signals))
        self.assertEqual(data["skills"][0]["name"], "lefttosolve")
        for group in data["mcp"]:
            self.assertEqual(group["value"], signals[group["signal"]])
            self.assertEqual((group["count"], group["distinct"], group["tokens"]), (2, 1, None))
        file, = (self.root/"vault/chat").glob("*.json")
        self.assertIn("2 repeats avoided", file.with_suffix(".md").read_text("utf8"))
        file.rename(file.with_suffix(".backup"))
        self.assertEqual(chat.statistics(self.root, ACCESS)["mcp"], data["mcp"])
        self.assertEqual(desk_observer.breakdown([(SKIP, {})], [])["mcp"], [])

    def test_exact_full_migrates_to_core_and_preserves_customizations(self):
        root = self.root/"full"
        onboarding.install(root, {})
        config = root/native.CONFIG
        full = native.server_config().replace('"--packs", "core"', '"--role", "full"')
        original = config.read_bytes()+full.encode()
        config.write_bytes(original+b"# local edit\n")
        self.assertIn(native.CONFIG, onboarding.migration_plan(root, {})[1])
        config.write_bytes(original)
        dest = self.root/"core"
        self.assertTrue(onboarding.upgrade(root, dest, {}, True)["applied"])
        self.assertEqual(config.read_bytes(), original)
        self.assertIn('"--packs", "core"', (dest/native.CONFIG).read_text("utf8"))
        self.assertTrue(chat.execute(Namespace(project=dest, action="status"))["mcpRegistered"])
        skill = (dest/".agents/skills/lts-research/SKILL.md").read_text("utf8")
        for tool in ("lts_tools", "search_skills", "get_skill", "lts_load_pack", "lts_sync",
                     "lts_refresh_live", "lts_negative_space", "lts_stall_record", "lts_team_claim_lemma"):
            self.assertIn(tool, skill)

    def test_exact_migration_only_and_native_status(self):
        root = self.root/"project"
        onboarding.install(root, {})
        with Store(project.settings(root)) as db:
            team = db.get("team", db.bind({})["teamId"])["settings"]
        config = root/native.CONFIG
        old = native.files_for(team, previous=True)[native.CONFIG] + native.server_config().replace(
            '"--packs", "core"]', '"--role", "solver"]\nenabled_tools = ["lts_find_problems"]')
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
