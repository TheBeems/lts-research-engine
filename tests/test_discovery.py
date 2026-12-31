from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from lts_research.codex_preview import CONFIG, assess, changes, generate, stage, validate
from lts_research.config import ConfigError, MODELS, TEMPLATES, WORKERS, parse
from lts_research.lts.discovery import Discovery, Evidence, PublicWiki, page_check
from tools.studies.discovery_bench import DETAIL, Fixture, HITS, burst
from lts_research.ledger import canonical
from lts_research.lts.reads import Reads
from lts_research.store import Store


def atlas(node="ABC.abc.R1.H2", offset=0):
    return dict(items=[dict(problemId="ABC.abc", node=node, reduction={"id": "ABC.abc.R1"})],
                offset=offset, total=2, hasMore=offset == 0)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = self.enterContext(Store(self.home))
        self.run_config = self.store.bind({"profileId": "deep-research"})
        self.fixture = Fixture()
        self.reads = self.enterContext(Reads())
        self.discovery = Discovery(self.run_config, self.reads, self.fixture)

    def test_four_projections(self):
        for op, raw in (("lemma.search", HITS), ("lemma.read", DETAIL),
                        ("atlas.list", canonical(atlas())),
                        ("frontier", canonical(dict(items=[dict(problemId="X", leaves=[
                            dict(node="X.R1.H1"), dict(node="X.R1.H2")])], hasMore=False)))):
            ev = Evidence("wiki-http", op, "rev", raw, "ready")
            view = ev.view()
            self.assertFalse(view["verified"])
            self.assertEqual(ev.raw, raw)
            if op == "lemma.read":
                self.assertEqual(view["evidence"], parse(DETAIL))
            if op == "lemma.search":
                self.assertTrue(view["rows"][0][-1])
            if op == "atlas.list":
                self.assertIsNone(view["rows"][0][-1])
            if op == "frontier":
                self.assertEqual(len(view["rows"][0][1]), 2)
        cli = Evidence("lts-cli", "preview.search", "unknown", canonical("X…")).view()
        self.assertFalse(cli["eligible"] or cli["verified"])

    def test_pages(self):
        page_check(atlas(), 0, 1)
        for data in (atlas("ABC.abc…"), atlas("ABC.abc.R…"), dict(atlas(), items=[]),
                     dict(atlas(), offset=1), dict(atlas(), hasMore=False)):
            with self.assertRaises(ConfigError):
                page_check(data, 0, 1)
        with patch.object(self.fixture, "read", side_effect=[
                canonical(atlas()), canonical(atlas("ABC.abc.R1.H3", 1))]):
            pages = self.discovery.atlas("scout", limit=1, pages=2)
            self.assertEqual(len(pages), 2)
        with patch.object(self.fixture, "read", return_value=canonical(atlas(offset=1))):
            with self.assertRaisesRegex(ConfigError, "Repeated"):
                self.discovery.atlas("scout", limit=1, pages=2)

    def test_access_and_external_failures(self):
        with patch.object(self.fixture, "revision") as revision, patch("subprocess.run") as cli:
            for role, op in (("scout", "lemma.read"), ("lead", "preview.search"),
                             ("researcher", "atlas.list")):
                with self.assertRaises(ConfigError):
                    self.discovery.read(role, op, "100")
            revision.assert_not_called()
            cli.assert_not_called()
        from urllib.error import HTTPError, URLError
        for code in (302, 403, 429, 503):
            with patch("lts_research.lts.discovery.build_opener") as factory:
                opener = factory.return_value
                opener.open.side_effect = HTTPError("https://wiki.lefttosolve.com/api/info", code, "", {}, None)
                with self.assertRaisesRegex(ConfigError, str(code)):
                    PublicWiki.request("/api/info")
                self.assertEqual(opener.open.call_count, 1)
                request = opener.open.call_args.args[0]
                self.assertEqual(request.full_url, "https://wiki.lefttosolve.com/api/info")
                self.assertEqual(opener.open.call_args.kwargs["timeout"], 15)
                self.assertIsNone(factory.call_args.args[0].redirect_request(
                    None, None, 302, "", {}, "https://other.example/"))
                opener.open.side_effect = URLError(TimeoutError())
                with self.assertRaisesRegex(ConfigError, "timeout"):
                    PublicWiki.request("/api/info")
        with patch.object(self.fixture, "revision", side_effect=["old", "new"]):
            with self.assertRaisesRegex(ConfigError, "Index changed"):
                self.discovery.read("scout", "lemma.search", "power", provider="wiki-http")

    def test_cli_returns_success_after_a_wiki_result(self):
        from lts_research.cli import main
        with patch("lts_research.lts.discovery_cli.execute", return_value={"pages": []}), \
             patch("lts_research.cli.sys.stdout") as stdout:
            self.assertEqual(main(["wiki", "lemma.search", "prime", "--role", "researcher"]), 0)
            stdout.buffer.write.assert_called_once_with(b'{"pages":[]}\n')

    def test_mcp_scope_and_order(self):
        with patch.object(self.fixture, "read", return_value=canonical(
                dict(result=dict(structuredContent=dict(problemId="other", indexCommit="old"))))) as source:
            with self.assertRaises(ConfigError):
                self.discovery.read("scout", "atlas.target", "ABC.abc")
            self.assertEqual(source.call_args.args[0], "wiki-mcp")
        with self.assertRaises(ConfigError):
            self.discovery.read("scout", "atlas.target", "ABC…")
        self.assertEqual(self.discovery.read("researcher", "lemma.search", "power").provider, "wiki-mcp")
        with self.assertRaises(ConfigError):
            self.discovery.read("researcher", "lemma.read", "8002", provider="wiki-http")

    def test_interleaving(self):
        self.assertEqual([burst(1), burst(2)], [1, 2])

    def test_restricted_preview(self):
        import subprocess
        from lts_research.lts.discovery import preview
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"table")) as call:
            self.assertEqual(parse(preview("python", "preview.frontier", "", 4, 0)), "table")
            self.assertEqual(call.call_args.args[0][-5:], ["frontier", "--offset", "0", "--limit", "4"])
            with self.assertRaises(ConfigError):
                preview("python", "submit", "", 1, 0)


