from tests.config_fixture import set_archive
from tools import migrate
from lts_research.research import host_stream
from contextlib import closing
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import json
import re
import sqlite3
import sys
import tomllib
import unittest
from unittest.mock import patch

from lts_research import guided, native, onboarding as setup, project
from lts_research.research import assignment as managed, sessions
from lts_research.cli import main
from lts_research.config import MODELS, ConfigError, fingerprint
from lts_research.lts.delivery_cli import blob, handoff
from lts_research.ledger import canonical, digest
from lts_research.store import Store
from lts_research.evaluation.sample import document, record
from lts_research.lts.verification import UPSTREAM
from tests.test_meter import event, totals

SHA = "a"*40


def packet():
    rows = [record("catalogue/"+k, revision=SHA, signals=["last"]) for k in ("alpha","beta")]
    data = document(rows) | dict(revision=SHA)
    inventories, desk, assumptions = {}, {}, {}
    for row in rows:
        key = row["id"]
        inventories[key] = dict(repository=UPSTREAM, revision=SHA, snapshot=fingerprint(data),
                                target=key, path="proofs/"+key.split("/")[1]+".lean", mainPresent=False,
                                coverage=dict(open=True, closed=True, merged=True, batches=True), total=0, pulls=[])
        desk[key] = dict(complete=True, matches=[], revision=SHA)
        assumptions[key] = "0 < n"
    return dict(snapshot=data, inventories=inventories, desk=desk, main=SHA,
                assumptions=assumptions, observedAt=time())


def hello():
    lead = native.research_team()["lead"]
    host = dict(models={k: list(v) for k,v in MODELS.items()}, limit=4, thread="lead",
                model=lead["model"], effort=lead["reasoningEffort"], isolated=True, cancellation=True,
                extraCreditsDisabled=True)
    return dict(authorized=True, freshThread=True, meterConnected=True, host=host, protocolChecked=True,
                balance=80, measuredAt=time())


def turn(name="first", n=120):
    return [event("lead", name, k, totals(n)) for k in ("start", "usage", "completed")]


