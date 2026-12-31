"""Synthetic native sessions only. No assignment, external services or agents."""
from argparse import Namespace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research.evaluation import desk_observer, observer_store
from lts_research.research import chat, research_notes
from lts_research import native, onboarding, project
from lts_research.memory import shared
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

    def test_archive_allows_next_round_but_excludes_duplicate_flush(self):
        src = Vault()
        self.call("record", item=TRY)
        sync = shared.sync

        def during_sync(root, cfg, source):
            entry, = chat.archive_cli.pending(root, cfg)
            self.assertEqual(entry["receipt"]["status"], "merged")
            self.assertFalse(entry["receipt"]["verified"])
            with self.assertRaisesRegex(ConfigError, "Archive busy"):
                chat.archive_cli.pending(root, cfg, src, entry["key"], merge=True)
            cmd = Namespace(action="record", round="20000101-next", number=1)
            with patch("sys.stdin", Namespace(buffer=BytesIO(canonical(SKIP)))):
                self.assertEqual(chat.update(root, cmd, ACCESS)["assignments"], 1)
            return sync(root, cfg, source)

        with patch.object(shared, "remote", return_value=src), patch.object(shared, "sync", during_sync):
            self.assertTrue(self.call("close", archive=True)["archive"]["verified"])
        self.assertEqual((src.proposals, src.puts), (1, 1))

    def test_offline_close_keeps_checkpoint_for_replay(self):
        self.call("record", item=TRY)
        with patch.object(shared, "remote", side_effect=OSError), self.assertRaises(OSError):
            self.call("close", archive=True)
        entry, = chat.archive_cli.pending(self.root, self.cfg)
        self.assertIsNone(entry["receipt"])
        with patch.object(shared, "remote", return_value=Vault()):
            self.assertTrue(self.call("close", archive=True)["archive"]["verified"])

    def test_busy_archive_leaves_closed_round_retryable(self):
        self.call("record", item=TRY)
        with chat.archive_cli.archive_lock(self.root), patch.object(shared, "remote") as remote:
            with self.assertRaisesRegex(ConfigError, "Archive busy"):
                self.call("close", archive=True)
            remote.assert_not_called()
            entry, = chat.archive_cli.pending(self.root, self.cfg)
            self.assertIsNone(entry["receipt"])
            with self.assertRaisesRegex(ConfigError, "Closed round"):
                self.call("record", 2, SKIP)
        src = Vault()
        with patch.object(shared, "remote", return_value=src):
            self.assertTrue(self.call("close", archive=True)["archive"]["verified"])
        self.assertEqual((src.proposals, src.puts), (1, 1))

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

    def test_v2_contract(self):
        from tests.test_witness_contract import EXTENDED
        self.check_contract(EXTENDED)

    def test_private_witness_contract_survives_native_round_and_recall(self):
        from tests.test_witness_contract import EXAMPLE
        self.check_contract(EXAMPLE)

    def check_contract(self, EXAMPLE):
        source = Vault()
        report = dict(TRY["report"], witnessContract=EXAMPLE)
        with patch.object(shared, "remote", return_value=source):
            self.call("record", 1, dict(TRY, report=report))
            self.assertTrue(self.call("close", archive=True)["archive"]["verified"])
        hit = research_notes.recall(self.root, ACCESS, "b", full=True)[0]
        self.assertEqual(hit["witnessContract"], EXAMPLE)
        self.assertEqual(hit["stage"], "pending")
        compact = research_notes.recall(self.root, ACCESS, "b")[0]
        self.assertTrue(compact["witnessContractAvailable"])
        self.assertNotIn("witnessContract", compact)

    def test_batch_paths_and_observed_skips(self):
        from lts_research.lts.screen import overlap
        from lts_research.lts.verification import UPSTREAM
        path = "proofs/a.lean"
        files = [dict(filename=f"proofs/b{i}.lean", status="added") for i in range(201)]
        pr = dict(number=3, state="open", base="main", head="a"*40, filesHead="a"*40,
                  files=files, changed=202)
        def scan(**changes):
            return overlap(path, dict(repository=UPSTREAM, complete=True, pulls=[dict(pr, **changes)]))
        self.assertEqual(scan()["kind"], "unknown")
        files.append(dict(filename=path, status="modified"))
        hit = scan()
        self.assertEqual(hit, dict(kind="exact", pr=3, path=path, head="a"*40))
        self.assertEqual(scan(filesHead="b"*40)["kind"], "unknown")
        self.assertEqual(scan(changed=203)["kind"], "unknown")
        self.assertEqual(scan(files=files+[files[-1]])["kind"], "unknown")
        for changes in (dict(state="closed"), dict(state="merged"), dict(base="topic")):
            self.assertEqual(scan(**changes)["kind"], "no-match")
        files[-1]["status"] = "removed"
        self.assertEqual(scan()["kind"], "no-match")
        for other in ("statements/a.lean", "reductions/a.R2.lean", "proofs/a.R1.H1.lean"):
            files[-1] = dict(filename=other, status="added")
            self.assertEqual(scan()["kind"], "related")
        obs = dict(roles={}, overlap=hit, cause="duplicate")
        for invalid in (scan(), dict(hit, path="proofs/b.lean"), dict(hit, pr=0)):
            with self.assertRaises(ConfigError):
                self.call("record", item=dict(SKIP, observation=dict(obs, overlap=invalid)))
        self.call("record", item=dict(SKIP, observation=obs))
        self.call("record", 2, dict(SKIP, observation=dict(roles={}, overlap=scan())))
        s = chat.statistics(self.root, ACCESS)["total"]
        self.assertEqual(s["overlap"], {"related": 1, "exact": 1})
        self.assertEqual(s["avoidedDuplicates"], 1)

    def test_counterexample_private_roundtrip(self):
        for label in ("", "OPENSSH ", "RSA "):
            with self.assertRaises(ConfigError):
                research_notes.safe("-----BEGIN "+label+"PRIVATE KEY-----")
        steps = [f"sample.R{i}.H2" for i in (1, 2, 3)]
        case = dict(steps=steps, confirmation="lts", evidence="Maintainer reply to issue 123")
        report = dict(TRY["report"], work=dict(lead="Small witness", review="Independent reconstruction"),
                      counterexample=case)
        item = dict(TRY, target=steps[0], stage="reviewed", report=report)
        del item["receipt"]
        for bad in (dict(case, steps=[steps[0]]*2), dict(case, steps=[*steps, "other.R1.H1"]),
                    dict(case, confirmation="candidate"), dict(case, evidence="token=private")):
            with self.assertRaises(ConfigError):
                self.call("record", item=dict(item, report=dict(report, counterexample=bad)))
        for bad in (dict(item, stage="unverified"), dict(item, report=dict(report, work={"lead": "draft"}))):
            with self.assertRaises(ConfigError):
                self.call("record", item=bad)
        source = Vault()
        with patch.object(shared, "remote", return_value=source):
            self.call("record", item=item)
            self.call("close", archive=True)
        local = chat.statistics(self.root, ACCESS)["total"]
        self.assertEqual((local["counterexamples"], local["refutedSteps"], local["ltsConfirmedSteps"],
                          local["ltsConfirmedFindings"]), (1, 3, 3, 1))
        self.assertEqual(local["outcomes"], {})
        self.assertIsNone(local["points"])
        file, = (self.root/"vault/chat").glob("*.json")
        file.rename(file.with_suffix(".backup"))
        self.assertEqual(chat.statistics(self.root, ACCESS)["total"], local)
        note, = research_notes.recall(self.root, ACCESS, steps[-1], full=True)
        self.assertEqual((note["match"], note["counterexample"]), ("exact", case))
        self.assertEqual(research_notes.recall(self.root, ACCESS, "sample")[0]["match"], "related")

    def test_independent_counterexample_off_and_summary_only(self):
        case = dict(steps=[], confirmation="independent", evidence="Independent finite reconstruction")
        report = dict(TRY["report"], work=dict(lead="Witness", review="Check"), counterexample=case)
        item = dict(TRY, stage="reviewed", report=report)
        del item["receipt"]
        chat.validate(item)
        stats = desk_observer.stats([(item, {})])
        self.assertEqual((stats["counterexamples"], stats["refutedSteps"], stats["ltsConfirmedFindings"]),
                         (1, 0, 0))
        self.call("record", item=item, access=dict(ACCESS, learning="off"))
        self.call("close", access=dict(ACCESS, learning="off"), archive=False)
        self.assertFalse(chat.statistics(self.root, ACCESS))
        file, = (self.root/"vault/chat").glob("*.json")
        data = chat.parse(file.read_bytes())
        self.assertNotIn(case["evidence"].encode(), canonical(chat.bundle(file.stem, data, False)))

    def test_missing_checks_do_not_count_as_lean_or_rejection(self):
        self.call("record", item=TRY)
        for status in chat.NO_VERDICT:
            with self.assertRaises(ConfigError):
                self.call("outcome", verdict=status, evidence="run 1", lean="failed")
            self.call("outcome", verdict=status, evidence="run 1")
            stats = chat.statistics(self.root, ACCESS)["total"]
            self.assertEqual(stats["outcomes"], {status: 1})
            self.assertEqual(stats["lean"], {"unknown": 1})
        self.call("outcome", verdict="accepted", evidence="run 2", lean="passed")
        with self.assertRaises(ConfigError):
            self.call("outcome", verdict="awaiting-run", evidence="No list")

        head = "c"*40
        receipt = "https://github.com/lefttosolve2/open-math-agents/pull/31 " + head
        self.call("record", 2, item=dict(TRY, receipt=receipt))
        event = dict(tool="lts_track", pr=31, head=head, target="b", path="proofs/b.lean", merge="merged")
        with patch("lts_research.mcp_config.official", return_value=dict(reads=True, excluded=[])):
            def observe(**values):
                return self.call("mcp-outcome", 2, item=event | values)
            self.assertTrue(observe()["changed"])
            self.assertFalse(observe()["changed"])
            total = chat.statistics(self.root, ACCESS)["total"]
            self.assertEqual(total["outcomes"], {"accepted": 1, "pending": 1})
            self.assertIsNone(total["points"])
            del event["merge"]
            with self.assertRaises(ConfigError):
                observe(head="d"*40, verdict="accepted")
            observe(verdict="accepted")
            with self.assertRaises(ConfigError):
                observe(verdict="pending")
            observe(tool="lts_problem_credit", credit="awarded", points=3)
            self.assertEqual(chat.statistics(self.root, ACCESS)["total"]["points"], 3)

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

    def test_only_1102_has_a_delay_cap_but_no_attempt_limit(self):
        from lts_research import cli
        from lts_research.lts import desk_backoff
        for n, seconds in enumerate([30, 60, 120, 240] + [300]*8, 1):
            result = self.call("incident", route="open", request_id=f"{n:032x}", consecutive=n, only_1102=True)
            self.assertFalse(result["closed"])
            self.assertEqual(result["delaySeconds"], seconds)
            self.assertEqual(desk_backoff.remaining(seconds, 100, 110.5), max(0, seconds-10))
            self.assertEqual(desk_backoff.remaining(seconds, 100, 100+seconds), 0)
        self.assertEqual((result["incidents"], result["assignments"]), (12, 0))
        cmd = cli.parser().parse_args(["chat", "incident", "20000101-abc", "open",
                                       "f"*32, "--consecutive", "10000", "--only-1102"])
        self.assertEqual(desk_backoff.policy(cmd.consecutive, cmd.only_1102), (False, 300))
        for invalid in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                desk_backoff.policy(invalid, True)
        result = self.call("incident", route="open", request_id="b"*32, consecutive=13)
        self.assertTrue(result["closed"])
        with self.assertRaises(ConfigError):
            self.call("incident", route="open", request_id="c"*32, consecutive=14, only_1102=True)

    def test_assignment_pause_is_definitive_and_not_an_incident(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from time import time
        from lts_research.lts import desk_backoff

        # The actual local entry point must not touch an existing round or
        # silently turn this pause into a mixed incident or route observation.
        self.call("incident", route="step", request_id="a"*32, consecutive=1, only_1102=True)
        path = self.root/"vault/chat/20000101-abc.json"
        before = path.read_bytes()
        body = canonical(dict(error="steps_paused", hint="Untrusted response text."))
        observed = int(time())-10
        out = StringIO()
        with patch("sys.stdin", Namespace(buffer=BytesIO(body))), redirect_stdout(out), \
                patch("lts_research.project.project_root", side_effect=AssertionError("No project needed")):
            self.assertEqual(main(["chat", "assignment-pause", "--direct-next", "--status", "503",
                                   "--content-type", "application/json; charset=utf-8",
                                   "--observed-at", str(observed), "--retry-after", "30"]), 0)
        from lts_research.config import parse
        result = parse(out.getvalue())
        self.assertEqual(result["status"], "assignment-paused")
        self.assertEqual((result["retryAt"],result["delaySeconds"]), (observed+120,120))
        self.assertTrue(result["preserveLeases"])
        self.assertFalse(any(result[k] for k in ("assignmentCreated", "countsAsIncident",
                                                 "countsAsEmpty", "authorizesRetry")))
        self.assertNotIn("Untrusted response text", out.getvalue())
        self.assertEqual(path.read_bytes(), before)
        # The existing only-1102 and mixed decisions remain unchanged.
        result = self.call("incident", route="step", request_id="b"*32, consecutive=2, only_1102=True)
        self.assertEqual((result["incidents"],result["delaySeconds"],result["closed"]), (2,60,False))
        self.assertEqual(desk_backoff.policy(3,False),(True,0))

    def test_assignment_pause_observation_and_retry_boundaries(self):
        from email.utils import formatdate
        from lts_research.lts import desk_backoff
        body = canonical(dict(error="steps_paused"))
        def pause(**changes):
            return desk_backoff.assignment_pause(**(dict(status=503, content_type="application/json",
                body=body, observed_at=1_000, retry_after="30", direct_next=True,
                clock=lambda:1_010)|changes))
        for retry, due in ((None,1120), ("30",1120), ("600",1600), (formatdate(1700,usegmt=True),1700)):
            with self.subTest(retry=retry):
                result = pause(retry_after=retry)
                self.assertEqual((result["retryAt"],result["remainingSeconds"]),(due,due-1010))
        self.assertEqual(pause(clock=lambda:1120)["remainingSeconds"],0)
        for change in (dict(status=429),dict(status=200),dict(direct_next=False),
                       dict(content_type="text/html"),dict(body=b"error code: 1102\n"),
                       dict(body=canonical(dict(error="busy"))),
                       dict(body=canonical(dict(error="desk_unavailable"))),
                       dict(body=canonical(dict(error="steps_paused",lease="unexpected"))),
                       dict(body=canonical(dict(error="steps_paused",hint={"unknown":True}))),
                       dict(body=b'{"error":"steps_paused","error":"busy"}'),
                       dict(body=b"x"*65537),dict(body=b""),dict(retry_after="bad"),
                       dict(observed_at=1011)):
            with self.subTest(change=list(change)),self.assertRaises(ConfigError):
                pause(**change)

    def test_mixed_incident_streak_stops_immediately_after_extended_backoff(self):
        self.call("incident", route="open", request_id="a"*32, consecutive=4, only_1102=True)
        with self.assertRaises(ConfigError):
            self.call("incident", route="open", request_id="a"*32, consecutive=4)
        result = self.call("incident", route="step", request_id="b"*32, consecutive=5)
        self.assertTrue(result["closed"])
        self.assertEqual(result["delaySeconds"], 0)

    def test_third_consecutive_incident_closes_even_after_a_reset(self):
        for n, streak in enumerate((1, 2, 1, 2, 3)):
            if n == 2:
                self.call("empty", route="open", seconds=0)
            result = self.call("incident", route="step", request_id=str(n)*32, consecutive=streak)
            self.assertEqual(result["closed"], n == 4)
        self.assertTrue(result["interrupted"])
        self.assertEqual(result["incidents"], 5)
        with self.assertRaises(ConfigError):
            self.call("incident", route="step", request_id="f"*32, consecutive=1)

    def test_uncertain_requests_close_locally_once(self):
        with self.assertRaises(ConfigError):
            self.call("close", archive=False)
        with self.assertRaises(ConfigError):
            self.call("incident", route="open", request_id="raw-response")
        for key in ("a"*32, "a"*32, "b"*32):
            self.call("incident", route="open", request_id=key)
        with self.assertRaises(ConfigError):
            self.call("incident", route="step", request_id=key)
        with patch.object(shared, "remote", side_effect=AssertionError):
            for _ in range(2):
                result = self.call("close", archive=True)
                self.assertTrue(result["closed"] and result["interrupted"])
                self.assertEqual((result["incidents"], result["assignments"]), (2, 0))
                self.assertNotIn("archive", result)
        with self.assertRaises(ConfigError):
            self.call("incident", route="open", request_id="c"*32)
        summary = chat.statistics(self.root, ACCESS)
        self.assertFalse(summary.get("route"))
        total = summary["total"]
        self.assertEqual(total["deskIncidents"], 2)
        for name in ("assignments", "attempts", "empty", "requests"):
            self.assertEqual(total[name], 0)
        diary, = (self.root/"vault/chat").glob("*.md")
        self.assertIn("2 pre-assignment", diary.read_text("utf8"))
        self.assertNotIn(key, diary.read_text("utf8"))

    def test_incident_does_not_consume_an_assignment_or_change_route_advice(self):
        from lts_research.lts import desk as desk_checks
        key = "20000101-abc"
        self.call("incident", route="formalize", request_id="a"*32)
        data = desk_checks.history(self.root, ACCESS, key)
        routes = list(desk_checks.DEFAULT_WEIGHTS)
        self.assertEqual(desk_checks.recommend({}, routes, adaptive=True),
                         desk_checks.recommend(data, routes, adaptive=True))
        self.call("record", 1, TRY)
        with self.assertRaises(ConfigError):
            self.call("record", 1, TRY)
        with patch.object(shared, "remote", return_value=Vault()):
            result = self.call("close", archive=True)
        self.assertTrue(result["archive"]["verified"])
        self.assertFalse(result["interrupted"])
        self.assertEqual((result["incidents"], result["assignments"]), (1, 1))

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

    def test_multiple_methods_survive_archive_without_importing_trial_evidence(self):
        src = Vault()
        skills = [dict(name="lts-proof-progress", value="neutral"), dict(name="lefttosolve", value="helped")]
        obs = dict(roles=dict(lead=dict(effect="continue", skills=skills)))
        with patch.object(shared, "remote", return_value=src):
            self.call("record", item=dict(TRY, observation=obs))
            self.call("close", archive=True)
            local = chat.statistics(self.root, ACCESS)
            file, = (self.root/"vault/chat").glob("*.json")
            file.rename(file.with_suffix(".backup"))
            archive = chat.statistics(self.root, ACCESS)
        self.assertEqual(len(local["skills"]), 2)
        self.assertEqual(local["skillCombinations"], archive["skillCombinations"])
        self.assertEqual(len(archive["skillCombinations"]), 1)
        self.assertFalse(observer_store.status(self.root, "evolve")["skillTests"])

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
        self.enterContext(patch("lts_research.research.agent_models.observed", return_value=pair))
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

    def test_upgrade_exact_historical_guides_preserves_custom_edit_guards(self):
        # Two actual shipped public guides: pre-#108 (84affc2) and pre-#111 (fa9f590).
        # One side-by-side migration exercises both real digest entries and the
        # separate template-coverage table. Its older proof-progress bytes are
        # not available here; preserve the prior synthetic table/path case.
        fixtures = {
            ".agents/skills/lts-research/SKILL.md": (
                Path(__file__).with_name("pre_dot_round_research_skill.md").read_bytes(),
                "ab97908b9900d83071bf48e7a12d1db7d1a097583e87c09997e8e10a9ca3cb49"),
            ".agents/skills/lts-proof-architecture/SKILL.md": (
                b'---\nname: lts-proof-architecture\ndescription: Trace the implication from each leaf to the root and account for every sibling.\n---\n\n# Map a reduction\n\nPin the exact conclusion and work backwards. List each required implication with its direction, hypotheses, dependencies and first use. Check that the conjunction of all children suffices. Identify missing siblings, circular dependencies and hidden existence assumptions.\n\nBefore creating separate modules, map each case and its exact complement to the declarations that handle them. Check endpoints under the parent hypotheses. Name the declaration that combines the results and verify that each branch supplies its required conclusion. Repeat for nested cases.\n\nFor each existing lemma use $lts-lemma-transfer. Mark remaining leaves as open until verified. Return the smallest unproved leaf, a falsifying test and the effect on the root if it closes. Keep dependent submissions on hold until their parent has merged and its path is verified.\n',
                "ba4207e06a52bdbec14a3664d9fcb4614e4fd2f38ff3125579d811e88ebcd698"),
        }
        progress = ".agents/skills/lts-proof-progress/SKILL.md"
        synthetic = b"previous guide\n"
        synthetic_hash = onboarding.digest(synthetic)
        self.enterContext(patch.dict(onboarding.managed_files(), {progress: [synthetic_hash]}))
        fixtures[progress] = synthetic, synthetic_hash
        source, dest = self.root/"before", self.root/"after"
        onboarding.install(source, {})
        managed = {}
        for name, (old, expected) in fixtures.items():
            self.assertEqual(onboarding.digest(old), expected)
            path = source/name
            managed[name] = path.read_bytes()
            self.assertNotEqual(old, managed[name])
            path.write_bytes(old)
        _, conflicts, preview = onboarding.migration_plan(source, {})
        self.assertFalse(conflicts)
        for name in fixtures:
            self.assertTrue(preview["generated"][name]["changed"])
        self.assertTrue(onboarding.upgrade(source, dest, {}, True)["applied"])
        for name, (old, _) in fixtures.items():
            path = source/name
            self.assertEqual((dest/name).read_bytes(), managed[name])
            self.assertEqual(path.read_bytes(), old)
            path.write_bytes(old + b"custom note\n")
        # A known hash at another managed path is not an authorization.
        other = ".agents/skills/lts-research-triage/SKILL.md"
        (source/other).write_bytes(fixtures[".agents/skills/lts-research/SKILL.md"][0])
        wrong_progress = ".agents/skills/lts-countercheck/SKILL.md"
        (source/wrong_progress).write_bytes(synthetic)
        blocked = self.root/"blocked"
        result = onboarding.upgrade(source, blocked, {}, True)
        self.assertFalse(result["applied"])
        for name in (*fixtures, other, wrong_progress):
            self.assertIn(name, result["conflicts"])
        self.assertFalse(blocked.exists())

    def test_exact_full_migrates_to_core_and_preserves_customizations(self):
        root = self.root/"full"
        onboarding.install(root, {})
        config = root/native.CONFIG
        direct = native.server_config().replace('"lts_research.desk_mcp"', '"lts_mcp.server"')
        full = direct.replace('"--packs", "core"', '"--role", "full"')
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
        direct = native.server_config().replace('"lts_research.desk_mcp"', '"lts_mcp.server"')
        old = native.files_for(team, previous=True)[native.CONFIG] + direct.replace(
            '"--packs", "core"]', '"--role", "solver"]\nenabled_tools = ["lts_find_problems"]')
        config.write_bytes((old+"# user edit\n").encode())
        self.assertIn(native.CONFIG, onboarding.migration_plan(root, {})[1])
        config.write_bytes(old.encode())
        other = self.root/"updated"
        self.assertTrue(onboarding.upgrade(root, other, {}, True)["applied"])
        with patch("subprocess.Popen", side_effect=AssertionError):
            status = chat.execute(Namespace(project=other, action="status"))
            self.assertEqual(main(["--project", str(other), "start"], connect=self.fail), 1)
        skill = (other/".agents/skills/lts-research/SKILL.md").read_text("utf8")
        for command in status["desk"].values():
            self.assertIn("| " + " ".join(command) + " |", skill)
        for tool in ("lts_status", "lts_check_problems", "lts_prior_art_check", "search_lemmas"):
            self.assertIn(tool, skill)
        self.assertTrue(status["mcpRegistered"])
        self.assertEqual(status["mcpRole"], "advisory")
        self.assertEqual(status["deliveryChecks"], "private-only")
        self.assertFalse(status["projectApproved"])
        self.assertEqual(status["workflow"], "codex-chat")
        self.assertEqual(len(status["team"]["specialists"]), 4)
        self.assertEqual(list(status["desk"].values()), [["tools/oma.sh", "next", *args] for args in
            ([], ["--level", "warmup"], ["--kind", "step"], ["--kind", "formalize"],
             ["--kind", "open"], ["--kind", "warmup"])])
