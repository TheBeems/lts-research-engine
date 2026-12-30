from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research import proof_map as maps
from lts_research.config import ConfigError

ROOT = dict(target="example", revision="a"*40, statement="All cells have a label")
NODE = dict(id="edge", claim="Boundary cells have a label", assumptions="finite grid",
            author="alice", status="open")


class MapCase(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.root/"vault").mkdir()
        self.v = 0

    def save(self, action, data):
        result = maps.run(self.root, {"storage": "vault"}, action, "grid", self.v or None, data)
        self.v = result["version"]
        return result

    def get(self, action="show", at=None):
        return maps.run(self.root, {"storage": "vault-read"}, action, "grid", at)


class Storage(MapCase):
    def test_reopen_stale_write_and_revise(self):
        self.save("create", ROOT)
        self.save("node", NODE)
        with self.assertRaises(ConfigError):
            maps.run(self.root, {"storage": "vault"}, "node", "grid", 1, NODE)
        self.save("revise", ROOT | dict(revision="b"*40))
        self.assertEqual(self.get()["state"]["nodes"], {})
        self.assertEqual(self.get(at=2)["state"]["nodes"]["edge"], NODE)
        self.assertEqual([r["version"] for r in self.get("history")], [1, 2, 3])

    def test_permissions_and_unverified_closure(self):
        for permission in ("none", "vault-read"):
            with self.assertRaises(ConfigError):
                maps.run(self.root, {"storage": permission}, "create", "grid", data=ROOT)
        self.assertEqual(list((self.root/"vault").iterdir()), [])
        self.save("create", ROOT)
        with self.assertRaises(ConfigError):
            self.save("node", NODE | dict(status="proved"))
        self.assertEqual(self.get()["version"], 1)


class Graph(MapCase):
    def setUp(self):
        super().setUp()
        self.save("create", ROOT)
        for k in ("edge", "inner"):
            self.save("node", NODE | dict(id=k, claim=k, status="candidate", reason="draft"))
        self.b = self.get("graph")["bindings"]

    def route(self, op, parent="root", children=("edge", "inner"), **kw):
        self.save("route", dict(id=parent, op=op, parent=parent, output=self.b[parent],
                                inputs={k: self.b[k] for k in children},
                                author="bob", bridge="join cases", **kw))

    def review(self, kind, key, reviewer="eve", decision="accept"):
        self.save("review", dict(graph=self.get("graph")["graph"], kind=kind, id=key,
                                 evidence="b"*64, reviewer=reviewer, decision=decision,
                                 rationale="checked all hypotheses"))

    def test_operators(self):
        for op in ("AND", "OR", "DEPENDS", "CASES"):
            self.route(op, **({"coverage": "boundary or interior"} if op == "CASES" else {}))
            self.review("node", "edge")
            self.assertFalse(self.get("graph")["rootReviewed"])
            self.review("route", "root")
            self.assertEqual(self.get("graph")["rootReviewed"], op == "OR")
            self.review("node", "inner")
            self.assertEqual(self.get("graph")["rootReviewed"], op != "DEPENDS")
            self.review("route", "root", decision="reject")
            self.assertFalse(self.get("graph")["rootReviewed"])

    def test_scope_and_cycle(self):
        with self.assertRaises(ConfigError):
            self.route("CASES")
        self.route("IMPLIES", "edge", ["inner"])
        with self.assertRaises(ConfigError):
            self.route("AND", "inner", ["edge"])
        with self.assertRaises(ConfigError):
            self.review("node", "inner", "alice")
        self.review("node", "inner")
        self.review("route", "edge")
        self.assertIn("edge", self.get("graph")["reviewed"])
        self.save("node", NODE | dict(id="inner", assumptions="smaller domain"))
        self.assertEqual(self.get("graph")["staleRoutes"], ["edge"])
        self.assertEqual(self.get("graph")["reviewed"], [])
        with self.assertRaises(ConfigError):
            self.review("route", "edge")
        with self.assertRaises(ConfigError):
            self.route("AND")
