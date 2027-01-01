from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import os

from lts_research.lts import local_lean as lean
from lts_research import project
from lts_research.cli import main, parser
from lts_research.config import ConfigError
from lts_research.store import Store
from lts_research.lts.verification import Outcomes, Scope


class OptionalLean(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/"project"
        project.initialize(self.root, pilot=True)

    def cli(self, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = main(["--project", str(self.root), *args])
        return rc, json.loads(out.getvalue()) if out.getvalue() else None, err.getvalue()

    def enable(self):
        with Store(project.settings(self.root)) as db:
            original = db.get("profile", "deep-research")["settings"]
            saved = db.save("profile", dict(original, name="Lean opt-in",
                           localLean=dict(enabled=True, backend="lean-cli", roles=["formalizer"])))
            db.bind({"profileId": saved["id"]}, action="select")
        return saved

    def test_off_never_probes_even_with_probe_or_install(self):
        with patch.object(lean, "bundle") as bundle, patch.object(lean, "probe") as probe:
            self.assertEqual(self.cli("lean", "status", "--probe")[1]["status"], "off")
            self.assertEqual(self.cli("lean", "compile", "experiments/x.lean", "--revision", "a"*40)[0], 1)
            self.assertEqual(self.cli("lean", "setup", "--lts", "L", "--fc", "F", "--toolchain", "T",
                                      "--revision", "a"*40, "--authorize")[0], 1)
            with patch("lts_research.lts.lean_install.call") as call:
                self.assertEqual(self.cli("lean", "install", "--lts", "L", "--directory", "D", "--revision",
                                          "a"*40, "--release-sha256", "b"*64, "--authorize")[0], 1)
                call.assert_not_called()
            bundle.assert_not_called()
            probe.assert_not_called()
        from lts_research import document
        self.assertNotIn("lean", document.load(self.root))

    def test_opt_in_is_not_a_runtime_or_import_grant(self):
        saved = self.enable()
        self.assertEqual(self.cli("lean", "status")[1]["status"], "setup required")
        self.assertEqual(self.cli("lean", "status", "--role", "scout")[1]["status"], "role or backend unavailable")
        with patch("os.environ", dict(os.environ, OMA_NO_LOCAL_CHECKS="1")):
            self.assertEqual(self.cli("lean", "status")[1]["status"], "blocked by host")
        with Store(project.settings(self.root)) as db:
            self.assertFalse(db.bind({})["permissions"]["localLean"]["effective"])
            item = db.import_data("profile", {"schemaVersion": 2, "profiles": {"x": saved["settings"]}}, "Imported")[0]
            self.assertFalse(item["settings"]["localLean"]["enabled"])

    def test_revision_and_path_before_process(self):
        self.enable()
        (self.root/"experiments/x.lean").write_text("example : True := trivial\n")
        args = parser().parse_args(["--project", str(self.root), "lean", "compile", "experiments/x.lean",
                                   "--revision", "b"*40])
        with patch.object(lean, "bundle") as bundle:
            with self.assertRaisesRegex(ConfigError, "revision differs"):
                lean.run_check(self.root, args, {"revision":"a"*40})
            args.revision = "a"*40
            args.file = "../private.lean"
            with self.assertRaises(ConfigError):
                lean.run_check(self.root, args, {"revision":"a"*40})
            bundle.assert_not_called()

    def test_cancel_on_disable_and_stop(self):
        saved = self.enable()
        self.assertTrue(lean.allowed(self.root, "formalizer"))
        stop = self.root/".lts/STOP"
        stop.touch()
        self.assertFalse(lean.allowed(self.root, "formalizer"))
        stop.unlink()
        with Store(project.settings(self.root)) as db:
            data = saved["settings"]
            data["localLean"]["enabled"] = False
            db.save("profile", data, key=saved["id"], expected=saved["revision"])
        self.assertFalse(lean.allowed(self.root, "formalizer"))

    def test_lock_nonoverlap(self):
        if os.name != "posix":
            self.skipTest("Linux lock only")
        with lean.lock(self.root):
            with self.assertRaisesRegex(ConfigError, "already running"):
                with lean.lock(self.root):
                    self.fail("overlapping check")

    def test_local_pass_is_not_official(self):
        self.enable()
        scope = Scope(1, "a"*40, "reductions/example.lean")
        outcomes = Outcomes(scope)
        self.assertIsNone(outcomes.observe(dict(kind="proof", source="local-diagnostic", scope=vars(scope),
                                                evidence="local passed")))
        self.assertEqual(outcomes.explain()["verdict"], "unconfirmed")

    def test_installer_rejects_credentialed_proxy(self):
        from lts_research.lts.lean_install import network_env
        with patch("os.environ", dict(os.environ, HTTPS_PROXY="https://user:secret@example.invalid")):
            with self.assertRaisesRegex(ConfigError, "Credentialed"):
                network_env()

    def test_sparse_import_collision_is_fail_closed(self):
        import subprocess
        base = Path(self.temp.name)/"public"
        base.mkdir()
        for name in ("tools", "data", "reductions", "statements"):
            (base/name).mkdir()
        (base/"tools/check.sh").write_text("echo fake\n")
        if os.name == "nt":
            # Exercise the same real ls-tree check on a synthetic Windows checkout.
            # The production wrapper deliberately requires Linux /usr/bin/git.
            def fixture_git(directory, *args):
                return subprocess.check_output(["git", "--no-replace-objects", "-C", str(directory), *args])
            self.enterContext(patch.object(lean, "git", fixture_git))
        first = base/"reductions/x-y.R1.lean"
        other = base/"reductions/x_y.R1.lean"
        first.write_text("import Mathlib\n")
        other.write_text("import Mathlib\n")
        (base/"data/catalog.json").write_text("{}")
        subprocess.run(["git", "init", "-q", "--template=", str(base)], check=True)
        subprocess.run(["git", "-C", str(base), "-c", "core.autocrlf=false", "add", "."], check=True)
        subprocess.run(["git", "-C", str(base), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "-qm", "synthetic"], check=True)
        revision = subprocess.check_output(["git", "-C", str(base), "rev-parse", "HEAD"]).decode().strip()
        candidate = b"import OMAReductions.R_x_y_R1\n"
        self.assertEqual(lean.public_tree(base, revision, candidate), ["OMAReductions.R_x_y_R1"])
        other.unlink()
        with self.assertRaisesRegex(ConfigError, "collision"):
            lean.public_tree(base, revision, candidate)
        other.write_text("modified")
        with self.assertRaisesRegex(ConfigError, "bytes changed"):
            lean.public_tree(base, revision, candidate)
