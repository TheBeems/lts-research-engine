from concurrent.futures import CancelledError
from contextlib import closing
from io import BytesIO
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

from lts_research.lts.catalogue import Catalogue, SQLite, build
from lts_research.config import ConfigError, fingerprint, parse
from lts_research.ledger import canonical
from lts_research.lts.reads import Reads
from lts_research.lts.search import Search
from lts_research.lts.search_cli import serve
from lts_research.store import Store


def row(key, text):
    return dict(id=key, text=text, decl="Example", status="open", source="fixture")


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = self.enterContext(Store(self.home))
        self.run_config = self.store.bind({})
        self.flat = Catalogue("r1", [row("a", "∀ α ≤ π"), row("c", "graph odd"),
                                     row("b", "graph odd"), row("d", 'abc"def')])
        self.path = self.home / "test.sqlite"
        build(self.path, self.flat)
        self.native = SQLite(self.path)
        self.reads = self.enterContext(Reads())

    def service(self, src, scope="public", config=None):
        return Search(src, config or self.run_config, "researcher", scope, self.reads)

    def test_literal_and_id(self):
        for query in ("", "α", "π", "≤", "∀", "α ≤", "graph", "Graph", 'c"d', "drop", "odd"):
            for offset in range(3):
                with self.subTest(query=query, offset=offset):
                    self.assertEqual(self.native.search(query, offset, 1), self.flat.search(query, offset, 1))
        self.assertEqual(self.native.detail("b"), self.flat.detail("b"))
        with self.assertRaises(ConfigError):
            self.native.detail("absent")
        service = self.service(self.native)
        for args in ({"query": "a", "size": True}, {"query": "\x00"}, {"query": "a", "offset": -1}):
            with self.assertRaises(ConfigError):
                service.call("search", args)

    def test_delta_and_stale_cache(self):
        s = self.service(self.native)
        query = {"query": "graph"}
        self.assertEqual(s.call("search", query)["total"], 2)
        new = Catalogue("r2", [row("a", "∀ α ≤ π"), row("c", "changed"), row("e", "graph")])
        delta = build(self.path, new, True)
        self.assertEqual((delta["written"], delta["removed"]), (2, 2))
        with self.assertRaisesRegex(ConfigError, "changed"):
            s.call("search", query)
        rebuilt = self.home / "full.sqlite"
        build(rebuilt, new)
        for q in ("graph", "changed", "odd", "∀"):
            self.assertEqual(SQLite(self.path).search(q, 0, 5), SQLite(rebuilt).search(q, 0, 5))
        self.assertEqual(build(self.path, new, True)["written"], 0)
        self.assertNotEqual(self.native.pin, SQLite(self.path).pin)
        other = self.home / "foreign.sqlite"
        with closing(sqlite3.connect(other)) as db:
            db.execute("CREATE TABLE unrelated(a)")
        with self.assertRaises(ConfigError):
            build(other, new)

    def test_concurrent_isolation_cancel_and_cache(self):
        gate, entered = Event(), Event()
        original = self.flat.search

        def delayed(*args):
            entered.set()
            gate.wait(3)
            return original(*args)

        query = {"query": "graph"}
        session = self.service(self.flat)
        with patch.object(self.flat, "search", side_effect=delayed):
            tickets = [session.submit("search", query) for _ in range(5)]
            self.assertTrue(entered.wait(2))
            self.assertTrue(tickets[1].cancel())
            gate.set()
            with self.assertRaises(CancelledError):
                tickets[1].result()
            answers = [t.result() for t in tickets if not t.cancelled()]
        answers[0]["rows"].clear()
        self.assertEqual(len(session.call("search", query)["rows"]), 2)
        self.assertEqual(self.reads.fetches, 1)
        self.service(self.flat, "private").call("search", query)
        self.service(Catalogue("r2", self.flat.rows)).call("search", query)
        self.service(self.flat, config=dict(self.run_config, moduleDigest="other")).call("search", query)
        self.assertEqual(self.reads.fetches, 4)
        self.run_config["permissions"]["performance"].update(cache=False, shareReads=False)
        for _ in range(2):
            session.call("search", query)
        self.assertEqual(self.reads.fetches, 6)

    def test_forbidden_role_and_adaptive(self):
        with self.assertRaises(ConfigError):
            Search(self.native, self.run_config, "lead", "public", self.reads)
        with self.assertRaises(ConfigError):
            self.service(self.flat, config=self.store.bind({"profileId":
                self.store.save("profile", dict(self.store.get("profile", "quick-research")["settings"],
                                                name="Only SQLite", providers=["sqlite"]))["id"]}))
        session = Search(self.native, self.store.bind({"profileId": "deep-research"}),
                         "scout", "public", self.reads)
        self.assertIn("columns", session.call("search", {"query": "graph"}))
        self.assertNotIn("columns", session.call("search", {"query": "graph", "details": 2}))

    def test_read_only_mcp_and_revocation(self):
        s = self.service(self.native)
        commands = [("initialize", {}), ("tools/list", {}),
                    ("tools/call", {"name": "problem_search", "arguments": {"query": "odd"}}),
                    ("tools/call", {"name": "problem_detail", "arguments": {"id": "c"}}),
                    ("tools/call", {"name": "sync"}), ("tools/list", {})]
        lines = [canonical(dict(jsonrpc="2.0", id=i, method=k, params=p)) for i, (k, p) in enumerate(commands)]
        flags = iter([True] * 4 + [False])
        out = BytesIO()
        serve(s, lambda: next(flags), lines, out)
        replies = [parse(data) for data in out.getvalue().splitlines()]
        self.assertEqual(len(replies[1]["result"]["tools"]), 2)
        for i, op in [(2, "search"), (3, "detail")]:
            self.assertEqual(parse(replies[i]["result"]["content"][0]["text"]),
                             s.call(op, commands[i][1]["arguments"]))
        self.assertTrue(all("error" in r for r in replies[4:]))

    def test_hawktalk_grant_points_to_native_search_without_subprocess(self):
        from lts_research.cli import parser
        from lts_research.lts.search_cli import execute
        args = parser().parse_args(["--config-dir", str(self.home), "catalogue", "search", "unused", "test",
                                    "--profile", "deep-research", "--role", "scout", "--provider", "hawktalk"])
        with patch("subprocess.Popen", side_effect=AssertionError), patch("socket.socket", side_effect=AssertionError):
            with self.assertRaisesRegex(ConfigError, "lts_find_problems"):
                execute(args)

    def test_disabled_provider_never_starts(self):
        from lts_research.cli import parser
        from lts_research.lts.search_cli import execute
        args = parser().parse_args(["--config-dir", str(self.home), "catalogue", "serve", "unused",
                                    "--provider", "hawktalk"])
        with patch("subprocess.Popen") as child, patch("socket.socket") as network:
            with self.assertRaises(ConfigError):
                execute(args)
            child.assert_not_called()
            network.assert_not_called()

    def test_incomplete_snapshot_cannot_be_searched_or_indexed(self):
        from lts_research.cli import parser
        from lts_research.lts.search_cli import execute
        data = parse(Path("examples/targets.json").read_bytes())
        data["pageCount"] = 2
        path = self.home / "partial.json"
        path.write_bytes(canonical(dict(snapshot=data, sha256=fingerprint(data))))
        for args in (["search", path, "absent", "--provider", "snapshot"],
                     ["build", path, "--output", self.path]):
            command = parser().parse_args(["--config-dir", str(self.home), "catalogue", *map(str, args)])
            with self.assertRaisesRegex(ConfigError, "Incomplete snapshot"):
                execute(command)
        self.assertEqual(SQLite(self.path).pin, self.flat.pin)

    def test_clean_cli(self):
        def cli(*args):
            return parse(subprocess.check_output([sys.executable, "-B", "-m", "lts_research",
                                                  "--config-dir", self.home, *args]))
        snap = self.home / "pinned.json"
        cli("snapshot", "import", "examples/targets.json", "--output", snap)
        pin = cli("catalogue", "build", snap, "--output", self.path)["pin"]
        a = cli("catalogue", "search", self.path, "ℕ", "--pin", pin)
        b = cli("catalogue", "search", snap, "ℕ", "--provider", "snapshot")
        self.assertEqual(a["rows"], b["rows"])
        self.assertEqual(a["total"], 5)
        first = cli("catalogue", "detail", self.path, a["rows"][0][0], "--pin", pin)
        self.assertIn("ℕ", first["item"]["record"]["statement"])