class HostTests(unittest.TestCase):
    def test_staged_variants_and_overrides(self):
        # The published examples should agree with real generated settings,
        # not a separate model-name table or literal TOML line layout.
        root = Path(__file__).resolve().parents[1]
        agents = root/"lts_research/templates/codex/agents"
        self.assertEqual({p.stem for p in agents.glob("*.toml")}, {"lts_"+role for role in WORKERS})
        for key, slots in (("solo", 0), ("balanced", 2), ("advanced", 4)):
            team = TEMPLATES["team"][key]
            files = generate(team)
            cfg = tomllib.loads(files[CONFIG])
            self.assertEqual(cfg["agents"].get("max_concurrent_threads_per_session", 0), slots)
            self.assertEqual(set(team["specialists"]), set(WORKERS) if slots else set())
            example = root/"examples/codex"/(".codex" if key=="advanced" else "variants/"+key)
            static = {CONFIG: (example/"config.toml").read_text("utf8"), "AGENTS.md": files["AGENTS.md"]}
            self.assertEqual(tomllib.loads(static[CONFIG]), cfg)
            for name in files.keys()-{CONFIG, "AGENTS.md"}:
                filename = Path(name).name
                override = example/filename
                static[name] = (override if override.is_file() else agents/filename).read_text("utf8")
                worker = tomllib.loads(static[name])
                self.assertTrue(worker["description"].strip())
                self.assertIn("Never delegate", worker["developer_instructions"])
            # Actual validator checks named model/effort, concurrency and isolation
            # on the examples as well as on the generated variant.
            validate(static, team)
            if slots:
                self.assertEqual(team["specialists"]["strategist"]["allowOpeningPlan"], key=="advanced")
                reviewer = tomllib.loads(files[".codex/agents/lts_proof_reviewer.toml"])
                self.assertEqual(reviewer["model_reasoning_effort"], "max" if slots == 4 else "high")
            self.assertTrue(assess(files, team, cfg, MODELS, [])["settingsMatch"])
            self.assertFalse(assess(files, team, cfg, {}, [])["settingsMatch"])
            self.assertFalse(assess(files, team, cfg, MODELS, ["ambient"])["settingsMatch"])
            self.assertFalse(assess(files, team, dict(cfg, model="other"), MODELS, [])["settingsMatch"])
            with self.assertRaises(ConfigError):
                validate(dict(files, extra="secret"), team)

    def test_preview_never_overwrites_or_starts(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.Popen") as child:
            root = Path(tmp) / "preview"
            files = generate(TEMPLATES["team"]["balanced"])
            stage(files, root)
            self.assertEqual(changes(files, root), "")
            (root / CONFIG).write_text("private setting")
            self.assertNotIn("private setting", changes(files, root))
            with self.assertRaises(FileExistsError):
                stage(files, root)
            child.assert_not_called()
