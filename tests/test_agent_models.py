"""Synthetic Codex metadata only. No actual sessions, agents or network."""
from tests.config_fixture import set_archive
from argparse import Namespace
from datetime import datetime
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research.research import agent_models as models, chat
from lts_research import native, onboarding
from lts_research.evaluation import observer_store
from lts_research.memory import shared
from lts_research.config import ConfigError
from lts_research.evaluation.desk_history import statistics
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
        # Replacing the Python mapping keeps the native Windows environment intact.
        # Clearing it and restoring it drops empty Git config entries for later tests.
        self.enterContext(patch("os.environ", dict(os.environ, CODEX_HOME=str(self.home), CODEX_THREAD_ID=PARENT)))
        onboarding.install(self.root, {})
        self.team = chat.execute(Namespace(project=self.root, action="status"))["team"]
        self.selected = models.roster(self.root, self.team)
        self.write(PARENT, "lead")
        self.path = self.write(CHILD, "wiki_scout")
        self.ref = dict(id=CHILD, since=SINCE)
        self.cfg = dict(AUTO, researchNotes=True)
        set_archive(self.root, self.cfg)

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

    def freeze(self, item=TRY, *, number=1):
        from lts_research.evaluation import strategy_log
        ctx = {k: item[k] for k in ("route", "kind", "target", "revision")}
        ctx.update(domain="algebra", gap="sign", phase="opening", mix="fixed", budget=900)
        sid = strategy_log.session("20000101-test", number)
        pick = dict(methods={}, prediction="unknown")
        with patch("time.time_ns", return_value=SINCE*1000000):
            strategy_log.start(self.root, ACCESS, sid, ctx, pick, list(self.selected),
                               proof_route=dict.fromkeys(strategy_log.ROUTE_FIELDS, "Test parity"))
        strategy_log.update(self.root, ACCESS, self.team, sid, "choose", pick)
        return sid

    def test_attested_submission_is_local_and_scoped(self):
        from lts_research.skills import strategy_policy
        from lts_research.research import attestations
        from lts_research.evaluation import strategy_log
        strategy_policy.configure(self.root, dict(mode="shadow"))
        self.freeze()
        args = Namespace(project=self.root, action="models", round="20000101-test", assignment=1,
                         attest=True, check=[("wiki_scout", CHILD, str(SINCE))])
        with patch.object(shared, "remote", side_effect=AssertionError):
            self.assertFalse(chat.execute(args)["attention"])
        args.assignment = 2
        with self.assertRaises(ConfigError):
            chat.execute(args)
        roles = dict(lead=dict(effect="continue"), wiki_scout=dict(effect="relevant"))
        obj = dict(TRY, observation=dict(roles=roles))
        with self.assertRaises(ConfigError):
            self.record("record", dict(obj, revision="c"*40))
        self.assertFalse(self.record("record", obj)["attention"])
        self.assertFalse(attestations.path(self.root, args.round, 1).exists())
        row, = strategy_log.reports(self.root, ACCESS)
        self.assertTrue(row["teamComparable"])
        self.assertFalse(row["costComparable"])
        self.assertNotIn(CHILD, str(row))
        self.assertNotIn(CHILD.encode(), (self.root/"vault/chat/20000101-test.json").read_bytes())

    def test_fresh_turn_invalidates_check_and_public_id_is_typed(self):
        from lts_research.skills import strategy_policy
        from lts_research.memory import vault_seal
        from lts_research.evaluation import strategy_log
        strategy_policy.configure(self.root, dict(mode="shadow"))
        key = "20000101-test"
        target = "task-"+"a"*20
        obj = dict(TRY, target=target, observation=dict(roles=dict(
            lead=dict(effect="continue"), wiki_scout=dict(effect="relevant"))))
        self.freeze(obj)
        args = Namespace(project=self.root, action="models", round=key, assignment=1,
                         attest=True, check=[("wiki_scout", CHILD, str(SINCE))])
        chat.execute(args)
        with self.path.open("ab") as stream:
            stream.write(canonical(dict(type="turn_context", timestamp="2025-01-01T00:00:01Z",
                         payload=dict(model=self.selected["wiki_scout"]["model"],
                                      effort=self.selected["wiki_scout"]["reasoningEffort"])))+b"\n")
        with patch.object(vault_seal, "require_record") as seal:
            for invalid in (dict(obj, reason=target), dict(obj, target=target+"x"), dict(obj, revision="d"*40)):
                with self.assertRaises(ConfigError):
                    self.record("record", invalid, native=True)
            seal.assert_not_called()
            seal.side_effect = ConfigError("Unverified public path")
            with self.assertRaises(ConfigError):
                self.record("record", obj, native=True)
            seal.side_effect = None
            result = self.record("record", obj, native=True)
            self.assertEqual(result["attention"], ["wiki_scout"])
            self.assertNotIn(CHILD, str(seal.call_args))
        data = strategy_log.current(self.root, key)
        self.assertEqual(chat.bundle(key, data, True)["selection"][0]["target"], target)
        data["items"][0]["revision"] = "c"*40
        with self.assertRaises(ConfigError):
            chat.bundle(key, data, True)

    def test_shadow_accepts_verified_lead_override_without_relaxing_workers(self):
        from lts_research.skills import strategy_policy
        from lts_research.evaluation import strategy_log
        strategy_policy.configure(self.root, dict(mode="shadow"))
        self.turn(models.session(PARENT), dict(self.selected["lead"], reasoningEffort="low"))
        self.freeze()
        obj = dict(TRY, observation=dict(roles=dict(lead=dict(effect="continue"))))
        report = self.record("record", obj)
        self.assertEqual(report["models"]["lead"]["status"], "override")
        row, = strategy_log.reports(self.root, ACCESS)
        self.assertTrue(row["teamComparable"])
        self.assertNotIn("lead", row["routeExclusions"])
        self.assertFalse(row["excludedRoles"])
        self.assertFalse(row["routeComparable"])

    def test_replay_instances_one_use_and_partial_sample(self):
        from lts_research.skills import strategy_policy
        from lts_research.evaluation import strategy_log as log
        strategy_policy.configure(self.root, dict(mode="shadow"))
        key = "20000101-test"
        ids = []
        for n in range(1, 12):
            item = dict(TRY, target=f"case{n}", observation=dict(roles=dict(
                lead=dict(effect="continue"), wiki_scout=dict(effect="relevant"))))
            ids.append(self.freeze(item, number=n))
            args = Namespace(round=key, number=n, action="record")
            with patch("sys.stdin", Namespace(buffer=BytesIO(canonical(item)))):
                self.assertFalse(chat.update(self.root, args, ACCESS, self.team)["measurement"]["usable"])
        self.record("close", None, archive=False)
        def call(i, action="replay", payload=None):
            with patch("time.time_ns", return_value=SINCE*1000000):
                return log.update(self.root, ACCESS, self.team, ids[i], action, payload)
        launches = [call(i) for i in range(4)]
        with self.assertRaises(ConfigError):
            call(4)
        names = set()
        for i in range(11):
            launch = call(i)
            if i < 4:
                self.assertEqual(launch, launches[i])
            name = launch["instance"]
            self.assertNotIn(name, names)
            names.add(name)
            spawn = launch["spawn"]
            thread = CHILD[:-2]+f"{10+i:02d}"
            self.selected[name] = dict(model=spawn["model"], reasoningEffort=spawn["reasoning_effort"])
            advice = dict(thread=dict(id=thread, since=SINCE), selection=dict(methods={}, prediction="unknown"),
                          proofRoute=dict.fromkeys(log.ROUTE_FIELDS, "Check sign"), seconds=3, tokens=12)
            def worker(parent=PARENT, path=name, fork="none"):
                file = self.write(thread, name, parent=parent)
                lines = file.read_bytes().splitlines()
                header = json.loads(lines[0])
                header["timestamp"] = STAMP
                header["payload"]["source"]["subagent"]["thread_spawn"].update(
                    agent_path="/root/"+path, fork_turns=fork)
                file.write_bytes(b"\n".join([canonical(header), *lines[1:], b""]))
                return file
            if i == 0:
                for overrides in (dict(parent=CHILD), dict(path=name+"x")):
                    worker(**overrides)
                    with self.assertRaises(ConfigError):
                        call(i, "advise", advice)
                self.turn(worker(), dict(self.selected[name], reasoningEffort="low"))
                with self.assertRaises(ConfigError):
                    call(i, "advise", advice)
            else:
                with self.assertRaises(ConfigError):
                    call(i, "advise", dict(advice, thread=previous))
            file = worker()
            if i in (9, 10):
                lines = file.read_bytes().splitlines()
                header = json.loads(lines[0])
                del header["payload"]["source"]["subagent"]["thread_spawn"]["fork_turns"]
                file.write_bytes(b"\n".join([canonical(header), *lines[1:], b""]))
                request = dict(type="function_call", name="spawn_agent", namespace="collaboration",
                               call_id="launch", arguments=json.dumps(spawn))
                item = dict(type="SubAgentActivity", kind="started", id="launch" if i == 9 else "other",
                            agent_thread_id=thread, agent_path="/root/"+name)
                receipt = dict(type="item_completed", thread_id=PARENT, item=item)
                with models.session(PARENT).open("ab") as parent_log:
                    for kind, payload in (("response_item", request), ("event_msg", receipt)):
                        parent_log.write(canonical(dict(timestamp=STAMP, type=kind, payload=payload))+b"\n")
            call(i, "advise", advice)
            previous = advice["thread"]
            with self.assertRaises(ConfigError):
                call(i, "advise", advice)
        rows = log.reports(self.root, ACCESS)
        self.assertEqual(sum(r["routeComparable"] for r in rows), 10)
        self.assertFalse(any(r["teamComparable"] or r["costComparable"] for r in rows))
        self.assertEqual(rows[-1]["routeExclusions"], ["isolation"])
        self.assertEqual(sum(r["advisor"]["tokens"] for r in rows), 132)

    def test_explicit_handoff_from_live_team_and_exact_files(self):
        plan = chat.execute(Namespace(project=self.root, action="models", check=None))
        self.assertEqual(plan["lead"]["status"], "matched")
        self.assertEqual(len(plan["agents"]), 5)
        for role, spec in self.team["specialists"].items():
            self.assertEqual(plan["agents"][role]["spawn"],
                             dict(task_name=role, fork_turns="none", model=spec["model"],
                                  reasoning_effort=spec["reasoningEffort"]))
        self.assertEqual(plan["agents"]["observer"]["spawn"]["reasoning_effort"], "medium")
        diary = {}
        def select(roles, *, size=None, target="x"):
            return models.select(plan, diary, target, roles, size, 1, review=True)
        wave = select(["wiki_scout", "reducer"], size=3)
        self.assertEqual(wave["deferred"], ["reducer"])
        diary = json.loads(json.dumps(diary))
        with self.assertRaises(ConfigError):
            select(["reducer"])
        with self.assertRaises(ConfigError):
            select(["reducer"], size=4)
        self.assertEqual(select(["proof_reviewer"])["remaining"], 0)
        self.assertEqual(select(["wiki_scout"])["remaining"], 0)
        self.assertEqual(select(["reducer"], target="y")["remaining"], 1)
        self.team["specialists"]["wiki_scout"]["reasoningEffort"] = "high"
        remaining = models.command(self.root, self.team, None)
        self.assertEqual(remaining["unavailable"], ["wiki_scout"])
        self.assertNotIn("wiki_scout", remaining["agents"])
        self.assertIn("proof_reviewer", remaining["agents"])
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

    def test_manual_lead_effort_keeps_usage_and_separate_observations(self):
        parent = models.session(PARENT)
        self.turn(parent, dict(self.selected["lead"], reasoningEffort="medium"))
        self.add_readings(parent, [60, 88])
        plan = models.command(self.root, self.team, None)
        self.assertEqual(plan["lead"]["status"], "matched")
        models.validate(plan["lead"], lead=True)
        with self.assertRaises(ConfigError):
            models.validate(dict(plan["lead"], status="override"), lead=True)
        for label in ("override", "matched"):
            with self.assertRaises(ConfigError):
                models.validate(dict(plan["lead"], status=label))
        other = dict(self.selected["lead"], reasoningEffort="low")
        self.assertEqual(models.status(self.selected["lead"], other, lead=True), "override")
        self.assertEqual(models.status(self.selected["lead"], models.UNKNOWN, lead=True), "unverified")
        self.assertEqual(plan["lead"]["expected"]["reasoningEffort"], "high")
        self.assertIn("proof_reviewer", plan["agents"])
        roles = dict(lead=dict(effect="continue", skills=[dict(name="lts-proof-progress", value="helped")]))
        item = dict(TRY, stage="incomplete", tokens=None, observation=dict(roles=roles))
        item.pop("receipt")
        report = self.record("record", item, measure_from=SINCE)
        self.assertTrue(report["measurement"]["usable"])
        self.assertFalse(report["attention"])
        self.assertEqual(report["tokens"], 28)
        summary = chat.execute(Namespace(project=self.root, action="summary", round="20000101-test"))
        lead, = summary["byLead"]
        self.assertEqual((lead["reasoningEffort"], lead["measuredTokens"]), ("medium", 28))
        with self.assertRaises(ConfigError):
            models.validate(plan["lead"])  # a worker cannot inherit the lead exception

    def test_runtime_toml_ignores_layout_but_preserves_permissions(self):
        config = self.root/native.CONFIG
        original = config.read_bytes()
        config.write_bytes(b"# personal note\r\n" + original.replace(b"\n", b"\r\n"))
        self.assertTrue(models.command(self.root, self.team, None)["agents"])
        self.assertEqual(config.read_bytes()[:15], b"# personal note")
        config.write_bytes(original.replace(b"enabled = true", b"enabled = 1"))
        with self.assertRaises(ConfigError):
            models.command(self.root, self.team, None)

    def test_offline_screen_survives_unavailable_optional_history(self):
        (self.root/"vault/chat").mkdir(exist_ok=True)
        (self.root/"vault/chat/20000101-test.json").write_bytes(b"{")
        args = Namespace(project=self.root, action="screen", round="20000101-test", route="step",
                         target="sample.R1.H2", revision="c"*40, verify=False)
        with patch("lts_research.memory.dossier.find", side_effect=OSError), patch(
                "subprocess.Popen", side_effect=AssertionError):
            reply = chat.execute(args)
        self.assertIsNone(reply["prior"])
        self.assertEqual(reply["status"], "unknown")
        self.assertIn("proofs/sample.lean", reply["query"])
        self.assertIn("warning", reply)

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
        restored = statistics(self.root, ACCESS)
        self.assertEqual(restored["models"], summary["models"])
        self.assertEqual(sum(restored["observerModels"].values()), 1)

    def test_long_session_with_large_output_and_newer_bad_turn(self):
        with self.path.open("ab") as stream:
            stream.write(b'{"type":"response_item","payload":"' + b'x'*3000000 + b'"}\n')
            stream.write(b'{"type":"response_item"}\n'*100000)
        self.assertEqual(models.verify(self.selected, "wiki_scout", self.ref)["status"], "matched")
        with self.path.open("ab") as stream:
            stream.write(b'{"type":"turn_context","broken":}\n')
        self.assertEqual(models.verify(self.selected, "wiki_scout", self.ref)["status"], "unverified")

    def add_readings(self, path, totals):
        with path.open("ab") as stream:
            for i, total in enumerate(totals):
                payload = dict(type="token_count", info=dict(total_token_usage=dict(total_tokens=total)))
                stamp = STAMP.replace(".000", f".00{i}")
                stream.write(canonical(dict(timestamp=stamp, type="event_msg", payload=payload))+b"\n")

    def test_measured_record_multiple_readings_and_reset(self):
        self.add_readings(models.session(PARENT), [80, 90, 90, 100])
        self.add_readings(self.path, [9, 11, 14])
        roles = dict(lead=dict(effect="stop"), wiki_scout=dict(effect="relevant"))
        obj = dict(TRY, tokens=None, observation=dict(roles=roles), threads=dict(wiki_scout=self.ref))
        with self.assertRaises(ConfigError):
            self.record("record", dict(obj, tokens=17), measure_from=SINCE)
        report = self.record("record", obj, measure_from=SINCE)
        self.assertEqual(report["tokens"], 25)
        self.write(CHILD, "wiki_scout")
        self.add_readings(self.path, [9, 11, 0, 6])
        self.assertRaises(ConfigError, models.observed, "wiki_scout", CHILD, SINCE, usage_from=SINCE)
        self.assertRaises(ConfigError, models.observed, "lead", None, SINCE, usage_from=SINCE+4)

    def test_worker_created_during_attempt_has_zero_baseline(self):
        header = dict(timestamp=STAMP)
        reading = dict(type="event_msg", timestamp=STAMP.replace(".000", ".002"),
                       payload=dict(type="token_count", info=dict(total_token_usage=dict(total_tokens=31))))
        stream = BytesIO(canonical(reading)+b"\n")
        self.assertEqual(models.delta(stream, header, SINCE-1), 31)
        with self.assertRaises(ConfigError):
            models.delta(stream, header, SINCE+1)

    def test_missing_worker_usage_does_not_become_zero(self):
        self.add_readings(models.session(PARENT), [50, 99])
        roles = dict(lead=dict(effect="stop"), wiki_scout=dict(effect="relevant"))
        obj = dict(TRY, tokens=None, observation=dict(roles=roles), threads=dict(wiki_scout=self.ref))
        self.assertIsNone(self.record("record", obj, measure_from=SINCE)["tokens"])
        report = chat.execute(Namespace(project=self.root, action="summary", round="20000101-test"))
        self.assertEqual({r["name"]: r["tokens"] for r in report["roles"]}, dict(lead=49, wiki_scout=None))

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
