import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from lts_research.config import ConfigError, MODES, STRATEGIES
from lts_research.research.planning import plan, rank, schedule
from lts_research.store import Store
from lts_research.evaluation.target_fixture import demo, document, record
from lts_research.lts.targets import Graph, row_pin

ROOT = "catalogue/alpha"
MID = ROOT + "/r"
X, Y = MID + "/x", MID + "/y"
EXTRA = "extra/beta"


class Evidence(unittest.TestCase):
    def test_literal_answer_key(self):
        # Reviewed against the example by path, without consulting the index.
        data = json.loads(Path("examples/targets.json").read_bytes())
        self.assertEqual(data, demo())
        graph = Graph(data)
        actual = {r["id"]: (r["ancestors"], r["siblings"], r["dependencies"],
                            r["blockedBy"], r["progress"], r["eligible"], r["closure"])
                  for r in graph.all()}
        self.assertEqual(actual, {
            ROOT: ([], [], [MID], [], "open", True, None),
            MID: ([ROOT], [], [X, Y], [], "reduced", True, None),
            X: ([ROOT, MID], [Y], [], [], "open", True, None),
            Y: ([ROOT, MID], [X], [], ["proved"], "proved", False, None),
            EXTRA: ([], [], [], [], "open", True, None),
        })
        self.assertEqual(graph.open(ROOT)["source"], {"entry": "alpha", "module": "Examples.Catalogue"})
        self.assertEqual(graph.open(X)["statement"], graph.open(Y)["statement"])
        self.assertNotEqual(graph.open(X)["pin"], graph.open(Y)["pin"])

    def test_status_scope_and_provenance(self):
        for status, origin, revision, reasons, closure in (
                ("proved", "original", "fixture-r1", ["ancestor-proved"], "proved"),
                ("refuted", "original", "fixture-r1", ["ancestor-refuted"], "refuted"),
                ("open", "wiki-reuse", "fixture-r1", ["held-wiki"], None),
                ("open", "wiki-frontier", "fixture-r1", ["held-wiki"], None),
                ("open", "unknown", "fixture-r1", ["unknown-origin"], None),
                ("proved", "original", "fixture-r2", ["mixed-revision", "ancestor-proved"], None)):
            root = record(ROOT, status, children=[MID], revision=revision, origin=origin)
            graph = Graph(document([root, record(MID, parent=root)]))
            item = graph.explain(MID)
            self.assertEqual((item["blockedBy"], item["eligible"], item["closure"]),
                             (reasons, False, closure))
        root = record(ROOT, children=[MID])
        mid = record(MID, "proved", children=[X], parent=root)
        leaf = Graph(document([root, mid, record(X, parent=mid)])).explain(X)
        self.assertEqual(leaf["blockedBy"], ["ancestor-proved"])
        self.assertIsNone(leaf["closure"])

    def test_damage_is_local_except_missing_pages(self):
        for field in ("definitions", "statement", "declaration"):
            data = demo()
            data["pages"][0]["rows"][0][field] += " changed"
            g = Graph(data)
            self.assertTrue(g.explain(EXTRA)["eligible"])
            for key in (ROOT, MID, X, Y):
                self.assertIn("changed-content", g.explain(key)["blockedBy"])
                self.assertIsNone(g.explain(key)["progress"])
                with self.assertRaises(ConfigError):
                    g.open(key)
        data = demo()
        row = data["pages"][0]["rows"][-1]
        row["statement"] += " changed"
        row["pin"] = row_pin(row)
        self.assertEqual(Graph(data).explain(EXTRA)["blockedBy"], ["changed-extra"])
        g = Graph(dict(demo(), pageCount=2))
        self.assertTrue(all(not r["eligible"] and r["progress"] is None
                            and "missing-page" in r["blockedBy"] for r in g.all()))

    def test_incomplete_or_duplicate_links(self):
        rows = demo()["pages"][0]["rows"]
        g = Graph(document([rows[0], rows[2]]))
        self.assertEqual(g.explain(ROOT)["blockedBy"], ["missing-child"])
        self.assertEqual(g.explain(X)["blockedBy"], ["missing-parent"])
        rows[1]["source"]["parentPin"] = "wrong"
        rows[1]["pin"] = row_pin(rows[1])
        self.assertIn("unlinked-parent", Graph(document(rows)).explain(MID)["blockedBy"])
        with self.assertRaises(ConfigError):
            Graph(document(rows + rows))
        for field in ("module", "entry"):
            data = demo()
            del data["pages"][0]["rows"][0]["source"][field]
            with self.assertRaises(ConfigError):
                Graph(data)