class Guided(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/"private project"
        self.other = self.root.with_name("copy")
        self.opts = dict(tokens=65000)

    def cli(self, *args, expected=0):
        with patch("sys.stdout", new_callable=StringIO) as out, patch("sys.stderr", new_callable=StringIO) as err:
            self.assertEqual(main(list(map(str, args))), expected, err.getvalue())
            return json.loads(out.getvalue()) if out.getvalue() else None

    def test_offline_trial_never_runs_the_assignment(self):
        setup.install(self.root, self.opts)
        args = ("--project", self.root)
        with patch("subprocess.Popen", side_effect=AssertionError), patch("socket.socket", side_effect=AssertionError):
            result = self.cli(*args, "trial", "--target", "catalogue/Beta")
        self.assertEqual(result["simulation"]["fixture"], "catalogue/alpha")
        self.assertEqual(result["modelStarts"], 0)
        self.assertIsNone(setup.last(self.root))
        nxt = self.cli(*args, "next")
        self.assertEqual((nxt["action"], nxt["target"]), ("settings", "catalogue/Beta"))
        with patch.object(setup, "last", return_value={"closed": False}):
            self.cli(*args, "trial", expected=1)

    def test_private_merge_is_separate_from_pr_and_research_authority(self):
        from tests.test_archive_merge import Vault
        setup.install(self.root, self.opts)
        args = ("--project", self.root)
        remote = Vault()

        def archive(*options):
            with patch("sys.stdout") as out:
                out.buffer = BytesIO()
                self.assertEqual(main(["--project", str(self.root), "archive", *options]), 0)

        with patch("lts_research.memory.archive_cli.Remote", return_value=remote), \
             patch("lts_research.memory.shared.Remote", return_value=remote):
            archive("connect", remote.repo, "--auto-pr")
            self.assertFalse(self.cli(*args, "next")["vault"]["autoMerge"])
            archive("auto-merge", "on")
            self.assertTrue(self.cli(*args, "next")["vault"]["autoMerge"])
            ready = self.cli(*args, "ready")
            self.assertTrue(ready["archive"]["autoMerge"])
            self.assertFalse(ready["archive"]["authorized"])
            archive("auto-merge", "off")
            self.assertFalse(self.cli(*args, "next")["vault"]["autoMerge"])
            self.assertEqual(remote.proposals, 0)

    def test_conversation_confirmation(self):
        setup.install(self.root, {"publicSubmission": True})
        args = ("--project", self.root)
        def run(*cmd, expected=0):
            return self.cli(*args, *cmd, expected=expected)
        self.assertEqual(run("settings")["delivery"], "research-only")
        choose = ("confirm", "--delivery", "autonomous")
        run(*choose, expected=1)
        run("trial")
        run(*choose, expected=1)
        run("configure", "--tokens", "60000")
        self.assertFalse(run(*choose)["started"])
        self.assertEqual(run("next")["action"], "research")
        self.assertEqual(run("settings")["confirmed"], "autonomous")
        self.assertEqual(run("ready")["publicSubmission"]["mode"], "autonomous")
        run("configure", "--reserve", "45")
        self.assertEqual(run("next")["action"], "settings")
        run("confirm", "--delivery", "research-only")
        self.assertFalse(run("settings")["policy"]["publicSubmission"])
        run("run", "select", "--mode", "quick")
        self.assertIsNone(run("settings")["confirmed"])

    def test_project_configuration(self):
        """LTS risk: temporary limits must not persist or grant delivery."""
        self.cli("install", str(self.root))
        prefix = ["--project", str(self.root)]
        self.cli(*prefix, "configure", "--weights", "5", "2", "1", "--methods", "lead",
                 "--extras", "1", "--seconds", "500")
        self.cli(*prefix, "configure", "--seconds", "300", "--extras", "9", expected=1)
        view = self.cli(*prefix, "settings", "--seconds", "150")
        self.assertEqual(view["policy"]["seconds"], 150)
        self.assertEqual(view["sources"]["policy"]["seconds"], "assignment")
        self.assertEqual(view["methods"]["extras"], 1)
        self.assertEqual(view["desk"]["weights"]["step"], 5)
        self.assertEqual(view["delivery"], "research-only")
        self.assertEqual(self.cli(*prefix, "settings")["policy"]["seconds"], 500)
        self.assertFalse((self.root/".lts/method-strategy.json").exists())
        from lts_research.config import effective_policy, PROJECT_DEFAULTS
        for cap in (3599, 3600):
            limited = effective_policy(dict(PROJECT_DEFAULTS, seconds=cap), dict(seconds=7200), continuous=True)
            self.assertEqual(limited["seconds"], cap)
        self.cli(*prefix, "observer", "off")
        self.cli(*prefix, "chat", "empty", "20261231-r", "step", "--seconds", "3")
        self.assertEqual(self.cli(*prefix, "chat", "route", "20261231-r")["requests"], 1)
        state = self.cli(*prefix, "chat", "status")
        self.assertEqual(state["handoff"], self.cli(*prefix, "dot", "status")["handoff"])
        self.assertEqual(state["action"], "resume-required")
        self.cli(*prefix, "chat", "close", "20261231-r")
        (self.root/".lts/STOP").touch()
        self.assertEqual(self.cli(*prefix, "next")["action"], "stop-and-reconcile")

    def test_fresh_periodic_approval_needs_no_token_decision(self):
        setup.install(self.root, {})
        args = ("--project", str(self.root))
        self.cli(*args, "trial")
        self.cli(*args, "confirm", "--delivery", "autonomous", "--periodic")
        with patch("sys.stdout", new_callable=StringIO) as out:
            self.assertEqual(main([*args, "ready", "--text"]), 0)
        self.assertIn("Autonomous approved for this project", out.getvalue())
        self.assertIn("Private archive PRs disabled.", out.getvalue())
        self.assertIn("no aggregate cap", out.getvalue())
        self.assertNotIn("authority false", out.getvalue())
        self.assertIsNone(setup.last(self.root))

    def test_failed_trial_retries(self):
        setup.install(self.root, {})
        args = ("--project", self.root)
        with patch("lts_research.evaluation.trial.simulate", side_effect=ConfigError("failed")):
            self.cli(*args, "trial", expected=1)
        self.assertEqual(self.cli(*args, "next")["action"], "trial")

    def test_new_chat_and_vault_choice(self):
        self.assertEqual(self.cli("install", self.root)["githubVault"]["choice"], "ask")
        args = ("--project", self.root)
        data = self.cli(*args, "next", "--target", "catalogue/Alpha")
        self.assertEqual((data["action"], data["target"]), ("trial", "catalogue/Alpha"))
        self.assertFalse(data["publicAuthorized"])
        self.assertEqual(self.cli(*args, "local-only")["choice"], "local")
        self.assertEqual(self.cli("install", self.root)["githubVault"]["choice"], "local")
        self.assertFalse((self.root/".lts/shared.json").exists())
        with patch.object(setup, "last", return_value={"closed": False}):
            self.assertEqual(self.cli(*args, "next")["action"], "resume-required")
            self.cli(*args, "local-only", expected=1)

    def test_install_default_preview_idempotency_and_policy(self):
        self.cli("install", self.root, "--preview")
        self.assertFalse(self.root.exists())
        self.assertTrue(self.cli("install", self.root)["created"])
        self.assertFalse(self.cli("install", self.root)["created"])
        args = ("--project",self.root)
        self.assertFalse(self.cli(*args,"doctor")["publication"])
        self.assertIn("budget",[c["code"] for c in self.cli(*args,"ready",expected=2)["checks"]])
        self.cli(*args,"configure","--tokens","65000")
        data = self.cli(*args,"ready")
        self.assertEqual((data["profile"],data["team"],data["policy"]["reserve"]),("Research","Research Five",30))
        self.assertEqual(data["status"],"awaiting-host")
        self.assertTrue(data["delegation"]["review500Fits"])
        self.assertFalse(data["publicAuthorized"])
        self.assertIsNone(setup.last(self.root))
        self.assertEqual(self.cli(*args,"start",expected=2)["status"],"awaiting-host")
        capped = self.cli(*args,"start","--seconds","120","--reserve","40","--tokens","5000",expected=2)
        self.assertEqual((capped["policy"]["seconds"],capped["policy"]["reserve"]),(120,40))
        self.assertFalse(capped["delegation"]["review500Fits"])
        self.assertEqual(setup.policy(self.root)["seconds"],3600)
        self.assertIsNone(setup.last(self.root))
        self.cli(*args, "configure", "--public-submission", "disabled")
        self.assertFalse(self.cli(*args,"doctor")["publication"])
        self.cli(*args,"configure","--reserve","-1",expected=1)
        self.assertEqual(setup.policy(self.root)["reserve"],30)
        for k,v in setup.skills().items():
            self.assertEqual((self.root/k).read_bytes(),v)

    def test_ready_text_reports_same_saved_effective_and_unverified_settings(self):
        setup.install(self.root, self.opts)
        args = ("--project", self.root, "ready", "--tokens", "10000", "--reserve", "40", "--seconds", "120")
        with patch("subprocess.Popen", side_effect=AssertionError("unexpected probe")):
            data = self.cli(*args, "--require-ready", expected=2)
            self.assertEqual(self.cli(*args, "--operation", "inspection", "--require-ready")["status"], "ready")
            with patch("sys.stdout", new_callable=StringIO) as out:
                self.assertEqual(main([*map(str, args), "--text"]), 0)
        self.assertEqual(data["policy"]["tokens"], 65000)
        self.assertEqual(data["settings"]["effectivePolicy"],
                         data["policy"] | dict(tokens=10000, reserve=40, seconds=120))
        self.assertEqual(setup.policy(self.root), data["policy"])
        self.assertEqual(data["status"], "awaiting-host")
        self.assertEqual(data["operations"]["localInspection"], "ready")
        self.assertIsNone(data["hostEvidence"]["balance"]["remaining"])
        self.assertIsNone(data["concurrency"]["verifiedLimit"])
        self.assertFalse(data["independentReview"]["fits"])
        with Store(project.settings(self.root)) as db:
            team = db.get("team", db.bind({})["teamId"])["settings"]
        self.assertEqual(set(data["workers"]), {"lead", *team["specialists"]})
        lines = out.getvalue().splitlines()
        for role, worker in data["workers"].items():
            self.assertTrue(any(role in line and worker["model"] in line
                                and worker["reasoningEffort"] in line for line in lines), role)
        for label, value in (("saved", data["policy"]["tokens"]), ("assignment", 10000), ("effective", 10000)):
            self.assertRegex(out.getvalue(), rf"(?i)\b{label}\b[^\d\n]*{value}\b")
        self.assertIn(data["nextAction"], out.getvalue())

    def test_ready_probe_distinguishes_catalogue_and_balance_from_runtime(self):
        setup.install(self.root, self.opts)
        args = ("--project", self.root, "ready", "--probe")
        window = dict(usedPercent=40, resetsAt=int(time())+3600, windowDurationMins=10080)
        info = dict(models={k: list(v) for k,v in MODELS.items()},
                    rateLimits=dict(ordinaryUsageAllowed=True,
                                    rateLimits=dict(credits=dict(hasCredits=False), primary=window)))
        with patch("lts_research.readiness.native.install", return_value={"host": {"settingsMatch": True}}), \
             patch("lts_research.readiness.PublicWiki.request", return_value=canonical(dict(ltsCommit=SHA))) as wiki, \
             patch("lts_research.readiness.github_main", return_value=SHA) as git, \
             patch("lts_research.readiness.host.signed_in", return_value=info) as catalogue:
            data = self.cli(*args, "--target", "catalogue/beta", "--require-ready", expected=2)
            self.assertTrue(catalogue.call_args.kwargs["read_limits"])
            self.assertEqual(data["hostEvidence"]["balance"]["remaining"], 60)
            self.assertEqual(data["status"], "awaiting-host")
            self.assertEqual(data["operations"]["hostBinding"], "awaiting-host")
            self.assertFalse(data["hostEvidence"]["paidCreditEnforcementVerified"])
            self.assertEqual(data["concurrency"]["advertisedLimit"], 5)
            wiki.assert_called_once_with("/api/info")
            git.assert_called_once_with()
            self.assertEqual(data["providers"]["wiki-http"]["revision"], SHA)
            self.assertEqual(data["providers"]["github-evidence"]["revision"], SHA)
            self.assertEqual(self.cli(*args, "--reserve", "60")["status"], "blocked")
            from lts_research.readiness import render
            window["usedPercent"] = 100
            empty = self.cli(*args)
            self.assertEqual(empty["status"], "blocked")
            self.assertEqual(empty["hostEvidence"]["balance"]["remaining"], 0)
            self.assertIn("weekly remaining 0%", render(empty))
            self.assertIn("Weekly reset", render(empty))
            self.assertIn("weekly reset", empty["nextAction"])
            window["usedPercent"] = 40
            bucket = info["rateLimits"]["rateLimits"]
            for permission, spent, status in ((False, False, "blocked"), (None, False, "unknown"),
                                              (True, True, "blocked")):
                limits = dict(ordinaryUsageAllowed=permission, rateLimitsByLimitId={
                    "codex": bucket | dict(spendControlReached=spent, ordinaryUsageAllowed=True)})
                catalogue.return_value = info | dict(rateLimits=limits)
                observation = self.cli(*args)["hostEvidence"]["balance"]
                self.assertIs(observation["ordinaryUsageAllowed"], permission)
                self.assertEqual(observation["status"], status)
                self.assertIsNone(observation["remaining"])
            catalogue.return_value = info | {"rateLimits": None, "models": {}}
            unavailable = self.cli(*args)
        self.assertIsNone(unavailable["hostEvidence"]["balance"]["remaining"])
        self.assertEqual(unavailable["status"], "blocked")
        self.assertEqual(unavailable["workers"]["lead"]["availability"], "unavailable")
        self.assertIsNone(setup.last(self.root))

    def test_ready_probe_honors_network_permission_and_private_archive_authority(self):
        setup.install(self.root, self.opts)
        args = ("--project", self.root, "ready")
        with Store(project.settings(self.root)) as db:
            profile = db.get("profile", db.bind({})["profileId"])
            db.save("profile", profile["settings"] | {"network": False}, key=profile["id"], expected=1)
        with patch("lts_research.readiness.host.signed_in", side_effect=AssertionError("unexpected account read")), \
             patch("lts_research.readiness.PublicWiki.request", side_effect=AssertionError("unexpected provider read")), \
             patch("lts_research.readiness.github_main", side_effect=AssertionError("unexpected GitHub read")), \
             patch("lts_research.readiness.native.install", return_value={"host": {"settingsMatch": True}}):
            self.assertEqual(self.cli(*args, "--probe")["providerStatus"], "denied-by-profile")
        set_archive(self.root, dict(repo="example/lts-research-vault", id=1, autoPR=True))
        self.assertEqual(self.cli(*args)["status"], "blocked")
        authorized = self.cli(*args, "--archive-authorized")
        self.assertTrue(authorized["archive"]["authorized"])
        self.assertFalse(authorized["publicSubmission"]["authorized"])

    def test_ready_github_probe_reads_only_public_main(self):
        from lts_research.readiness import github_main

        with patch("lts_research.readiness.HTTPSConnection") as connect:
            conn = connect.return_value
            response = conn.getresponse.return_value
            response.status = 200
            response.read.return_value = canonical(dict(ref="refs/heads/main", object=dict(type="commit", sha=SHA)))
            self.assertEqual(github_main(), SHA)
            connect.assert_called_once_with("api.github.com", timeout=10)
            self.assertEqual(conn.request.call_args.args, ("GET", f"/repos/{UPSTREAM}/git/ref/heads/main"))
            self.assertNotIn("Authorization", conn.request.call_args.kwargs["headers"])
            conn.close.assert_called_once_with()

    def test_ready_open_session_and_matching_measured_startup(self):
        setup.install(self.root, self.opts)
        self.stream(None, [hello(), *turn()], 2)
        with Store(project.settings(self.root)) as store:
            workers = store.get("team", store.bind({})["teamId"])["settings"]["specialists"]
        review, reducer = workers["proof_reviewer"], workers["reducer"]
        other_effort = next(e for e in ("high", "max", "medium", "low") if e != review["reasoningEffort"])
        with closing(sqlite3.connect(self.root/"vault/sessions.sqlite")) as db, db:
            db.execute("CREATE TABLE starts(role TEXT,model TEXT,effort TEXT,cost INTEGER)")
            db.executemany("INSERT INTO starts VALUES(?,?,?,?)", [
                ("proof_reviewer", review["model"], review["reasoningEffort"], 19000),
                ("proof_reviewer", review["model"], other_effort, 30000),
                ("reducer", reducer["model"], reducer["reasoningEffort"], 15000)])
        with patch("subprocess.Popen", side_effect=AssertionError("unexpected probe")):
            data = self.cli("--project", self.root, "ready", "--probe", expected=2)
        self.assertEqual(data["status"], "resume-required")
        self.assertEqual(data["concurrency"]["trackedActiveRoles"], ["lead"])
        self.assertIsNone(data["concurrency"]["liveActiveAgents"])
        self.assertEqual(data["delegation"]["startupFloor"], 19000)
        self.assertEqual(data["independentReview"]["minimumRoundTokens"], 97500)
        self.assertEqual(data["workers"]["reducer"]["startup"]["effectiveTokens"], 15000)

    def test_managed_skill_and_native_roster_installation(self):
        from lts_research.skills.skill_files import NAMES, SKILLS
        setup.install(self.root, self.opts)
        names = {path.parent.name for path in SKILLS.glob("*/SKILL.md")}
        self.assertEqual(set(NAMES), names)
        for name in names:
            path = self.root / ".agents/skills" / name / "SKILL.md"
            self.assertEqual(path.read_bytes(), (SKILLS/name/"SKILL.md").read_bytes())
            frontmatter = path.read_text("utf8").split("---", 2)[1]
            self.assertRegex(frontmatter, rf"(?m)^name:\s*{re.escape(name)}\s*$")
            self.assertRegex(frontmatter, r"(?m)^description:\s*\S")
        for name in ("lts-arithmetic-tensor/agents/openai.yaml",
                     "lts-mathematical-research/references/proof-review.md"):
            self.assertEqual((self.root / ".agents/skills" / name).read_bytes(),
                             (SKILLS / name).read_bytes())
        folder = self.root / ".codex"
        lead = tomllib.loads((folder / "config.toml").read_text("utf8"))
        with Store(project.settings(self.root)) as db:
            team = db.get("team", db.bind({})["teamId"])["settings"]
        self.assertEqual(team, native.research_team())
        self.assertEqual(lead["agents"]["max_concurrent_threads_per_session"], team["maxActiveAgents"]-1)
        self.assertTrue(lead["agents"]["enabled"])
        roles = {"lead": lead}
        for path in (folder / "agents").glob("*.toml"):
            roles[path.stem] = tomllib.loads(path.read_text("utf8"))
        expected = {"lead": team["lead"], **{"lts_"+role: worker for role, worker in team["specialists"].items()}}
        self.assertEqual(set(roles), set(expected))
        for name, worker in expected.items():
            self.assertEqual(roles[name]["model"], worker["model"])
            self.assertEqual(roles[name]["model_reasoning_effort"], worker["reasoningEffort"])
            if name != "lead":
                self.assertEqual(roles[name]["sandbox_mode"], "read-only")
        (self.root / ".agents/skills/lts-lemma-transfer/SKILL.md").write_text("edited")
        self.assertIn("setup", [x["code"] for x in self.cli("--project", self.root, "ready", expected=2)["checks"]])
        self.assertTrue(migrate.upgrade(self.root, self.other, {}, False)["conflicts"])

    def test_managed_mcp_registration_is_local_reversible_and_guarded(self):
        minimal = self.root.with_name("minimal")
        project.initialize(minimal, pilot=True)
        self.cli("--project", minimal, "setup", "codex", "--connect-mcp", expected=1)
        self.assertFalse(tomllib.loads((minimal/setup.POLICY).read_text("utf8"))["managedMcp"])
        self.assertFalse((minimal/".codex").exists())
        setup.install(self.root, self.opts)
        path = self.root / ".codex/config.toml"
        before = path.read_bytes()
        args = ("--project", self.root, "setup", "codex")
        with patch("subprocess.Popen", side_effect=AssertionError("unexpected process")):
            with patch.dict("os.environ", CODEX_HOME=str(self.other)):
                self.other.mkdir()
                host = self.other/"config.toml"
                original = '[mcp_servers.left-to-solve]\nurl="https://lefttosolve.com/mcp"\n'
                host.write_text(original, encoding="utf8")
                def status():
                    return self.cli("--project", self.root, "chat", "status")["officialMcp"]
                self.assertFalse(status()["reads"])
                self.cli(*args, "--official-mcp", "read")
                self.assertTrue(status()["reads"])
                self.assertFalse(status()["actions"])
                self.assertIsNone(status()["reachable"])
                from lts_research.lts.mcp_reads import inspect_host, plan
                inventory = {"left-to-solve": dict(visible=["lts_status"], succeeded=True),
                             "lts-mcp": dict(visible=["lts_status", "lts_tools", "lts_load_pack"])}
                report = inspect_host(self.root, {"network": True}, True, inventory)["servers"]
                self.assertIn("lts_track", report["left-to-solve"]["missing"])
                self.assertEqual(report["lts-mcp"]["unexpected"], 1)
                self.assertIsNone(report["wiki-mcp"]["reachable"])
                self.assertFalse(inspect_host(self.root, {"network": False}, False, inventory)
                                 ["servers"]["left-to-solve"]["enabled"])
                request = dict(scope="public", revision="v1", decision="start", tool="lts_status")
                rows = plan(self.root, {"network": True}, False,
                            [request, request, dict(request, tool="local_index"),
                             dict(request, decision="submit"), dict(request, coverage="complete")])["reads"]
                self.assertEqual([r["action"] for r in rows], ["reuse", "unavailable", "request"])
                self.assertEqual(rows[0]["server"], "left-to-solve")
                with self.assertRaises(ConfigError):
                    plan(self.root, {"network": True}, True, [dict(request, tool="lts_claim_problem")])
                host.write_text(original.replace(".com", ".example"), encoding="utf8")
                self.assertEqual(status()["registration"], "conflict")
                self.cli(*args, "--official-mcp", "off")
                self.assertEqual(path.read_bytes(), before)
                host.unlink()
                self.other.rmdir()
            self.assertFalse(self.cli(*args, "--connect-mcp", "--preview")["applied"])
            self.assertEqual(path.read_bytes(), before)
            self.assertTrue(self.cli(*args, "--connect-mcp")["applied"])
            self.assertFalse(self.cli(*args, "--connect-mcp")["applied"])
            self.assertFalse(self.cli(*args, "--preview")["conflicts"])
        servers = tomllib.loads(path.read_text("utf8"))["mcp_servers"]
        self.assertEqual(servers["lts-mcp"], dict(command=sys.executable,
                                                 args=["-I","-B","-m","lts_research.desk_mcp","--packs","core"]))
        self.assertEqual(servers["wiki-mcp"]["url"], "https://wiki.lefttosolve.com/mcp")
        from lts_research.lts.discovery import TOOLS
        self.assertEqual(set(servers["wiki-mcp"]["enabled_tools"]), {"index_info", *TOOLS.values()})
        self.assertFalse(setup.install(self.root, self.opts)["created"])
        self.assertTrue(migrate.upgrade(self.root, self.other, {}, True)["applied"])
        self.assertEqual((self.other / ".codex/config.toml").read_bytes(), path.read_bytes())
        with Store(project.settings(self.root)) as db:
            active = db.bind({})["profileId"]
            for action in ("select", "bind"):
                with self.assertRaisesRegex(ConfigError, "Disconnect"):
                    db.bind(dict(profileId="quick-research"), action=action)
            self.assertEqual(db.bind({})["profileId"], active)
            profile = db.get("profile", active)
            with self.assertRaisesRegex(ConfigError, "Disconnect"):
                db.save("profile", dict(profile["settings"], network=False), key=active, expected=1)
            with self.assertRaisesRegex(ConfigError, "replacement"):
                db.delete("profile", active, 1, True)
            self.assertEqual(db.get("profile", active), profile)
            db.bind(dict(teamId="solo"), action="select")
        self.assertTrue(self.cli(*args, "--disconnect-mcp")["applied"])
        self.assertEqual(tomllib.loads(path.read_text("utf8"))["agents"], {"enabled": False})
        with Store(project.settings(self.root)) as db:
            db.bind(dict(profileId="quick-research"), action="select")
        self.cli(*args, "--connect-mcp", expected=1)
        other = self.other / ".codex/config.toml"
        other.write_bytes(other.read_bytes() + b"\n[personal]\nkeep = true\n")
        edited = other.read_bytes()
        self.cli("--project", self.other, "setup", "codex", "--disconnect-mcp", expected=1)
        self.assertEqual(other.read_bytes(), edited)
        path.write_bytes(before+b"# personal")
        self.cli(*args, "--connect-mcp", expected=1)
        self.assertEqual(path.read_bytes(), before+b"# personal")

    def test_legacy_and_subject_routes(self):
        project.initialize(self.root)
        status = self.cli("--project",self.root,"ready",expected=2)
        self.assertTrue({"history","setup","atlas"} <= {x["code"] for x in status["checks"]})
        setup.install(self.other, self.opts)
        for name in ("biology","physics"):
            route = self.cli("--project",self.other,"start","--target",name+"/123",expected=2)
            self.assertEqual(route["subject"],name)
            self.assertIn("duplicates",[r["code"] for r in route["checks"]])
        self.assertIsNone(setup.last(self.other))

    def test_settings_migration_replay_and_rollback(self):
        """LTS risk: changing a saved method or original project during upgrade."""
        from lts_research.config import METHOD_DEFAULT, project_values
        project.initialize(self.root, pilot=True)
        # Recreate the input layout of a pre-TOML release.
        selection = tomllib.loads((self.root/setup.POLICY).read_text("utf8"))["selection"]
        (self.root/setup.POLICY).unlink()
        old_db = self.root/migrate.OLD_DB
        old_db.parent.mkdir()
        with closing(sqlite3.connect(old_db)) as db, db:
            db.executescript("""
                CREATE TABLE selection(id, data);
                CREATE TABLE items(kind, id, label, head, source);
                CREATE TABLE revisions(id, revision, data);
                CREATE TABLE runs(id, data);
            """)
            db.execute("INSERT INTO selection VALUES(1,?)", (canonical(selection),))
        with self.assertRaisesRegex(ConfigError, "migrate"):
            Store(old_db.parent)
        self.assertFalse((old_db.parent/"config.toml").exists())
        self.assertFalse((old_db.parent/"state.sqlite3").exists())
        editor = self.root.with_name("converted-editor")
        migrate.standalone(old_db.parent, editor, True)
        with Store(editor, readonly=True) as converted:
            self.assertEqual(converted.bind({})["profileId"], selection["profileId"])
        old = self.root/".lts/method-strategy.json"
        methods = dict(METHOD_DEFAULT, mode="lead", extras=1)
        old.write_bytes(canonical(methods))
        script = self.root/"workspace/default_route.py"
        script.write_text("raise AssertionError('old script')", encoding="utf8")
        name = "vault/chat/20261231-old.json"
        diary = self.root/name
        diary.parent.mkdir(exist_ok=True)
        role = dict(effect="continue", skill="lts-proof-progress", value="neutral")
        diary.write_bytes(canonical(dict(closed=True, outcomes={"1": dict(verdict="merged")},
                                         items=[dict(observation=dict(roles=dict(lead=role)))])))
        plan = migrate.upgrade(self.root, self.other, {}, False)
        self.assertIn("workspace/default_route.py", plan["preview"]["excluded"])
        self.assertEqual(plan["preview"]["after"]["methods"], methods)
        self.assertFalse(self.other.exists())
        for dest in (self.other, self.other.with_name("retry")):
            result = migrate.upgrade(self.root, dest, {}, True)
            self.assertTrue(result["applied"])
            self.assertEqual(project_values(dest)["methods"], methods)
            self.assertFalse((dest/migrate.OLD_DB).exists())
            self.assertFalse((dest/old.relative_to(self.root)).exists())
            self.assertFalse((dest/"workspace/default_route.py").exists())
            converted = json.loads((dest/name).read_bytes())
            self.assertEqual(converted["outcomes"]["1"], {"merge": "merged"})
            self.assertEqual(converted["items"][0]["observation"]["roles"]["lead"]["skills"],
                             [dict(name=role["skill"], value=role["value"])])
            self.assertEqual(Path(result["rollback"]), self.root)
            self.assertEqual(old.read_bytes(), canonical(methods))
            self.assertFalse(project.doctor(dest)["publication"])
            with self.assertRaisesRegex(ConfigError, "config.toml"):
                project.settings(self.root)

    def test_legacy_upgrade_keeps_denial_and_reports_explicit_changes(self):
        project.initialize(self.root, pilot=True)
        plan = migrate.upgrade(self.root, self.other, dict(publicSubmission=True, tokens=70000), False)["preview"]
        self.assertEqual(plan["policySource"], "saved")
        self.assertFalse(plan["before"]["policy"]["publicSubmission"])
        self.assertTrue(plan["after"]["policy"]["publicSubmission"])
        self.assertEqual(plan["after"]["policy"]["tokens"], 70000)
        for field in ("permissions", "profile", "team", "vault", "dotVault", "deliveryRoute", "networkMode"):
            self.assertEqual(plan["before"][field], plan["after"][field])
        self.assertTrue(migrate.upgrade(self.root, self.other, {}, True)["applied"])
        self.assertFalse(project.doctor(self.other)["publication"])
        self.assertTrue((self.root/setup.POLICY).exists())

    def test_original_pre_trial_guide_is_recognized(self):
        with patch.object(project, "GUIDE", Path(__file__).with_name("pre_trial_guide.txt")):
            setup.install(self.root, self.opts)
        guide = self.root/"AGENTS.md"
        original = guide.read_text("utf8")
        self.assertIn(digest(guide.read_bytes()), migrate.managed_files()["AGENTS.md"])
        self.assertNotIn("AGENTS.md", migrate.upgrade(self.root, self.other, {}, False)["conflicts"])
        guide.write_bytes(original.encode()+b"Personal edits")
        self.assertIn("AGENTS.md", migrate.upgrade(self.root, self.other, {}, False)["conflicts"])

    def test_rebind_recognized_mcp_and_preserve_edited_guide(self):
        setup.install(self.root, self.opts)
        with patch("sys.executable", "old-python"):
            setup.interpreter(self.root)
            self.cli("--project", self.root, "setup", "codex", "--connect-mcp")
        config = self.root/".codex/config.toml"
        config.write_bytes(config.read_bytes().replace(b"lts_research.desk_mcp", b"lts_mcp.server"))
        plan = migrate.upgrade(self.root, self.other, {}, True)["preview"]
        self.assertIn(b"lts_research.desk_mcp", (self.other/".codex/config.toml").read_bytes())
        self.assertEqual(plan["before"]["interpreter"], "old-python")
        self.assertTrue(plan["generated"][".codex/config.toml"]["changed"])
        self.assertEqual(plan["after"]["interpreter"], sys.executable)
        self.assertIn("old-python", (self.root/".codex/config.toml").read_text())
        self.assertFalse("old-python" in (self.other/".codex/config.toml").read_text())
        (self.root/"AGENTS.md").write_text("personal")
        dest = self.root.with_name("another")
        self.assertIn("AGENTS.md", migrate.upgrade(self.root, dest, {}, True)["conflicts"])
        self.assertFalse(dest.exists())

    def test_side_by_side_and_conflict(self):
        setup.install(self.root,self.opts)
        custom = self.root/"reports/operator.md"
        custom.write_text("custom")
        before = (self.root/setup.POLICY).read_bytes()
        self.assertFalse(migrate.upgrade(self.root,self.other,{},False)["applied"])
        self.assertFalse(self.other.exists())
        self.assertTrue(migrate.upgrade(self.root,self.other,{},True)["applied"])
        self.assertEqual((self.other/"reports/operator.md").read_text(),"custom")
        self.assertEqual(before,(self.root/setup.POLICY).read_bytes())
        diary = self.root/"vault/chat/20260101-hold.json"
        diary.parent.mkdir(exist_ok=True)
        diary.write_text('{"items":[],"closed":false}')
        with self.assertRaises(ConfigError):
            migrate.upgrade(self.root, self.root.with_name("blocked"), {}, True)
        stopped = self.root.with_name("rehearsal")
        migrate.upgrade(self.root, stopped, {"publicSubmission": True}, True, rehearsal=True)
        status = self.cli("--project", stopped, "chat", "status")
        self.assertEqual(status["handoff"]["nextAction"], "stop-and-reconcile")
        self.assertEqual(status["handoff"]["openSessions"][0]["session"], "20260101-hold")
        self.assertFalse(status["policy"]["publicSubmission"])
        self.assertEqual(status["vault"], {"choice": "local"})
        diary.unlink()
        (self.root/".agents/skills/lts-research/SKILL.md").write_text("mine")
        dest = self.root.with_name("new")
        self.assertTrue(migrate.upgrade(self.root,dest,{},True)["conflicts"])
        self.assertFalse(dest.exists())

    def stream(self, data, messages, expected=0):
        out = []
        with Store(project.settings(self.root)) as db:
            meta = guided.describe(self.root,db,"math",data)
            stream = BytesIO(b"".join(canonical(m)+b"\n" for m in messages))
            with patch("lts_research.research.sessions.uuid4") as uuid:
                uuid.return_value.hex = "sid"
                self.assertEqual(host_stream.serve(self.root,db,meta,stream,out.append),expected)
        return out

    def test_discovery_reject_then_select_measure_close(self):
        setup.install(self.root,self.opts)
        p = packet()
        p["desk"]["catalogue/alpha"]["matches"]=[123]
        req = dict(session="sid",action="select",balance=66,measuredAt=time(),drained=True,
                   finalTurn="first", evidence=p)
        out = self.stream(None,[hello(), *turn(), req,*turn("second",200),
                    dict(action="close",session="sid",balance=65,finalTurn="second",drained=True)])
        research = out[4]["research"]
        self.assertEqual(research["target"], "catalogue/beta")
        self.assertEqual(research["method"], "lts-mathematical-research")
        self.assertIn(research["guide"]["text"], (self.root / ".agents/skills" /
                      research["method"] / "SKILL.md").read_text("utf8"))
        self.assertEqual(research["prior"]["status"],"empty")
        self.assertEqual(len(research["rejected"]),1)
        self.assertFalse(research["firstTest"]["verified"])
        self.assertEqual(out[-1]["tokens"],220)
        self.assertTrue(out[-1]["closed"])

    def test_assignment_resume_no_duplicate_or_substitution(self):
        setup.install(self.root,self.opts)
        p = packet()
        p["inventories"]["catalogue/alpha"]["coverage"]["batches"]=False
        self.stream("alpha",[hello() | dict(evidence=p)],2)
        self.assertIsNone(setup.last(self.root))
        out = self.stream("beta",[hello() | dict(evidence=p),*turn()],2)
        self.assertEqual(out[0]["research"]["target"],"catalogue/beta")
        with self.assertRaises(ConfigError):
            self.stream("beta",[hello()])
        with self.assertRaises(ConfigError):
            self.stream("beta",[hello() | dict(resume="sid",seconds=5)])
        out = self.stream("catalogue/beta",[hello() | dict(resume="sid"),
                  dict(action="close",session="sid",balance=40,finalTurn="first",drained=True)])
        self.assertTrue(out[0]["resumed"])
        self.assertEqual(out[-1]["tokens"],140)
        with self.assertRaisesRegex(ConfigError, "resume request"):
            self.stream(None,[hello() | dict(resume="sid")])
        self.assertTrue(setup.last(self.root)["closed"])

    def test_refuse_stale_unmetered_unauthorized_and_over_budget(self):
        setup.install(self.root,self.opts)
        for bad in [dict(balance=30),dict(authorized=False),dict(measuredAt=0),dict(meterConnected=False),
                    dict(protocolChecked=False),dict(freshThread=False)]:
            with self.assertRaises(ConfigError):
                self.stream(None,[hello() | bad])
        with self.assertRaises(ConfigError):
            self.stream("alpha",[hello() | dict(evidence=packet()|dict(observedAt=0))])
        with Store(project.settings(self.root)) as db, self.assertRaises(ConfigError):
            sessions.transition(db,self.root,"discover",dict(host=hello()["host"], authorized=True,seconds=600,
                                balance=90,reserve=10,tokens=65000,limit=1,leadTokens=100))
        self.assertIsNone(setup.last(self.root))

    def test_explicit_public_route(self):
        setup.install(self.root,self.opts | dict(publicSubmission=True))
        raw = b"theorem main : True := trivial\n"
        (self.root/"proofs/alpha.lean").write_bytes(raw)
        spec = dict(owner="example",branch="work/test",head="b"*40,origin="original",
                    path="proofs/alpha.lean",file="proofs/alpha.lean",sha256=digest(raw))
        review = dict(path=spec["path"],sha256=spec["sha256"],revision=SHA,author="author",reviewer="other",
                      review="approved",scope="exact",verification="static")
        e = dict(authorized=True,observedAt=time(),leaseUntil=time()+300,target="catalogue/alpha",
                 revision=SHA,review=review,screen=packet(),deskClear=True,workflowSafe=True,
                 protocolCurrent=True,stop=False)
        def get(repo,url):
            if url.startswith("pulls?"):
                return []
            if url.startswith("compare/"):
                return dict(merge_base_commit=dict(sha=SHA),files=[
                    dict(filename=spec["path"],status="added",sha=blob(self.root,spec))])
            if url == "git/ref/heads/main":
                return dict(object=dict(sha=SHA))
            return dict(ref="refs/heads/work/test",object=dict(sha=spec["head"]))
        result = handoff(self.root,spec,e,get)
        self.assertFalse(result["submitted"] or result["batch"])
        from lts_research.lts import submission
        from lts_research.evaluation import trial
        from lts_research import preferences
        from types import SimpleNamespace
        trial.run(self.root, None)
        with Store(project.settings(self.root)) as db:
            run = db.bind({})
            preferences.confirm(self.root, db, "research-only")
        task = dict(role="proof_reviewer", status="ok", candidateDigest=spec["sha256"],
                    thread="other", cost=20, resultDigest=digest(("APPROVE "+spec["sha256"]).encode()))
        state = dict(id="round", digest=run["digest"], target=e["target"], revision=SHA, lead="author",
                     deadline=time()+300, closed=False, tasks={"id": task})
        sent = []
        def lost(payload):
            sent.append(payload)
            raise OSError("lost")
        transport = SimpleNamespace(read=get, create_individual=lost)
        def submit():
            return submission.submit(self.root, "round", spec, e, transport, lambda: None)
        with patch.object(setup, "last", return_value=state), patch.object(sessions, "report", return_value={"overrun": False}):
            with self.assertRaisesRegex(ConfigError, "not been confirmed"):
                submit()
        with Store(project.settings(self.root)) as db:
            preferences.confirm(self.root, db, "autonomous")
        with patch.object(setup, "last", return_value=state), patch.object(sessions, "report", return_value={"overrun": False}):
            with patch.dict(task, resultDigest="unapproved"), self.assertRaisesRegex(ConfigError, "metered independent"):
                submit()
            with self.assertRaisesRegex(OSError, "lost"):
                submit()
            with self.assertRaisesRegex(ConfigError, "previous dispatch"):
                submit()
            self.assertEqual(len(sent), 1)
        def moved(repo,url):
            if url.startswith("compare/"):
                result = get(repo,url)
                (self.root/spec["file"]).write_bytes(raw+b"-- changed\n")
                return result
            return get(repo,url)
        with self.assertRaisesRegex(ConfigError, "Draft changed"):
            handoff(self.root,spec,e,moved)
        (self.root/spec["file"]).write_bytes(raw)
        for bad in [dict(authorized=False),dict(leaseUntil=0),dict(stop=True),dict(workflowSafe=False),
                    dict(review=review|dict(reviewer="author"))]:
            with self.assertRaises(ConfigError):
                handoff(self.root,spec,e|bad,get)
        setup.save(self.root,setup.policy(self.root)|dict(publicSubmission=False))
        with self.assertRaises(ConfigError):
            handoff(self.root,spec,e,get)

    def test_reduction_handoff_requires_separate_path_coverage(self):
        setup.install(self.root,self.opts | dict(publicSubmission=True))
        raw = b"def H1 : Prop := True\ndef H2 : Prop := True\ntheorem main : True := trivial\n"
        path = "reductions/alpha.R1.lean"
        (self.root/"proofs/alpha.R1.lean").write_bytes(raw)
        spec = dict(owner="example",branch="work/test",head="b"*40,origin="original",
                    path=path,file="proofs/alpha.R1.lean",sha256=digest(raw))
        review = dict(path=path,sha256=spec["sha256"],revision=SHA,author="author",reviewer="other",
                      review="approved",scope="exact",verification="static")
        data = packet()
        target = "catalogue/alpha"
        e = dict(authorized=True,observedAt=time(),leaseUntil=time()+300,target=target,
                 revision=SHA,review=review,screen=data,deskClear=True,workflowSafe=True,
                 protocolCurrent=True,stop=False)
        inventory = data["inventories"][target] | dict(path=path)
        duplicate = dict(number=3,base="main",baseSha=SHA,filesBase=SHA,head="c"*40,filesHead="c"*40,
                         state="open",changed=1,files=[dict(filename=path,status="added")])
        from lts_research.lts.problem_inventory import coverage
        scoped = inventory | dict(coverage=coverage(path))
        for bad in (None, scoped | dict(mainPresent=True), scoped | dict(total=1,pulls=[duplicate]),
                    scoped | dict(coverage=coverage("reductions/beta.R1.lean"))):
            with self.assertRaises(ConfigError):
                handoff(self.root,spec,e | dict(reductionInventory=bad),self.fail)
        # Complete indexed evidence may contain sibling/unrelated contributions
        # on stable older PR bases. The exact proposed path is the collision.
        sibling = duplicate | dict(baseSha="d"*40, filesBase="d"*40,
                                   files=[dict(filename="reductions/alpha.R2.lean",status="added")])
        scoped = scoped | dict(total=1,pulls=[sibling])
        def get(repo,url):
            if url.startswith("pulls?"):
                return []
            if url.startswith("compare/"):
                return dict(merge_base_commit=dict(sha=SHA),files=[
                    dict(filename=path,status="added",sha=blob(self.root,spec))])
            if url == "git/ref/heads/main":
                return dict(object=dict(sha=SHA))
            return dict(ref="refs/heads/work/test",object=dict(sha=spec["head"]))
        # Recovering a reviewed artifact need not start a fresh metered
        # engine session just to identify the file for a manual submission.
        from lts_research.lts.delivery_cli import candidate
        ticket = candidate(self.root,path,spec["file"],review)
        self.assertEqual((ticket["path"],ticket["sha256"]), (path,spec["sha256"]))
        self.assertFalse(ticket["publicAuthorized"] or ticket["submitted"])
        with self.assertRaises(ConfigError):
            candidate(self.root,path,spec["file"],review | dict(sha256="0"*64))
        result = handoff(self.root,spec,e | dict(reductionInventory=scoped),get)
        self.assertEqual(result["path"], path)
        self.assertFalse(result["submitted"])
        historical = duplicate | dict(state="closed")
        with self.assertRaisesRegex(ConfigError, "historical"):
            handoff(self.root,spec,e | dict(reductionInventory=scoped | dict(pulls=[historical])),self.fail)

    def test_agent_intake_preserves_real_coverage_and_pins(self):
        from lts_research.lts.intake import stage
        setup.install(self.root,self.opts)
        p = packet()
        records = {}
        for k,r in p["inventories"].items():
            records[k] = {field:r[field] for field in ("revision","repository","mainPresent","coverage","total","pulls")}
            records[k].update(desk=p["desk"][k],assumptions=p["assumptions"][k])
        rows = p["snapshot"]["pages"][0]["rows"]
        rows[0].pop("pin")
        stage(self.root,SHA,{1:rows},1,records,p["observedAt"])
        self.assertEqual(json.loads((self.root/"workspace/current.json").read_bytes()),p | {
            "snapshot":packet()["snapshot"]})
        with self.assertRaises(ConfigError):
            stage(self.root,SHA,{1:rows},2,records,p["observedAt"])
        with self.assertRaises(ConfigError):
            stage(self.root,SHA,{1:rows},1,records,0)

    def test_context_can_arrive_at_managed_selection(self):
        setup.install(self.root,self.opts)
        with Store(project.settings(self.root)) as db:
            db.bind(dict(searchStrategy="balanced"), action="select")
        status = self.cli("--project",self.root,"ready")
        self.assertEqual(next(c["status"] for c in status["checks"] if c["code"]=="inputs"),"required")
        data = packet() | dict(context=dict(owner=["catalogue/beta"],priority=["last"]))
        req = dict(session="sid",action="select",balance=66,measuredAt=time(),drained=True,
                   finalTurn="first",evidence=data)
        out = self.stream(None,[hello(), *turn(), req,
                    dict(action="close",session="sid",balance=65,finalTurn="first",drained=True)])
        self.assertEqual(out[4]["research"]["target"],"catalogue/beta")

    def test_native_start_never_opens_a_second_lead(self):
        """LTS risk: opening prepared work must not start an unrequested host."""
        setup.install(self.root, self.opts)
        with patch("subprocess.Popen", side_effect=AssertionError):
            with patch("sys.stdout", new_callable=StringIO):
                self.assertEqual(main(["--project", str(self.root), "start"]), 2)
            self.assertIsNone(setup.last(self.root))
