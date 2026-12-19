import sys
import unittest
from unittest.mock import patch

from lts_research.config import ConfigError, TEMPLATES
from lts_research.host import catalogue, command, signed_in
from lts_research.native import execute


def page(key, efforts=("high",), cursor=None):
    levels = [{"reasoningEffort": v} for v in efforts]
    return {"data": [{"id": key, "supportedReasoningEfforts": levels}], "nextCursor": cursor}


class Host(unittest.TestCase):
    def setUp(self):
        self.team = TEMPLATES["team"]["solo"]
        self.replies = [None, {"account": {"type": "chatgpt", "email": "private"}},
                        {"data": [{"tools": {}}]}, page("extra", cursor="next"), page("gpt-6.2-sol")]
        self.calls = []

    def call(self, number, method, params):
        self.calls.append((method, params))
        return self.replies.pop(0)

    def test_scoped_pagination(self):
        result = catalogue(self.team, self.call)
        self.assertEqual(list(result["models"]), ["gpt-6.2-sol"])
        self.assertEqual(self.calls[-1][1]["cursor"], "next")
        self.assertNotIn("private", str(result))
        self.assertTrue(result["catalogueMatch"])
        self.assertFalse(result["launch"])
        self.assertEqual([m for m, _ in self.calls], ["initialized", "account/read",
                         "mcpServerStatus/list", "model/list", "model/list"])

    def test_missing_effort_and_partial_catalogue(self):
        self.replies[-1] = page("gpt-6.2-sol", ["low"])
        self.assertEqual(catalogue(self.team, self.call)["unsupported"], ["lead"])
        self.setUp()
        self.replies[-1]["nextCursor"] = "next"
        with self.assertRaises(ConfigError):
            catalogue(self.team, self.call)

    def test_no_login_or_tools(self):
        for index, value in [(1, {"account": None}), (2, {"data": [{"tools": {"shell": {}}}]}),
                             (2, {"data": [], "nextCursor": "more"})]:
            self.setUp()
            self.replies[index] = value
            with self.assertRaises(ConfigError):
                catalogue(self.team, self.call)
            self.assertNotIn("model/list", [k for k, _ in self.calls])

    def test_temporary_flags_only(self):
        args = command("binary", {"mcp_servers": {"example": {"url": "private"}}})
        self.assertIn("mcp_servers.example.enabled=false", args)
        self.assertNotIn("private", str(args))
        with self.assertRaises(ConfigError):
            command("binary", {"mcp_servers": {"ambiguous.name": {}}})

    def test_readiness_probe_only_reads_metadata(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as home:
            def communicate(process, inspect):
                return inspect(self.call, {"codexHome": home})

            quota = {"rateLimits": {"credits": {"hasCredits": False}}}
            self.replies.append(quota)
            env = dict(CODEX_APP_RUNTIME_CLI_PATH=str(Path(sys.executable).absolute()), CODEX_HOME=home)
            with patch.dict("os.environ", env, clear=True), patch("subprocess.Popen"), \
                 patch("lts_research.host.communicate", side_effect=communicate):
                result = signed_in(self.team, read_limits=True)
            self.assertEqual(result["rateLimits"], quota)
            self.assertEqual([method for method, _ in self.calls],
                             ["initialized", "account/read", "mcpServerStatus/list", "model/list",
                              "model/list", "account/rateLimits/read"])

    def test_probe_never_installs(self):
        from lts_research.cli import parser
        from lts_research.project import settings
        from tests.test_native import Native
        fixture = Native()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        with patch("lts_research.host.signed_in", return_value={"launch": False}) as probe:
            for option in ("--preview", "--signed-in"):
                args = parser().parse_args(["--project", str(fixture.root), "setup", "codex", option])
                args.config_dir = settings(fixture.root)
                self.assertFalse(execute(args)["launch"])
                self.assertEqual(probe.call_count, int(option == "--signed-in"))
        self.assertFalse((fixture.root/".codex").exists())