class Planning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = self.enterContext(Store(Path(tmp.name)))
        self.graph = Graph(demo())

    def test_rankings_and_direct_override(self):
        labels = {"quick-wins": "short", "one-proof-away": "last", "counterexample": "witness",
                  "finite-certified": "bounded", "high-impact": "impact", "reuse-close": "reuse",
                  "lemma-transfer": "transfer", "own-tree-close": "own", "balanced": "portfolio"}
        self.assertEqual(set(labels), set(STRATEGIES))
        data = [record("extra/" + s, signals=[s]) for s in list(labels.values())[:7]]
        graph = Graph(document(data + [record("extra/own"), record("extra/portfolio", signals=["impact"])]))
        for strategy in STRATEGIES:
            first = None
            for mode in MODES:
                run = self.db.bind(dict(searchStrategy=strategy, researchMode=mode, profileId="deep-research"))
                answer = rank(graph, run, owner=["extra/own", "extra/portfolio"], priority=["impact"])
                order = [c["id"] for c in answer["candidates"]]
                self.assertEqual(order[0], "extra/" + labels[strategy])
                if first is None:
                    first = order
                self.assertEqual(first, order)
                self.assertEqual(rank(graph, run, "extra/short")["candidates"], [graph.explain("extra/short")])
                self.assertEqual(run["searchStrategy"], strategy)
        self.assertEqual(self.db.bind({})["searchStrategy"], "one-proof-away")

    def test_incomplete_strategy_and_assignment(self):
        run = self.db.bind(dict(searchStrategy="balanced"))
        self.assertEqual(rank(self.graph, run)["missing"], ["owner evidence", "round report"])
        self.assertEqual(rank(self.graph, run, owner=[ROOT])["candidates"], [])
        held = rank(self.graph, run, Y)["candidates"]
        self.assertEqual([x["eligible"] for x in held], [False])
        with self.assertRaises(ConfigError):
            plan(self.graph, run, Y, 5000, 900)
        with self.assertRaises(ConfigError):
            rank(self.graph, run, "absent")

    def test_order_and_capacity(self):
        for team, limit in (("solo", 0), ("balanced", 2), ("advanced", 4)):
            run = self.db.bind(dict(teamId=team, profileId="deep-research"))
            result = plan(self.graph, run, X, 5000, 900)
            self.assertEqual(result, plan(self.graph, run, X, 5000, 900))
            self.assertEqual(result["reserve"], {"review": [1000, 180], "closeout": [500, 90]})
            index = {}
            for i, wave in enumerate(result["waves"]):
                active = [t["worker"] for t in wave if t["worker"] not in ("lead", "local")]
                self.assertLessEqual(len(active), limit)
                self.assertEqual(len(set(active)), len(active))
                for t in wave:
                    self.assertTrue(all(index[p] < i for p in t["after"]))
                    index[t["id"]] = i
            self.assertIn("peer:" + Y, index)
            self.assertEqual(index["prior"] == index["gap"], team != "solo")
            self.assertLess(index["feasible"], index["bounds"])
            self.assertEqual(len(result["briefs"]), 0 if team == "solo" else 4)
            self.assertFalse(any(b["task"]["role"] == "local" for b in result["briefs"]))
            self.assertFalse(result["execution"])

    def test_effort_escalation_and_reserve(self):
        quick = self.db.bind(dict(researchMode="quick"))
        self.assertEqual(plan(self.graph, quick, ROOT, 5000, 3600)["seconds"], 900)
        persistent = self.db.bind(dict(researchMode="persistent", teamId="advanced"))
        opening = plan(self.graph, persistent, ROOT, 6000, 3600, opening=True)
        self.assertEqual(opening["briefs"][0]["task"]["worker"], "strategist")
        self.assertEqual(next(t for wave in opening["waves"] for t in wave if t["id"] == "prior")["after"],
                         ["strategy"])
        limited = plan(self.graph, quick, X, 6000, 900)
        self.assertEqual([b["task"]["worker"] for b in limited["briefs"]], ["reducer", "search_engineer"])
        self.assertTrue(plan(self.graph, quick, X, 6000, 900, blocker="zero case")["briefs"])
        for run, key, tokens, seconds, kwargs in (
                (quick, ROOT, 6000, 900, {"opening": True}),
                (persistent, X, 6000, 900, {"opening": True}),
                (persistent, X, 6000, 900, {"blocker": " "}),
                (quick, X, 3500, 900, {}), (quick, X, 6000, 500, {})):
            with self.assertRaises(ConfigError):
                plan(self.graph, run, key, tokens, seconds, **kwargs)
        q = dict(id="a", ask="Test A", role="reducer", tokens=20, seconds=2, after=[])
        b = dict(q, id="b", ask="Test B", after=["a"])
        for tasks in ([q, q], [q, dict(b, ask=" TEST  A ")], [dict(q, after=["b"]), b],
                      [b], [dict(q, role="strategist")], [dict(q, tokens=-1)]):
            with self.assertRaises(ConfigError):
                schedule(tasks, quick["team"], 1000, 900)


class Command(unittest.TestCase):
    def test_cold_cli_integrity_access_and_exact_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / "pinned.json"

            def cli(*args, fail=False):
                result = subprocess.run([sys.executable, "-B", "-m", "lts_research", "--config-dir", tmp,
                                         *args], capture_output=True)
                self.assertEqual(result.returncode, int(fail), result.stderr)
                if fail:
                    self.assertEqual(result.stdout, b"")
                return result.stdout

            args = ["snapshot", "import", "examples/targets.json", "--output", dest]
            pin = json.loads(cli(*args))["sha256"]
            cli(*args, fail=True)
            self.assertEqual(cli("target", "open", dest, X, "--raw", "--pin", pin),
                             "theorem demo (n : ℕ) (h : 0 < n) : n ≠ 0 := by\r\n  -- same\r\n".encode())
            self.assertEqual(json.loads(cli("target", "explain", dest, X))["siblings"], [Y])
            cli("target", "open", dest, X, "--pin", "wrong", fail=True)
            cli("target", "plan", dest, X, "--tokens", "6000", "--seconds", "900")
            blank = json.loads(cli("profile", "new", "Manual"))
            cli("target", "explain", dest, X, "--profile", blank["id"], fail=True)
            ctx = root / "context.json"
            ctx.write_text(json.dumps(dict(snapshot=pin, owner=[EXTRA], priority=["short"])))
            ranking = json.loads(cli("target", "rank", dest, "--strategy", "balanced", "--context", ctx))
            self.assertEqual(ranking["candidates"][0]["id"], EXTRA)
            dest.write_bytes(dest.read_bytes().replace(b"alpha", b"delta"))
            cli("target", "open", dest, X, "--raw", fail=True)
